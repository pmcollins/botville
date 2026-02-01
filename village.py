#!/usr/bin/env python3
"""
Village Economy Simulation v0
A simple economic simulation demonstrating emergent price discovery.
"""

import random
from dataclasses import dataclass
from typing import Optional, Protocol


GOODS = ["food", "wood"]


@dataclass
class Config:
    initial_money: float = 20.0
    initial_inventory: float = 1.0
    initial_health: float = 100.0
    initial_price: float = 10.0
    max_effort: float = 1.4
    min_effort: float = 0.0
    buffer_days: int = 2
    daily_consumption: float = 1.0
    health_penalty: float = 10.0
    health_recovery: float = 5.0
    price_adjust_up_big: float = 1.10
    price_adjust_up_small: float = 1.05
    price_adjust_down_small: float = 0.95
    price_adjust_down_big: float = 0.90
    min_price: float = 0.01
    min_trade: float = 0.5


CONFIG = Config()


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


class ProductionStrategy(Protocol):
    """Pluggable production decision-making"""

    def choose_good(self, skills: dict[str, float], prices: dict[str, float]) -> str:
        """Decide which good to produce"""
        ...

    def get_effort(self, inventory: dict[str, float], health: float) -> float:
        """Decide how much effort to expend"""
        ...

    def should_produce(self, inventory: float, health: float) -> bool:
        """Decide whether to produce at all"""
        ...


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
        target = self.config.daily_consumption + self.config.buffer_days
        total_shortage = sum(max(0.0, target - inventory.get(g, 0.0)) for g in GOODS)

        health_ratio = health / self.config.initial_health
        health_urgency = (1.0 - health_ratio) * self.config.max_effort if health_ratio < 1.0 else 0.0

        if total_shortage <= 0 and health_urgency <= 0:
            return self.config.min_effort

        shortage_effort = (total_shortage / len(GOODS)) * (self.config.max_effort - self.config.min_effort)
        effort = self.config.min_effort + max(shortage_effort, health_urgency)
        return min(self.config.max_effort, effort)

    def should_produce(self, inventory: float, health: float) -> bool:
        target = self.config.daily_consumption + self.config.buffer_days
        healthy = health >= self.config.initial_health
        at_surplus = inventory >= target
        return not (at_surplus and healthy)


class PricingStrategy(Protocol):
    """Pluggable pricing behavior for agents"""

    def adjust_ask_price(self, agent: 'Agent', good: str) -> None:
        """Adjust ask price at end of day based on sales"""
        ...

    def on_sold_out(self, agent: 'Agent', good: str) -> None:
        """React to selling out of a good during the day"""
        ...

    def max_buy_price(self, agent: 'Agent', good: str, base_price: float) -> float:
        """Return maximum price willing to pay for a good"""
        ...


class StandardPricing:
    """Default pricing strategy based on sales ratios and desperation"""

    def __init__(self, config: Config):
        self.config = config

    def adjust_ask_price(self, agent: 'Agent', good: str) -> None:
        listed = agent.get_listed(good)
        if listed > 0:
            sold_ratio = agent.get_sold(good) / listed

            if sold_ratio >= 1.0:
                agent.multiply_ask_price(good, self.config.price_adjust_up_big)
            elif sold_ratio >= 0.8:
                agent.multiply_ask_price(good, self.config.price_adjust_up_small)
            elif sold_ratio >= 0.2:
                pass  # stable zone
            elif sold_ratio > 0:
                agent.multiply_ask_price(good, self.config.price_adjust_down_small)
            else:
                agent.multiply_ask_price(good, self.config.price_adjust_down_big)

    def on_sold_out(self, agent: 'Agent', good: str) -> None:
        """Raise price when sold out mid-day"""
        agent.multiply_ask_price(good, self.config.price_adjust_up_small)

    def max_buy_price(self, agent: 'Agent', good: str, base_price: float) -> float:
        """Desperate buyers pay more. Returns max price (1x-2x base)"""
        health_ratio = agent.get_health() / self.config.initial_health
        health_desperation = 1.0 - health_ratio

        target = self.config.daily_consumption + self.config.buffer_days
        inv_ratio = min(1.0, agent.get_inventory(good) / target)
        inv_desperation = 1.0 - inv_ratio

        multiplier = 1.0 + max(health_desperation, inv_desperation)
        return base_price * multiplier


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
        self._inventory[good] = self._inventory.get(good, 0.0) + amount

    def record_sale(self, good: str, quantity: float) -> None:
        self._sold[good] = self._sold.get(good, 0.0) + quantity

    def set_ask_price(self, good: str, price: float) -> None:
        self._ask_prices[good] = max(self._config.min_price, price)

    def multiply_ask_price(self, good: str, factor: float) -> None:
        self._ask_prices[good] = max(self._config.min_price, self._ask_prices[good] * factor)

    def decide_production(self, prices: dict[str, float]) -> str:
        return self._production.choose_good(self._skills, prices)

    def get_effort(self) -> float:
        return self._production.get_effort(self._inventory, self._health)

    def produce(self, good: str) -> tuple[float, float]:
        if not self._production.should_produce(self._inventory[good], self._health):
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
            self._pricing.adjust_ask_price(self, good)

    def on_sold_out(self, good: str):
        """Called when agent sells out of a good mid-day"""
        self._pricing.on_sold_out(self, good)

    def max_buy_price(self, good: str, base_price: float) -> float:
        """Return maximum price willing to pay for a good"""
        return self._pricing.max_buy_price(self, good, base_price)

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


