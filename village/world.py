from typing import Optional

from .config import Config, CONFIG, GOODS
from .models import DayRecord, Transaction
from .agent import Agent
from .market import Market
from .strategies import SignalPriceStrategy, StandardSignalPricing


DEFAULT_SKILL_TEMPLATES = [
    # Food specialists (high food, low wood)
    {"food": 1.5, "wood": 0.3},
    {"food": 1.5, "wood": 0.4},
    {"food": 1.5, "wood": 0.5},
    {"food": 1.5, "wood": 0.6},
    # Generalists (balanced, but varied to avoid herd behavior)
    {"food": 1.3, "wood": 1.5},  # slight wood lean
    {"food": 1.4, "wood": 1.4},  # balanced
    {"food": 1.5, "wood": 1.4},  # slight food lean
    {"food": 1.6, "wood": 1.3},  # food lean
    # Wood specialists (high wood, low food)
    {"food": 0.6, "wood": 1.5},
    {"food": 0.5, "wood": 1.5},
    {"food": 0.4, "wood": 1.5},
    {"food": 0.3, "wood": 1.5},
]


class AgentFactory:
    """Creates agents with configurable skills and strategies"""

    def __init__(self, config: Config,
                 skill_templates: Optional[list[dict[str, float]]] = None):
        self.config = config
        self.skill_templates = skill_templates or DEFAULT_SKILL_TEMPLATES

    def create_agents(self, population: int = 12) -> dict[str, Agent]:
        agents = {}
        for i in range(population):
            skills = self.skill_templates[i % len(self.skill_templates)]
            agent_id = f"{chr(ord('A') + (i % 26))}{i // 26 if i >= 26 else ''}".strip()
            agents[agent_id] = self.create_agent(agent_id, dict(skills))
        return agents

    def create_agent(self, agent_id: str, skills: dict[str, float]) -> Agent:
        return Agent(agent_id, skills, self.config)


class World:
    def __init__(self, config: Optional[Config] = None,
                 agent_factory: Optional[AgentFactory] = None,
                 market: Optional[Market] = None,
                 signal_pricing: Optional[SignalPriceStrategy] = None):
        self.config = config or CONFIG
        self.factory = agent_factory or AgentFactory(self.config)
        self.day = 0
        self.agents = self.factory.create_agents()
        self.market = market or Market(self.config)
        self._signal_pricing = signal_pricing or StandardSignalPricing(self.config)
        self.history: list[DayRecord] = []
        self.last_prices = {g: self.config.initial_price for g in GOODS}
        self._price_history: dict[str, list[float]] = {g: [] for g in GOODS}

    def get_signal_prices(self) -> dict[str, float]:
        """Return moving average prices for production decisions."""
        signal = {}
        for good in GOODS:
            history = self._price_history[good]
            if not history:
                signal[good] = self.config.initial_price
            else:
                window = history[-self.config.price_ma_window:]
                signal[good] = sum(window) / len(window)
        return signal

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
        signal_prices = self.get_signal_prices()
        for agent in self.agents.values():
            good = agent.decide_production(signal_prices)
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
                self.last_prices[good] = self._signal_pricing.adjust_for_scarcity(
                    self.last_prices[good], total_unmet
                )
            # Track price history for moving average
            self._price_history[good].append(self.last_prices[good])

    def _record_day(self, production: dict, transactions: list, unmet_needs: dict) -> DayRecord:
        # Calculate diagnostics
        total_money = sum(a.get_money() for a in self.agents.values())
        total_inventory = {
            g: sum(a.get_inventory(g) for a in self.agents.values())
            for g in GOODS
        }
        total_produced = {g: 0.0 for g in GOODS}
        for agent_id, (good, amount, effort) in production.items():
            total_produced[good] += amount

        record = DayRecord(
            day=self.day,
            production=production,
            transactions=transactions,
            unmet_needs=unmet_needs,
            health={a.get_id(): a.get_health() for a in self.agents.values()},
            wealth={a.get_id(): a.get_money() for a in self.agents.values()},
            prices=dict(self.last_prices),
            total_money=total_money,
            total_inventory=total_inventory,
            total_produced=total_produced,
            total_listed=self.market.get_total_listed(),
            total_sold=self.market.get_total_sold(),
        )
        self.history.append(record)
        return record
