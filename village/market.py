import random
from typing import Optional

from .config import Config, GOODS
from .models import Offer, Transaction
from .agent import Agent


class Market:
    def __init__(self, config: Config):
        self._config = config
        self._offers: list[Offer] = []
        self._transactions: list[Transaction] = []
        self._total_listed: dict[str, float] = {g: 0.0 for g in GOODS}

    def get_total_listed(self) -> dict[str, float]:
        return dict(self._total_listed)

    def get_total_sold(self) -> dict[str, float]:
        sold = {g: 0.0 for g in GOODS}
        for t in self._transactions:
            sold[t.good] += t.quantity
        return sold

    def reset_offers(self) -> None:
        self._offers = []
        self._total_listed = {g: 0.0 for g in GOODS}

    def add_offers(self, offers: list[Offer]) -> None:
        self._offers.extend(offers)
        for offer in offers:
            self._total_listed[offer.good] += offer.quantity

    def clear(self, agents: dict[str, Agent]) -> list[Transaction]:
        self._transactions = []
        max_rounds = 5

        for _ in range(max_rounds):
            trades_this_round = self._run_trading_round(agents)

            if trades_this_round == 0:
                break

            # Intraday price adjustment
            self._adjust_offer_prices(agents)

        return self._transactions

    def _run_trading_round(self, agents: dict[str, Agent]) -> int:
        trades_before = len(self._transactions)
        for buyer_id in self._shuffled_buyer_ids(agents):
            buyer = agents[buyer_id]
            self._process_buyer(buyer_id, buyer, agents)
        return len(self._transactions) - trades_before

    def _adjust_offer_prices(self, agents: dict[str, Agent]) -> None:
        """Adjust prices based on what sold: lower unsold, raise sold-out."""
        for offer in self._offers:
            if offer.quantity > 0:
                # Didn't sell out - lower price to attract buyers
                offer.price *= 0.9  # 10% discount
                offer.price = max(self._config.min_price, offer.price)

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
        seller.add_inventory(good, -qty)  # seller loses goods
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