class Market:
    def __init__(self, config: Config):
        self._config = config
        self._offers: list[Offer] = []
        self._transactions: list[Transaction] = []
        self._rounds: int = 0

    def get_rounds(self) -> int:
        return self._rounds

    def reset_offers(self) -> None:
        self._offers = []

    def add_offers(self, offers: list[Offer]) -> None:
        self._offers.extend(offers)

    def clear(self, agents: dict[str, Agent]) -> list[Transaction]:
        self._transactions = []
        self._rounds = 0
        max_rounds = 10

        while self._rounds < max_rounds:
            self._rounds += 1
            round_trades = self._run_trading_round(agents)

            if round_trades == 0:
                break

            # Sellers who sold out raise prices and re-list
            self._intraday_price_adjustment(agents)

        return self._transactions

    def _run_trading_round(self, agents: dict[str, Agent]) -> int:
        trades_before = len(self._transactions)
        for buyer_id in self._shuffled_buyer_ids(agents):
            buyer = agents[buyer_id]
            self._process_buyer(buyer_id, buyer, agents)
        return len(self._transactions) - trades_before

    def _intraday_price_adjustment(self, agents: dict[str, Agent]):
        """Let sellers who sold out decide how to respond"""
        for offer in self._offers:
            if offer.quantity <= 0:
                seller = agents[offer.seller_id]
                seller.on_sold_out(offer.good)
                # Let seller re-list if they have more
                new_offer = seller.create_offer_for(offer.good)
                if new_offer:
                    self._offers.append(new_offer)

    def _shuffled_buyer_ids(self, agents: dict[str, Agent]) -> list[str]:
        buyer_ids = list(agents.keys())
        random.shuffle(buyer_ids)
        return buyer_ids

    def _process_buyer(self, buyer_id: str, buyer: Agent, agents: dict[str, Agent]):
        for good in buyer.buy_priority():
            need = buyer.calculate_need(good)
            if need > 0:
                self._buy_good(buyer_id, buyer, good, need, agents)

    def _buy_good(self, buyer_id: str, buyer: Agent, good: str, need: float, agents: dict[str, Agent]):
        for offer in self._sorted_offers_for(good):
            if need <= 0 or buyer.get_money() <= 0:
                break
            if offer.seller_id == buyer_id:
                continue
            need = self._try_execute_transaction(buyer_id, buyer, good, need, offer, agents)

    def _sorted_offers_for(self, good: str) -> list[Offer]:
        available = [o for o in self._offers if o.good == good and o.quantity > 0]
        available.sort(key=lambda o: o.price)
        return available

    def _try_execute_transaction(self, buyer_id: str, buyer: Agent, good: str,
                                  need: float, offer: Offer, agents: dict[str, Agent]) -> float:
        buy_qty = self._calculate_buy_quantity(buyer, good, need, offer)
        if buy_qty >= self._config.min_trade:
            self._execute_transaction(buyer_id, buyer, good, buy_qty, offer, agents)
            need -= buy_qty
        return need

    def _calculate_buy_quantity(self, buyer: Agent, good: str, need: float, offer: Offer) -> float:
        effective_price = buyer.max_buy_price(good, offer.price)
        affordable = buyer.get_money() / effective_price
        return min(need, offer.quantity, affordable)

    def _execute_transaction(self, buyer_id: str, buyer: Agent, good: str,
                              qty: float, offer: Offer, agents: dict[str, Agent]):
        price = buyer.max_buy_price(good, offer.price)
        total = qty * price

        buyer.deduct_money(total)
        buyer.add_inventory(good, qty)

        seller = agents[offer.seller_id]
        seller.add_money(total)
        seller.record_sale(good, qty)

        offer.quantity -= qty

        self._transactions.append(Transaction(
            buyer_id=buyer_id,
            seller_id=offer.seller_id,
            good=good,
            quantity=qty,
            price=price,
            total=total
        ))

        return self._transactions

    def get_avg_prices(self) -> dict[str, Optional[float]]:
        prices = {}
        for good in GOODS:
            txns = [t for t in self._transactions if t.good == good]
            if txns:
                total_value = sum(t.total for t in txns)
                total_qty = sum(t.quantity for t in txns)
                prices[good] = total_value / total_qty if total_qty > 0 else None
            else:
                prices[good] = None
        return prices


