from dataclasses import dataclass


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
    production: dict  # {agent_id: (good, amount, effort)}
    transactions: list[Transaction]
    unmet_needs: dict  # {agent_id: {food: X, wood: X}}
    health: dict  # {agent_id: value}
    wealth: dict  # {agent_id: value}
    prices: dict  # {good: avg_price}
    rounds: int = 1  # trading rounds
    # Diagnostics
    total_money: float = 0.0  # sum of all agent money
    total_inventory: dict = None  # {good: total} across all agents
    total_produced: dict = None  # {good: amount} produced this day
    total_listed: dict = None  # {good: amount} offered for sale
    total_sold: dict = None  # {good: amount} actually sold
