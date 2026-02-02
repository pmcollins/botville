from typing import Optional

from .config import Config, GOODS
from .models import Offer
from .strategies import ProductionStrategy, PricingStrategy, StandardProduction, StandardPricing


class Agent:
    def __init__(self, agent_id: str, skills: dict[str, float], config: Config,
                 production_strategy: Optional[ProductionStrategy] = None,
                 pricing_strategy: Optional[PricingStrategy] = None):
        self._id = agent_id
        self._skills = skills
        self._config = config
        self._production = production_strategy or StandardProduction(config)
        self._pricing = pricing_strategy or StandardPricing(config)

        self._money = config.initial_money
        self._inventory = {g: config.initial_inventory for g in GOODS}
        self._health = config.initial_health
        self._ask_prices = {g: config.initial_price for g in GOODS}
        self._listed = {g: 0.0 for g in GOODS}
        self._sold = {g: 0.0 for g in GOODS}

    # --- Accessors ---
    def get_id(self) -> str:
        return self._id

    def get_skill(self, good: str) -> float:
        return self._skills.get(good, 0.0)

    def get_skills(self) -> dict[str, float]:
        return dict(self._skills)

    def get_money(self) -> float:
        return self._money

    def get_inventory(self, good: str) -> float:
        return self._inventory.get(good, 0.0)

    def get_health(self) -> float:
        return self._health

    def get_ask_price(self, good: str) -> float:
        return self._ask_prices.get(good, 0.0)

    def get_listed(self, good: str) -> float:
        return self._listed.get(good, 0.0)

    def get_sold(self, good: str) -> float:
        return self._sold.get(good, 0.0)

    # --- Mutators ---
    def add_money(self, amount: float) -> None:
        self._money += amount

    def deduct_money(self, amount: float) -> None:
        self._money = max(0.0, self._money - amount)

    def add_inventory(self, good: str, amount: float) -> None:
        new_value = self._inventory.get(good, 0.0) + amount
        if new_value < 0:
            raise ValueError(f"Inventory for {good} would go negative: {new_value}")
        self._inventory[good] = new_value

    def record_sale(self, good: str, quantity: float) -> None:
        self._sold[good] = self._sold.get(good, 0.0) + quantity

    def decide_production(self, prices: dict[str, float]) -> str:
        return self._production.choose_good(self._skills, prices)

    def get_effort(self) -> float:
        return self._production.get_effort(self._inventory, self._health)

    def produce(self, good: str) -> tuple[float, float]:
        if not self._production.should_produce(self._inventory, self._health):
            return 0.0, 0.0

        effort = self.get_effort()
        amount = effort * self._skills.get(good, 0)
        self._inventory[good] += amount
        return amount, effort

    def create_offers(self) -> list[Offer]:
        offers = []
        reserve = self._config.daily_consumption + self._config.buffer_days

        for good in GOODS:
            sellable = self._inventory[good] - reserve
            if sellable > 0:
                offers.append(Offer(
                    seller_id=self._id,
                    good=good,
                    quantity=sellable,
                    price=self._ask_prices[good]
                ))
                self._listed[good] = sellable
            else:
                self._listed[good] = 0.0
            self._sold[good] = 0.0

        return offers

    def calculate_need(self, good: str) -> float:
        target = self._config.daily_consumption + self._config.buffer_days
        need = target - self._inventory[good]
        return max(0.0, need)

    def buy_priority(self) -> list[str]:
        return sorted(GOODS, key=lambda g: self._inventory[g])

    def consume(self) -> dict[str, float]:
        unmet = self._consume_goods()
        self._update_health(unmet)
        return unmet

    def _consume_goods(self) -> dict[str, float]:
        unmet = {}
        for good in GOODS:
            if self._inventory[good] >= self._config.daily_consumption:
                self._inventory[good] -= self._config.daily_consumption
                unmet[good] = 0.0
            else:
                unmet[good] = self._config.daily_consumption - self._inventory[good]
                self._inventory[good] = 0.0
                self._health -= self._config.health_penalty
        return unmet

    def _update_health(self, unmet: dict[str, float]):
        all_needs_met = all(unmet[g] == 0 for g in GOODS)
        if all_needs_met:
            self._health = min(self._config.initial_health, self._health + self._config.health_recovery)
        self._health = max(0.0, self._health)

    def adjust_prices(self):
        for good in GOODS:
            new_price = self._pricing.adjust_ask_price(
                self._listed[good], self._sold[good], self._ask_prices[good]
            )
            self._ask_prices[good] = new_price

    def on_sold_out(self, good: str):
        """Called when agent sells out of a good mid-day"""
        new_price = self._pricing.on_sold_out(self._ask_prices[good])
        self._ask_prices[good] = new_price

    def max_buy_price(self, good: str, base_price: float) -> float:
        """Return maximum price willing to pay for a good"""
        return self._pricing.max_buy_price(self._health, self._inventory[good], base_price)

    def create_offer_for(self, good: str) -> Optional[Offer]:
        """Create a new offer for sellable inventory"""
        reserve = self._config.daily_consumption + self._config.buffer_days
        sellable = self._inventory[good] - reserve
        if sellable > 0:
            return Offer(
                seller_id=self._id,
                good=good,
                quantity=sellable,
                price=self._ask_prices[good]
            )
        return None