class AgentFactory:
    """Creates agents with configurable skills and strategies"""

    SKILL_TEMPLATES = [
        {"food": 1.5, "wood": 0.4},  # food specialist
        {"food": 1.5, "wood": 0.5},  # food specialist
        {"food": 1.5, "wood": 1.5},  # generalist
        {"food": 1.5, "wood": 1.5},  # generalist
        {"food": 0.5, "wood": 1.5},  # wood specialist
        {"food": 0.4, "wood": 1.5},  # wood specialist
    ]

    def __init__(self, config: Config):
        self.config = config

    def create_agents(self, population: int = 12) -> dict[str, Agent]:
        agents = {}
        for i in range(population):
            skills = self.SKILL_TEMPLATES[i % len(self.SKILL_TEMPLATES)]
            agent_id = f"{chr(ord('A') + (i % 26))}{i // 26 if i >= 26 else ''}".strip()
            agents[agent_id] = self.create_agent(agent_id, dict(skills))
        return agents

    def create_agent(self, agent_id: str, skills: dict[str, float]) -> Agent:
        return Agent(agent_id, skills, self.config)


class World:
    def __init__(self, config: Optional[Config] = None,
                 agent_factory: Optional[AgentFactory] = None,
                 market: Optional[Market] = None):
        self.config = config or CONFIG
        self.factory = agent_factory or AgentFactory(self.config)
        self.day = 0
        self.agents = self.factory.create_agents()
        self.market = market or Market(self.config)
        self.history: list[DayRecord] = []
        self.last_prices = {g: self.config.initial_price for g in GOODS}

    def step(self) -> DayRecord:
        self.day += 1
        production = self._run_production()
        transactions = self._run_market()
        unmet_needs = self._run_consumption()
        self._run_price_adjustments()
        self._update_market_prices(unmet_needs)
        return self._record_day(production, transactions, unmet_needs)

    def _run_production(self) -> dict:
        production = {}
        for agent in self.agents.values():
            good = agent.decide_production(self.last_prices)
            amount, effort = agent.produce(good)
            production[agent.get_id()] = (good, amount, effort)
        return production

    def _run_market(self) -> list[Transaction]:
        self.market.reset_offers()
        for agent in self.agents.values():
            self.market.add_offers(agent.create_offers())
        return self.market.clear(self.agents)

    def _run_consumption(self) -> dict:
        unmet_needs = {}
        for agent in self.agents.values():
            unmet = agent.consume()
            if any(unmet[g] > 0 for g in GOODS):
                unmet_needs[agent.get_id()] = unmet
        return unmet_needs

    def _run_price_adjustments(self):
        for agent in self.agents.values():
            agent.adjust_prices()

    def _update_market_prices(self, unmet_needs: dict):
        avg_prices = self.market.get_avg_prices()
        for good in GOODS:
            price = avg_prices.get(good)
            if price is not None:
                self.last_prices[good] = price
            else:
                # No transactions - check if there was unmet demand
                total_unmet = sum(
                    unmet.get(good, 0) for unmet in unmet_needs.values()
                )
                if total_unmet > 0:
                    # Scarcity - raise price
                    self.last_prices[good] *= self.config.price_adjust_up_big

    def _record_day(self, production: dict, transactions: list, unmet_needs: dict) -> DayRecord:
        record = DayRecord(
            day=self.day,
            production=production,
            transactions=transactions,
            unmet_needs=unmet_needs,
            health={a.get_id(): a.get_health() for a in self.agents.values()},
            wealth={a.get_id(): a.get_money() for a in self.agents.values()},
            prices=dict(self.last_prices),
            rounds=self.market.get_rounds()
        )
        self.history.append(record)
        return record


