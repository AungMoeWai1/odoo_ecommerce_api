
"""Schemas for customer loyalty points APIs."""

from dataclasses import dataclass
from typing import List, Optional


# =====================================================
# 1. POINT BALANCE
# =====================================================

@dataclass
class PointBalanceData:
    title: str
    points: float
    unit: str
    has_redeem: bool
    reward_message: Optional[str]


# =====================================================
# 2. AVAILABLE REWARDS
# =====================================================

@dataclass
class AvailableRewardData:
    reward_id: int
    program_id: int
    title: str
    description: str
    required_points: float
    reward_type: str
    discount_mode: Optional[str]
    discount_value: Optional[float]
    is_eligible: bool
    ineligible_reason: Optional[str]


@dataclass
class AppliedRewardData:
    line_id: int
    reward_id: int
    title: str
    description: str
    points_used: float
    discount_amount: float


@dataclass
class OrderSummaryData:
    subtotal: float
    discount_total: float
    tax: float
    total: float


@dataclass
class AvailableRewardsData:
    available_point: float
    available_rewards: List[AvailableRewardData]
    applied_rewards: List[AppliedRewardData]
    order_summary: OrderSummaryData


# =====================================================
# 3. USE POINTS
# =====================================================

@dataclass
class UsePointsData:
    applied_line_id: int
    order_summary: OrderSummaryData


# =====================================================
# 4. REMOVE POINTS
# =====================================================

@dataclass
class RemovePointsData:
    removed_line_id: int
    order_summary: OrderSummaryData


# =====================================================
# 5. POINT HISTORY
# =====================================================

@dataclass
class PointHistoryItemData:
    id: int
    description: str
    order_id: Optional[int]
    order_name: Optional[str]
    date: Optional[str]
    issued: float
    used: float
    unit: str


@dataclass
class PointHistoryPaginationData:
    page: int
    limit: int
    total_items: int
    total_pages: int
    has_next: bool


@dataclass
class PointHistoryData:
    balance: float
    items: List[PointHistoryItemData]
    pagination: PointHistoryPaginationData
