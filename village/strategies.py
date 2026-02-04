from typing import Protocol

from .config import Config, GOODS, get_good


# ============================================================================
# Protocols
# ============================================================================

class BuyingStrategy(Protocol):
    """Pluggable buying decision-making"""

    def buy_priority(self, inventory: dict[str, float]) -> list[str]:
        """Return goods in order of buying priority (most urgent first)"""
        ...

    def calculate_need(self, good: str, inventory: float) -> float:
        """Calculate how much of a good is needed"""
        ...

    def calculate_buy_quantity(self, need: float, offer_quantity: float,
                               money: float, effective_price: float) -> float:
        """Calculate how much to buy given constraints"""
        ...


class ProductionStrategy(Protocol):
    """Pluggable production decision-making"""

    def choose_good(self, skills: dict[str, float], prices: dict[str, float]) -> str:
        """Decide which good to produce"""
        ...

    def get_effort(self, inventory: dict[str, float], health: float) -> float:
        """Decide how much effort to expend"""
        ...

    def should_produce(self, inventory: dict[str, float], health: float, min_recent_health: float) -> bool:
        """Decide whether to produce at all"""
        ...


class PricingStrategy(Protocol):
    """Pluggable pricing behavior for agents"""

    def adjust_ask_price(self, listed: float, sold: float, current_price: float) -> float:
        """Return adjusted ask price based on sales ratio"""
        ...

    def max_buy_price(self, health: float, inventory: float, base_price: float) -> float:
        """Return maximum price willing to pay"""
        ...


class SignalPriceStrategy(Protocol):
    """Pluggable market-level price signal adjustments"""

    def adjust_for_scarcity(self, price: float, unmet_demand: float) -> float:
        """Adjust price signal when demand exceeds supply"""
        ...


# ============================================================================
# Implementations
# ============================================================================

class StandardBuying:
    """Default buying: prioritize by penalty-weighted shortage"""

    def __init__(self, config: Config):
        self.config = config

    def buy_priority(self, inventory: dict[str, float]) -> list[str]:
        """Prioritize goods by urgency = penalty * shortage ratio."""
        def urgency(good: str) -> float:
            inv = inventory.get(good, 0.0)
            shortage = max(0.0, self.config.reserve - inv)
            penalty = get_good(good).penalty_multiplier
            return penalty * shortage

        return sorted(GOODS, key=urgency, reverse=True)

    def calculate_need(self, good: str, inventory: float) -> float:
        need = self.config.reserve - inventory
        return max(0.0, need)

    def calculate_buy_quantity(self, need: float, offer_quantity: float,
                               money: float, effective_price: float) -> float:
        affordable = money / effective_price
        return min(need, offer_quantity, affordable)


class StandardProduction:
    """Default production: maximize price*skill, effort based on shortage"""

    def __init__(self, config: Config):
        self.config = config

    def choose_good(self, skills: dict[str, float], prices: dict[str, float]) -> str:
        return max(
            GOODS,
            key=lambda g: prices.get(g, self.config.initial_price) * skills.get(g, 0.0)
        )

    def get_effort(self, inventory: dict[str, float], health: float) -> float:
        total_shortage = sum(max(0.0, self.config.reserve - inventory.get(g, 0.0)) for g in GOODS)

        health_ratio = health / self.config.initial_health
        health_urgency = (1.0 - health_ratio) * self.config.max_effort if health_ratio < 1.0 else 0.0

        if total_shortage <= 0 and health_urgency <= 0:
            return self.config.min_effort

        shortage_effort = (total_shortage / len(GOODS)) * (self.config.max_effort - self.config.min_effort)
        effort = self.config.min_effort + max(shortage_effort, health_urgency)
        return min(self.config.max_effort, effort)

    def should_produce(self, inventory: dict[str, float], health: float, min_recent_health: float) -> bool:
        total_target = self.config.reserve * len(GOODS)
        total_inventory = sum(inventory.get(g, 0.0) for g in GOODS)

        # Always produce if health is low - survival is priority
        if health < self.config.initial_health:
            return True

        # Always produce if recently traumatized - avoid relapse
        if min_recent_health < self.config.initial_health:
            return True

        # Rest if all goods are satisfied
        all_satisfied = all(inventory.get(g, 0.0) >= self.config.reserve for g in GOODS)
        if all_satisfied:
            return False

        # Rest if total inventory is high - wait for trade to rebalance
        # This prevents overproduction when market is flooded
        if total_inventory >= total_target:
            return False

        return True


class StandardPricing:
    """Default pricing strategy based on sales ratios and desperation"""

    def __init__(self, config: Config):
        self.config = config

    def adjust_ask_price(self, listed: float, sold: float, current_price: float) -> float:
        if listed > 0:
            sold_ratio = sold / listed

            if sold_ratio >= 1.0:
                current_price *= self.config.price_adjust_up_big
            elif sold_ratio >= 0.8:
                current_price *= self.config.price_adjust_up_small
            elif sold_ratio >= 0.2:
                pass  # stable zone
            elif sold_ratio > 0:
                current_price *= self.config.price_adjust_down_small
            else:
                current_price *= self.config.price_adjust_down_big

        return max(self.config.min_price, current_price)

    def max_buy_price(self, health: float, inventory: float, base_price: float) -> float:
        """Desperate buyers pay more. Returns max price (1x-2x base)"""
        health_ratio = health / self.config.initial_health
        health_desperation = 1.0 - health_ratio

        inv_ratio = min(1.0, inventory / self.config.reserve)
        inv_desperation = 1.0 - inv_ratio

        multiplier = 1.0 + max(health_desperation, inv_desperation)
        return base_price * multiplier


class StandardSignalPricing:
    """Default market-level price signal adjustments"""

    def __init__(self, config: Config):
        self.config = config

    def adjust_for_scarcity(self, price: float, unmet_demand: float) -> float:
        if unmet_demand > 0:
            return price * self.config.price_adjust_up_big
        return price
