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
