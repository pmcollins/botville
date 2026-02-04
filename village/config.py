from dataclasses import dataclass


@dataclass(frozen=True)
class Good:
    """Represents a tradeable good with its properties."""
    name: str
    penalty_multiplier: float = 1.0  # Health penalty when missing (1.0 = full)


# Define all goods with their properties
GOODS_CONFIG = [
    Good("food", penalty_multiplier=1.0),   # Essential - full health penalty
    Good("wood", penalty_multiplier=0.5),   # Less essential - half penalty
]

# Derived helpers for backward compatibility and convenience
GOODS = [g.name for g in GOODS_CONFIG]
GOODS_BY_NAME: dict[str, Good] = {g.name: g for g in GOODS_CONFIG}


def get_good(name: str) -> Good:
    """Get a Good by name. Raises KeyError if not found."""
    return GOODS_BY_NAME[name]


@dataclass
class Config:
    initial_money: float = 20.0
    initial_inventory: float = 1.0
    initial_health: float = 100.0
    initial_price: float = 10.0
    max_effort: float = 1.4
    min_effort: float = 0.0
    buffer_days: int = 1
    daily_consumption: float = 1.0
    health_penalty: float = 10.0
    health_recovery: float = 5.0
    price_adjust_up_big: float = 1.10
    price_adjust_up_small: float = 1.05
    price_adjust_down_small: float = 0.95
    price_adjust_down_big: float = 0.90
    min_price: float = 0.01
    min_trade: float = 0.5
    price_ma_window: int = 5  # moving average window for price signals
    intraday_discount: float = 0.9  # price multiplier for unsold goods each round
    market_rounds: int = 5  # max trading rounds per market clear
    # Display settings
    display_max_money: float = 100.0  # max money for bar scaling
    display_max_inventory: float = 10.0  # max inventory for bar scaling

    @property
    def reserve(self) -> float:
        """Target inventory per good (consumption + buffer)."""
        return self.daily_consumption + self.buffer_days


CONFIG = Config()
