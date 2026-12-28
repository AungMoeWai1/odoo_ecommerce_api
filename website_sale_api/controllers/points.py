"""Controller for customer loyalty points API."""
# pylint:disable=import-error,too-few-public-methods,protected-access
import json
import logging

from odoo import http
from odoo.exceptions import ValidationError
from odoo.http import request
from .base import BaseAPI
from ..services.api_key_service import ApiKeyService
from ..services.points_service import PointsService
from ..services.token_service import JWTService

_logger = logging.getLogger(__name__)


class PointsController(BaseAPI):
    """Controller for loyalty points."""

    @http.route(
        "/api/points/balance",
        type="http",
        auth="public",
        methods=["GET"],
        csrf=False,
    )
    @ApiKeyService.api_key_required()
    @JWTService.jwt_required()
    def get_point_balance(self):
        """Get current customer's point balance."""

        try:
            user = request.authenticated_user

            result = PointsService().get_customer_point_balance(
                user=user
            )

            return self._success(result, wrap_in_data=True)

        except ValidationError as e:
            return self._error(message=str(e), code=400)
    @http.route(
        "/api/points/available_rewards",
        methods=["GET"],
        type="http",
        auth="public",
        csrf=False,
    )
    @ApiKeyService.api_key_required()
    @JWTService.jwt_required()
    def get_available_rewards(self):
        """Get points and rewards for a draft sale order."""

        try:
            user = request.authenticated_user

            result = PointsService().get_order_available_rewards(
                user=user
            )

            return self._success(result, wrap_in_data=True)

        except ValidationError as e:
            return self._error(message=str(e), code=400)

    @http.route(
        "/api/rewards",
        methods=["POST"],
        type="http",
        auth="public",
        csrf=False,
    )
    @ApiKeyService.api_key_required()
    @JWTService.jwt_required()
    def apply_reward(self):
        """Apply a loyalty reward to the customer's current cart."""

        try:
            user = request.authenticated_user

            # Read JSON request body
            try:
                payload = json.loads(
                    request.httprequest.data or b"{}"
                )
            except (ValueError, TypeError):
                raise ValidationError("Invalid JSON request body.")

            reward_id = payload.get("reward_id")

            # Call service
            result = PointsService().apply_loyalty_reward(
                user=user,
                reward_id=reward_id,
            )

            return self._success(result, wrap_in_data=True)

        except ValidationError as e:
            return self._error(message=str(e), code=400)

    @http.route(
        "/api/rewards/<int:line_id>",
        methods=["DELETE"],
        type="http",
        auth="public",
        csrf=False,
    )
    @ApiKeyService.api_key_required()
    @JWTService.jwt_required()
    def remove_reward_line(self, line_id):
        """Remove an applied loyalty reward from the cart."""

        try:
            user = request.authenticated_user

            result = PointsService().remove_applied_reward_line(
                user=user,
                line_id=line_id,
            )

            return self._success(result, wrap_in_data=True)

        except ValidationError as e:
            return self._error(message=str(e), code=400)


    @http.route(
        "/api/points/history",
        methods=["GET"],
        type="http",
        auth="public",
        csrf=False,
    )
    @ApiKeyService.api_key_required()
    @JWTService.jwt_required()
    def get_points_history(self):
        """Get customer's loyalty point history."""

        try:
            user = request.authenticated_user
            params = request.httprequest.args

            result = PointsService().get_customer_point_history(
                user=user,
                **{
                    "page": params.get("page", 1),
                    "size": params.get("limit", 20),
                    "sort": params.get("sort", "create_date desc"),
                }
            )

            return self._success(result, wrap_in_data=True)

        except ValidationError as e:
            return self._error(message=str(e), code=400)
