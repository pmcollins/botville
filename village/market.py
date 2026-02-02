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
        self._rounds: int = 0
        self._total_listed: dict[str, float] = {g: 0.0 for g in GOODS}

    def get_rounds(self) -> int:
        return self._rounds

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