class Display(Protocol):
    def render_day(self, record: DayRecord, world: World) -> str: ...
    def render_status(self, world: World) -> str: ...
    def render_agent(self, world: World, agent_id: str) -> str: ...
    def render_history(self, world: World) -> str: ...
    def render_help(self) -> str: ...


class VerboseDisplay:
    def render_day(self, record: DayRecord, world: World) -> str:
        lines = [f"\n{'='*50}", f"DAY {record.day}", "="*50]

        lines.append("\nProduction:")
        for agent_id in sorted(record.production.keys()):
            good, amount, effort = record.production[agent_id]
            lines.append(f"  {agent_id}: {amount:.1f} {good} (effort {effort:.1f})")

        lines.append("\nTransactions:")
        if record.transactions:
            for t in record.transactions:
                lines.append(f"  {t.seller_id} sells {t.quantity:.1f} {t.good} to {t.buyer_id} @ {t.price:.2f} = {t.total:.2f}")
        else:
            lines.append("  (none)")

        if record.unmet_needs:
            lines.append("\nUnmet Needs:")
            for agent_id, unmet in record.unmet_needs.items():
                needs = ", ".join(f"{g}: {v:.1f}" for g, v in unmet.items() if v > 0)
                lines.append(f"  {agent_id}: {needs}")

        lines.append("\nHealth:")
        health_str = "  " + " | ".join(f"{aid}:{h:.0f}" for aid, h in sorted(record.health.items()))
        lines.append(health_str)

        lines.append("\nWealth:")
        wealth_str = "  " + " | ".join(f"{aid}:{w:.1f}" for aid, w in sorted(record.wealth.items()))
        lines.append(wealth_str)
        total = sum(record.wealth.values())
        lines.append(f"  Total: {total:.1f}")

        lines.append("\nMarket Prices:")
        lines.append(f"  Food: {record.prices.get('food', 'N/A'):.2f} | Wood: {record.prices.get('wood', 'N/A'):.2f}")

        return "\n".join(lines)

    def render_status(self, world: World) -> str:
        lines = [f"\n{'='*50}", f"STATUS (Day {world.day})", "="*50]

        lines.append("\nAgents:")
        lines.append(f"  {'ID':<4} {'Money':>8} {'Food':>6} {'Wood':>6} {'Health':>7} {'Ask F':>7} {'Ask W':>7}")
        lines.append("  " + "-"*48)

        for aid in sorted(world.agents.keys()):
            a = world.agents[aid]
            lines.append(f"  {a.get_id():<4} {a.get_money():>8.1f} {a.get_inventory('food'):>6.1f} {a.get_inventory('wood'):>6.1f} {a.get_health():>7.0f} {a.get_ask_price('food'):>7.2f} {a.get_ask_price('wood'):>7.2f}")

        lines.append(f"\nLast Transaction Prices: Food={world.last_prices['food']:.2f} Wood={world.last_prices['wood']:.2f}")

        return "\n".join(lines)

    def render_agent(self, world: World, agent_id: str) -> str:
        if agent_id not in world.agents:
            return f"Unknown agent: {agent_id}"

        a = world.agents[agent_id]
        skills_str = ", ".join(f"{g}={a.get_skill(g)}" for g in GOODS)
        inv_str = ", ".join(f"{g}={a.get_inventory(g):.2f}" for g in GOODS)
        price_str = ", ".join(f"{g}={a.get_ask_price(g):.2f}" for g in GOODS)
        lines = [
            f"\n{'='*30}",
            f"AGENT {a.get_id()}",
            "="*30,
            f"Skills: {skills_str}",
            f"Money: {a.get_money():.2f}",
            f"Inventory: {inv_str}",
            f"Health: {a.get_health():.0f}",
            f"Ask Prices: {price_str}",
        ]
        return "\n".join(lines)

    def render_history(self, world: World) -> str:
        if not world.history:
            return "No history yet."

        lines = [f"\n{'='*50}", "HISTORY", "="*50]

        lines.append("\nPrice Trend:")
        lines.append(f"  {'Day':>4} {'Food':>8} {'Wood':>8}")
        for r in world.history[-10:]:
            lines.append(f"  {r.day:>4} {r.prices.get('food', 0):>8.2f} {r.prices.get('wood', 0):>8.2f}")

        lines.append("\nWealth Trend (total):")
        for r in world.history[-10:]:
            total = sum(r.wealth.values())
            lines.append(f"  Day {r.day}: {total:.1f}")

        return "\n".join(lines)

    def render_help(self) -> str:
        return """
Commands:
  [return]      - advance 1 day
  s [N]         - advance N days (default 1)
  status        - show current state
  agent X       - show agent X details
  history       - show price/wealth trends
  c             - switch to compact display
  q             - exit"""


