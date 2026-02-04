from dataclasses import dataclass


GOODS = ["food", "wood"]

# Health penalty multipliers per good (1.0 = full penalty, 0.5 = half)
GOOD_PENALTIES = {
    "food": 1.0,   # Essential - full health penalty
    "wood": 0.5,   # Less essential - half penalty
}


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


CONFIG = Config()
