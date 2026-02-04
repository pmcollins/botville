from dataclasses import dataclass
from typing import Optional


@dataclass
class Offer:
    seller_id: str
    good: str
    quantity: float
    price: float


@dataclass
class Transaction:
    buyer_id: str
    seller_id: str
    good: str
    quantity: float
    price: float
    total: float


@dataclass
class DayRecord:
    day: int
    production: dict[str, tuple[str, float, float]]  # {agent_id: (good, amount, effort)}
    transactions: list[Transaction]
    unmet_needs: dict[str, dict[str, float]]  # {agent_id: {good: amount}}
    health: dict[str, float]  # {agent_id: value}
    wealth: dict[str, float]  # {agent_id: value}
    prices: dict[str, Optional[float]]  # {good: avg_price}
    # Diagnostics
    total_money: float = 0.0  # sum of all agent money
    total_inventory: Optional[dict[str, float]] = None  # {good: total} across all agents
    total_produced: Optional[dict[str, float]] = None  # {good: amount} produced this day
    total_listed: Optional[dict[str, float]] = None  # {good: amount} offered for sale
    total_sold: Optional[dict[str, float]] = None  # {good: amount} actually sold
