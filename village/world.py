from typing import Optional

from .config import Config, CONFIG, GOODS
from .models import DayRecord, Transaction
from .agent import Agent
from .market import Market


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