class CompactDisplay:
    def __init__(self, max_money: float = 100.0, max_inventory: float = 10.0):
        self.max_money = max_money
        self.max_inventory = max_inventory
        self.prev_prices: dict[str, float] = {}

    def _bar(self, value: float, max_val: float, width: int, char: str = "#") -> str:
        filled = int((value / max_val) * width) if max_val > 0 else 0
        filled = min(filled, width)
        empty = width - filled
        return char * filled + "." * empty

    def _price_direction(self, good: str, current: float) -> str:
        prev = self.prev_prices.get(good)
        if prev is None:
            return " "
        if current > prev * 1.01:
            return "▲"
        if current < prev * 0.99:
            return "▼"
        return "─"

    def _agent_activity(self, agent_id: str, record: DayRecord) -> str:
        parts = []

        bought = {g: 0.0 for g in GOODS}
        sold = {g: 0.0 for g in GOODS}
        for t in record.transactions:
            if t.buyer_id == agent_id:
                bought[t.good] += t.quantity
            if t.seller_id == agent_id:
                sold[t.good] += t.quantity

        for g in GOODS:
            abbrev = g[0]
            if sold[g] > 0:
                parts.append(f"-{sold[g]:.0f}{abbrev}")
            if bought[g] > 0:
                parts.append(f"+{bought[g]:.0f}{abbrev}")

        if agent_id in record.unmet_needs:
            unmet = record.unmet_needs[agent_id]
            for g in GOODS:
                if unmet.get(g, 0) > 0:
                    parts.append(f"!{g[0]}")

        return " ".join(parts) if parts else ""

    def render_day(self, record: DayRecord, world: World) -> str:
        lines = [f"\n{'═'*22} DAY {record.day} {'═'*24}"]

        price_parts = []
        for g in GOODS:
            price = record.prices.get(g, 0)
            direction = self._price_direction(g, price)
            price_parts.append(f"{g.capitalize()} ${price:>5.2f}{direction}")
        rounds_info = f"  ({record.rounds} rounds)" if record.rounds > 1 else ""
        lines.append("  " + "   ".join(price_parts) + rounds_info)
        lines.append("  ------------- state -----------  ------ today ------")
        lines.append("      $        food   wood   hp     work    trades")

        for aid in sorted(world.agents.keys()):
            a = world.agents[aid]
            money_bar = self._bar(a.get_money(), self.max_money, 8, "$")
            food_bar = self._bar(a.get_inventory("food"), self.max_inventory, 4, "F")
            wood_bar = self._bar(a.get_inventory("wood"), self.max_inventory, 4, "W")
            health_bar = self._bar(a.get_health(), 100, 3, "H")

            _, _, effort = record.production[aid]
            effort_bar = self._bar(effort, world.config.max_effort, 4, "E")

            activity = self._agent_activity(aid, record)

            lines.append(f"{aid} [{money_bar}]  [{food_bar}] [{wood_bar}] [{health_bar}]  [{effort_bar}]  {activity}")

        for g in GOODS:
            self.prev_prices[g] = record.prices.get(g, 0)

        return "\n".join(lines)

    def render_status(self, world: World) -> str:
        lines = [f"\n{'═'*20} STATUS {'═'*20}"]
        lines.append(f"  Day {world.day}")
        lines.append("")

        price_parts = []
        for g in GOODS:
            price = world.last_prices.get(g, 0)
            price_parts.append(f"{g.capitalize()} ${price:.2f}")
        lines.append("  " + "   ".join(price_parts))
        lines.append("")

        lines.append("        $        food   wood   hp")
        for aid in sorted(world.agents.keys()):
            a = world.agents[aid]
            money_bar = self._bar(a.get_money(), self.max_money, 8, "$")
            food_bar = self._bar(a.get_inventory("food"), self.max_inventory, 4, "F")
            wood_bar = self._bar(a.get_inventory("wood"), self.max_inventory, 4, "W")
            health_bar = self._bar(a.get_health(), 100, 3, "H")
            lines.append(f"  {aid} [{money_bar}]  [{food_bar}] [{wood_bar}] [{health_bar}]")

        return "\n".join(lines)

    def render_agent(self, world: World, agent_id: str) -> str:
        if agent_id not in world.agents:
            return f"Unknown agent: {agent_id}"

        a = world.agents[agent_id]
        lines = [f"\n{'═'*20} AGENT {a.get_id()} {'═'*20}"]
        lines.append("  Skills: " + ", ".join(f"{g}={a.get_skill(g)}" for g in GOODS))
        lines.append(f"  Money:  ${a.get_money():.2f}")
        lines.append(f"  Food:   {a.get_inventory('food'):.2f}")
        lines.append(f"  Wood:   {a.get_inventory('wood'):.2f}")
        lines.append(f"  Health: {a.get_health():.0f}")
        return "\n".join(lines)

    def render_history(self, world: World) -> str:
        if not world.history:
            return "No history yet."

        lines = [f"\n{'═'*40} HISTORY {'═'*40}"]
        lines.append(f"  {'Day':>4}  {'Food':>8}  {'Wood':>8}")
        for r in world.history[-10:]:
            lines.append(f"  {r.day:>4}  ${r.prices.get('food', 0):>7.2f}  ${r.prices.get('wood', 0):>7.2f}")
        return "\n".join(lines)

    def render_help(self) -> str:
        return """
Commands:
  [return]      - advance 1 day
  s [N]         - advance N days (default 1)
  status        - show current state
  agent X       - show agent X details
  history       - show price/wealth trends
  v             - switch to verbose display
  q             - exit"""


