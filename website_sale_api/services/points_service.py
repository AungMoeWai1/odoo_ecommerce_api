"""Service for handling customer loyalty points."""

from dataclasses import asdict

from odoo import fields
from odoo.exceptions import ValidationError
from odoo.fields import Domain
from ..schemas.point_schema import (
    PointBalanceData,
    AvailableRewardData,
    AppliedRewardData,
    OrderSummaryData,
    AvailableRewardsData,
    UsePointsData,
    RemovePointsData,
    PointHistoryItemData,
    PointHistoryPaginationData,
    PointHistoryData,
)
from ..services.pagination_service import PaginationService


class PointsService(PaginationService):
    """Service for customer loyalty points."""

    def __init__(self, env=None):
        super().__init__(env)
        self.model_name = "loyalty.card"

    @staticmethod
    def _card_domain(user):
        return [
            ("partner_id", "=", user.partner_id.id),
            ("program_id.program_type", "=", "loyalty"),
            ("program_id.active", "=", True),
            ("active", "=", True),
        ]

    @staticmethod
    def _get_order_coupons(order):
        return (order.applied_coupon_ids | order.coupon_point_ids.coupon_id
                | order.order_line.coupon_id)

    @staticmethod
    def _get_loyalty_lines(order):
        return order.order_line.filtered(
            lambda line: line.is_reward_line and line.reward_id
                         and line.reward_id.program_id.program_type == "loyalty"
        )

    def _get_valid_reward(self, reward_id):
        reward = self.env["loyalty.reward"].sudo().browse(reward_id).exists()
        if not reward or not reward.active:
            raise ValidationError("Reward not found.")
        if reward.program_id.program_type != "loyalty":
            raise ValidationError("This reward does not belong to a loyalty program.")
        if not reward.program_id.active:
            raise ValidationError("This loyalty program is inactive.")
        return reward

    def _select_coupon(self, order, reward):
        for coupon, rewards in order._get_claimable_rewards().items():
            if reward in rewards:
                return coupon
        coupons = self._get_order_coupons(order).filtered(
            lambda coupon: coupon.program_id == reward.program_id
        )
        points = max((order._get_real_points_for_coupon(c) for c in coupons), default=0.0)
        if points < reward.required_points:
            raise ValidationError("Not enough points for this reward.")
        raise ValidationError("This reward is not eligible for the current order.")

    @staticmethod
    def _validate_history_options(page, limit, sort_by, sort_order):
        try:
            page = int(page)
            limit = int(limit)
        except (ValueError, TypeError):
            raise ValidationError("Page and limit must be valid integers.")
        if page < 1:
            raise ValidationError("Page must be greater than 0.")
        if limit < 1:
            raise ValidationError("Limit must be greater than 0.")
        if limit > 50:
            raise ValidationError("Limit cannot exceed 50.")
        sort_by = str(sort_by or "date").lower()
        sort_order = str(sort_order or "desc").lower()
        if sort_by != "date":
            raise ValidationError("Invalid sort_by. Supported value: date.")
        if sort_order not in ("asc", "desc"):
            raise ValidationError("sort_order must be asc or desc.")
        return page, limit, sort_order

    def get_customer_point_balance(self, user):
        """Get current customer's loyalty point balance."""
        try:
            cards = self._get_model().search(self._card_domain(user))
        except KeyError as e:
            raise ValidationError("Loyalty module is not installed.") from e
        points = sum(cards.mapped("points"))
        has_redeem = self._has_redeemable_reward(cards)
        return asdict(
            PointBalanceData(
                title="Points",
                points=points,
                unit="Loyalty point(s)",
                has_redeem=has_redeem,
                reward_message=("A reward is waiting for you" if has_redeem else None),
            )
        )

    def _has_redeemable_reward(self, cards):
        """Check whether customer has any redeemable reward."""
        card_domains = [
            [("program_id", "=", card.program_id.id), ("required_points", "<=", card.points), ]
            for card in cards
            if card.program_id
        ]
        if not card_domains:
            return False
        reward = self.env["loyalty.reward"].sudo().search(
            Domain.OR(card_domains),
            limit=1,
        )
        return bool(reward)

    def get_order_available_rewards(self, user):
        """Get points and rewards for the current order."""
        order = self._get_sale_order(self._get_current_website().id, user)
        order._update_programs_and_rewards()
        cards = self.env["loyalty.card"].sudo().search(
            self._card_domain(user)
        )
        total_points = sum(cards.mapped("points"))
        applied_rewards = [
            AppliedRewardData(**reward)
            for reward in self._get_applied_rewards(order)
        ]
        points_used = sum(
            reward.points_used for reward in applied_rewards
        )
        available_point = total_points - points_used
        return asdict(
            AvailableRewardsData(
                available_point=available_point,
                available_rewards=[
                    AvailableRewardData(**reward)
                    for reward in self._get_available_rewards(order)
                ],
                applied_rewards=[
                    AppliedRewardData(**reward)
                    for reward in self._get_applied_rewards(order)
                ],
                order_summary=OrderSummaryData(**self._get_order_summary(order)),
            )
        )

    def _get_available_rewards(self, order):
        claimable = order._get_claimable_rewards()
        coupons = self._get_order_coupons(order).filtered(
            lambda c: c.program_id.program_type == "loyalty"
                      and c.partner_id == order.partner_id and c.program_id.active
        )
        applied = set(order.order_line.reward_id.ids)
        available = {}
        for coupon in coupons:
            eligible = claimable.get(coupon, self.env["loyalty.reward"])
            points = order._get_real_points_for_coupon(coupon)
            for reward in coupon.program_id.reward_ids:
                if reward.id not in applied:
                    if reward.id not in available or reward in eligible:
                        available[reward.id] = self._reward_data(reward, reward in eligible, points)
        return list(available.values())

    @staticmethod
    def _reward_data(reward, eligible, points):
        reason = None
        if not eligible:
            reason = "Not enough points" if points < reward.required_points else "Reward is not eligible"
        discount = reward.reward_type == "discount"
        unit = reward.point_name or "Loyalty point(s)"
        return {
            "reward_id": reward.id,
            "program_id": reward.program_id.id,
            "title": reward.description,
            "description": f"{reward.required_points:g} {unit}",
            "required_points": reward.required_points,
            "reward_type": reward.reward_type,
            "discount_mode": reward.discount_mode if discount else None,
            "discount_value": reward.discount if discount else None,
            "is_eligible": eligible,
            "ineligible_reason": reason,
        }

    def _get_applied_rewards(self, order):
        """Get loyalty rewards already applied to the order."""
        reward_lines = self._get_loyalty_lines(order)
        applied_rewards = []
        for line in reward_lines:
            reward = line.reward_id

            point_name = (reward.point_name or "Loyalty point(s)")

            applied_rewards.append({
                "line_id": line.id,
                "reward_id": reward.id,
                "title": reward.description,
                "description": (f"{line.points_cost:g} {point_name}"),
                "points_used": line.points_cost,
                "discount_amount": max(0.0, -line.price_subtotal, ),
            })
        return applied_rewards

    def _get_order_summary(self, order):
        """Build order summary using Odoo computed amounts."""
        reward_lines = self._get_loyalty_lines(order)
        discount_total = sum(max(0.0, -line.price_subtotal) for line in reward_lines)
        return {
            "subtotal": order.amount_untaxed,
            "discount_total": discount_total,
            "tax": order.amount_tax,
            "total": order.amount_total,
        }

    def apply_loyalty_reward(self, user, reward_id):
        website = self._get_current_website()
        order = self._get_sale_order(website.id, user)
        self._validate_cart_products(order)
        with self.env.cr.savepoint():
            order._update_programs_and_rewards()
            reward = self._get_valid_reward(reward_id)
            if reward.id in order.order_line.reward_id.ids:
                raise ValidationError("This reward is already applied.")
            coupon = self._select_coupon(order, reward)
            self._apply_reward(order, reward, coupon)
            lines = self._reward_lines(order, reward, coupon)
            if not lines:
                raise ValidationError("Reward could not be applied to the order.")
            return asdict(UsePointsData(
                applied_line_id=lines[:1].id,
                order_summary=OrderSummaryData(**self._get_order_summary(order)),
            ))

    @staticmethod
    def _validate_cart_products(order):
        if not order.order_line.filtered(
                lambda line: not line.display_type and not line.is_delivery and not line.is_reward_line
        ):
            raise ValidationError("Your cart has no products.")

    @staticmethod
    def _apply_reward(order, reward, coupon):
        product = False
        if reward.reward_type == "product":
            product = reward.reward_product_ids[:1]
            if not product:
                raise ValidationError("No reward product is configured.")
        result = order._apply_program_reward(reward, coupon, product=product)
        if result and result.get("error"):
            raise ValidationError(result["error"])
        order._update_programs_and_rewards()

    @staticmethod
    def _reward_lines(order, reward, coupon):
        return order.order_line.filtered(
            lambda line: line.reward_id == reward and line.coupon_id == coupon
        )

    def remove_applied_reward_line(self, user, line_id):
        website = self._get_current_website()
        order = self._get_sale_order(website.id, user)

        if not order:
            raise ValidationError("No draft cart found for this customer.")
        line = self._get_removable_line(order, line_id)
        removed_line_id = line.id
        reward, coupon = line.reward_id, line.coupon_id
        identifier = line.reward_identifier_code
        with self.env.cr.savepoint():
            lines = self._reward_lines(order, reward, coupon).filtered("is_reward_line")
            lines.filtered(lambda l: l.reward_identifier_code == identifier).unlink()
            order._update_programs_and_rewards()
            if self._reward_lines(order, reward, coupon).filtered("is_reward_line"):
                raise ValidationError("Reward is still applied to the order.")
        return asdict(RemovePointsData(
            removed_line_id=removed_line_id,
            order_summary=OrderSummaryData(**self._get_order_summary(order)),
        ))

    def _get_removable_line(self, order, line_id):
        line = self.env["sale.order.line"].sudo().search([
            ("id", "=", line_id), ("order_id", "=", order.id),
        ], limit=1)
        if not line:
            raise ValidationError("Reward line not found in your current cart.")
        if not line.is_reward_line or not line.reward_id:
            raise ValidationError("This order line is not an applied reward.")
        if line.reward_id.program_id.program_type != "loyalty":
            raise ValidationError("This is not a loyalty reward.")
        if order.state != "draft":
            raise ValidationError("Only draft orders can remove rewards.")
        return line

    def get_customer_point_history(self, user, **kwargs):
        """Get customer's paginated loyalty point history."""

        cards = self.env["loyalty.card"].sudo().search(
            self._card_domain(user)
        )

        sort_by = kwargs.pop("sort_by", "date")
        sort_order = kwargs.pop("sort_order", "desc")
        kwargs["size"] = kwargs.pop("limit", 20)

        sort_field = {
            "date": "create_date",
            "id": "id",
        }.get(sort_by, "create_date")

        sort_order = sort_order if sort_order in ("asc", "desc") else "desc"
        kwargs["sort"] = f"{sort_field} {sort_order}, id {sort_order}"

        pagination = PaginationService(env=self.env)
        pagination.model_name = "loyalty.history"
        pagination.fields = ["id"]
        pagination.default_domain = [
            ("card_id.partner_id", "=", user.partner_id.id),
            ("card_id.program_id.program_type", "=", "loyalty"),
        ]

        result = pagination.get_paginated_from_kwargs(kwargs)

        records = self.env["loyalty.history"].sudo().browse(
            [item["id"] for item in result["data"]]
        )

        return PointHistoryData(
            balance=sum(cards.mapped("points")),
            items=[
                self._history_item(user, record)
                for record in records
            ],
            pagination=PointHistoryPaginationData(
                page=result["page"],
                limit=result["size"],
                total_items=result["total"],
                total_pages=result["total_pages"],
                has_next=result["has_next"],
            ),
        )

    def _history_item(self, user, history):
        date = fields.Datetime.context_timestamp(user, history.create_date) if history.create_date else None
        return PointHistoryItemData(
            id=history.id, description=history.description or "",
            order_id=history.order_id or None,
            order_name=self._history_order_name(history),
            date=date.isoformat(timespec="seconds") if date else None,
            issued=history.issued or 0.0, used=history.used or 0.0,
            unit=history.card_id.point_name or "Loyalty point(s)",
        )

    def _history_order_name(self, history):
        if history.order_model and history.order_id:
            try:
                record = self.env[history.order_model].sudo().browse(history.order_id).exists()
                return record.display_name if record else None
            except KeyError:
                return None
        return None
