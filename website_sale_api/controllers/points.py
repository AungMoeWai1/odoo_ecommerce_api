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

            result = PointsService().get_point_balance(
                user=user
            )

            return request.make_json_response({
                "success": True,
                "message": "OK",
                "data": result,
            }, status=200)

        except ValidationError as e:
            return request.make_json_response({
                "success": False,
                "message": str(e),
                "data": {},
            }, status=400)

        except Exception:
            return request.make_json_response({
                "success": False,
                "message": "Internal server error",
                "data": {},
            }, status=500)

    @http.route(
        "/api/points/available_rewards",
        methods=["GET"],
        type="http",
        auth="public",
        csrf=False,
    )
    @ApiKeyService.api_key_required()
    @JWTService.jwt_required()
    def get_points(self):
        """Get points and rewards for a draft sale order."""

        try:
            user = request.authenticated_user

            order_id = request.httprequest.args.get(
                "order_id", type=int
            )

            if not order_id:
                raise ValidationError(
                    "Valid order_id is required."
                )

            result = PointsService().get_points(
                user=user,
                order_id=order_id,
            )

            return request.make_json_response({
                "success": True,
                "message": "OK",
                "data": result,
            }, status=200)

        except ValidationError as e:
            return request.make_json_response({
                "success": False,
                "message": str(e),
                "data": {},
            }, status=400)

        except Exception:
            _logger.exception("Failed to get points")

            return request.make_json_response({
                "success": False,
                "message": "Internal server error",
                "data": {},
            }, status=500)

    @http.route(
        "/api/rewards",
        methods=["POST"],
        type="http",
        auth="public",
        csrf=False,
    )
    @ApiKeyService.api_key_required()
    @JWTService.jwt_required()
    def use_points(self):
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

            if not isinstance(payload, dict):
                raise ValidationError("JSON body must be an object.")

            reward_id = payload.get("reward_id")

            try:
                reward_id = int(reward_id)
            except (ValueError, TypeError):
                raise ValidationError("Valid reward_id is required.")

            if reward_id <= 0:
                raise ValidationError("Valid reward_id is required.")

            # Call service
            result = PointsService().use_points(
                user=user,
                reward_id=reward_id,
            )

            return request.make_json_response({
                "success": True,
                "message": "Reward applied",
                "data": result,
            }, status=200)

        except ValidationError as e:
            return request.make_json_response({
                "success": False,
                "message": str(e),
                "data": {},
            }, status=400)

        except Exception:
            _logger.exception("Failed to apply loyalty reward")

            return request.make_json_response({
                "success": False,
                "message": "Internal server error",
                "data": {},
            }, status=500)

    @http.route(
        "/api/rewards/<int:line_id>",
        methods=["DELETE"],
        type="http",
        auth="public",
        csrf=False,
    )
    @ApiKeyService.api_key_required()
    @JWTService.jwt_required()
    def remove_points(self, line_id):
        """Remove an applied loyalty reward from the cart."""

        try:
            user = request.authenticated_user

            result = PointsService().remove_points(
                user=user,
                line_id=line_id,
            )

            return request.make_json_response({
                "success": True,
                "message": "Reward removed",
                "data": result,
            }, status=200)

        except ValidationError as e:
            return request.make_json_response({
                "success": False,
                "message": str(e),
                "data": {},
            }, status=400)

        except Exception:
            _logger.exception("Failed to remove loyalty reward")

            return request.make_json_response({
                "success": False,
                "message": "Internal server error",
                "data": {},
            }, status=500)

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

            result = PointsService().get_points_history(
                user=user,
                page=params.get("page", "1"),
                limit=params.get("limit", "20"),
                sort_by=params.get("sort_by", "date"),
                sort_order=params.get("sort_order", "desc"),
            )

            return request.make_json_response({
                "success": True,
                "message": "OK",
                "data": result,
            }, status=200)

        except ValidationError as e:
            return request.make_json_response({
                "success": False,
                "message": str(e),
                "data": {},
            }, status=400)

        except Exception:
            _logger.exception("Failed to get loyalty point history")

            return request.make_json_response({
                "success": False,
                "message": "Internal server error",
                "data": {},
            }, status=500)