def repl(display: Optional[Display] = None):
    world = World()
    current_display: Display = display or CompactDisplay()
    displays: dict[str, Display] = {"compact": CompactDisplay(), "verbose": VerboseDisplay()}

    print("\n" + "═"*50)
    print("VILLAGE ECONOMY SIMULATION v0")
    print("═"*50)
    print("\nAgents:")
    print("      food  wood")
    for aid in sorted(world.agents.keys()):
        a = world.agents[aid]
        print(f"  {aid}   {a.get_skill('food'):>3.1f}   {a.get_skill('wood'):>3.1f}")
    print(current_display.render_help())

    while True:
        try:
            cmd = input("\n> ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not cmd:
            cmd = "s"

        parts = cmd.split()
        action = parts[0]

        if action == "?":
            print(current_display.render_help())
            continue

        if action in ("quit", "q"):
            print("Goodbye!")
            break

        elif action == "s":
            n = 1
            if len(parts) >= 2:
                try:
                    n = int(parts[1])
                except ValueError:
                    print("Invalid number")
                    continue

            for _ in range(n):
                record = world.step()
                print(current_display.render_day(record, world))

        elif action == "status":
            print(current_display.render_status(world))

        elif action == "agent":
            if len(parts) < 2:
                print("Usage: agent X")
                continue
            print(current_display.render_agent(world, parts[1].upper()))

        elif action == "history":
            print(current_display.render_history(world))

        elif action == "v":
            current_display = displays["verbose"]
            print("Switched to verbose display")

        elif action == "c":
            current_display = displays["compact"]
            print("Switched to compact display")

        else:
            print(f"Unknown command: {cmd}")


if __name__ == "__main__":
    repl()
