from typing import Protocol

from .config import GOODS
from .models import DayRecord
from .world import World


class Display(Protocol):
    def render_day(self, record: DayRecord, world: World) -> str: ...
    def render_status(self, world: World) -> str: ...
    def render_agent(self, world: World, agent_id: str) -> str: ...
    def render_agent_day(self, record: DayRecord, world: World, agent_id: str) -> str: ...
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

        if record.total_inventory:
            lines.append("\nEconomy:")
            lines.append(f"  Total Money: {record.total_money:.1f}")
            lines.append(f"  Total Inventory: Food={record.total_inventory.get('food', 0):.1f}, Wood={record.total_inventory.get('wood', 0):.1f}")
            if record.total_produced:
                lines.append(f"  Produced: Food={record.total_produced.get('food', 0):.1f}, Wood={record.total_produced.get('wood', 0):.1f}")
            if record.total_listed and record.total_sold:
                lines.append(f"  Listed: Food={record.total_listed.get('food', 0):.1f}, Wood={record.total_listed.get('wood', 0):.1f}")
                lines.append(f"  Sold: Food={record.total_sold.get('food', 0):.1f}, Wood={record.total_sold.get('wood', 0):.1f}")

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

    def render_agent_day(self, record: DayRecord, world: World, agent_id: str) -> str:
        if agent_id not in world.agents:
            return f"Unknown agent: {agent_id}"

        a = world.agents[agent_id]
        lines = [f"\n  ┌─ {agent_id} Day {record.day} ─────────────────────────"]

        # Production
        good, amount, effort = record.production[agent_id]
        if amount > 0:
            lines.append(f"  │ Produced: {amount:.1f} {good} (effort {effort:.1f})")
        else:
            lines.append(f"  │ Produced: nothing (resting)")

        # Trades
        buys = [(t.good, t.quantity, t.price, t.seller_id) for t in record.transactions if t.buyer_id == agent_id]
        sells = [(t.good, t.quantity, t.price, t.buyer_id) for t in record.transactions if t.seller_id == agent_id]

        if sells:
            lines.append(f"  │ Sold:")
            for good, qty, price, buyer in sells:
                lines.append(f"  │   {qty:.1f} {good} to {buyer} @ ${price:.2f} = ${qty*price:.2f}")
        if buys:
            lines.append(f"  │ Bought:")
            for good, qty, price, seller in buys:
                lines.append(f"  │   {qty:.1f} {good} from {seller} @ ${price:.2f} = ${qty*price:.2f}")

        # Unmet needs
        if agent_id in record.unmet_needs:
            unmet = record.unmet_needs[agent_id]
            needs = ", ".join(f"{g}: {v:.1f}" for g, v in unmet.items() if v > 0)
            lines.append(f"  │ Unmet needs: {needs}")

        # End state
        lines.append(f"  │ State: ${a.get_money():.1f}  food:{a.get_inventory('food'):.1f}  wood:{a.get_inventory('wood'):.1f}  hp:{a.get_health():.0f}")
        lines.append(f"  └ Ask prices: food=${a.get_ask_price('food'):.2f}  wood=${a.get_ask_price('wood'):.2f}")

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
  follow X      - follow agent X (show detailed activity each day)
  follow        - stop following
  history       - show price/wealth trends
  c             - switch to compact display
  q             - exit"""


class CompactDisplay:
    def __init__(self, max_money: float = 100.0, max_inventory: float = 10.0):
        self.max_money = max_money
        self.max_inventory = max_inventory
        self.prev_prices: dict[str, float] = {}

    def _bar(self, value: float, max_val: float, width: int, char: str = "█") -> str:
        filled = int((value / max_val) * width) if max_val > 0 else 0
        filled = min(filled, width)
        empty = width - filled
        return char * filled + "░" * empty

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
        box_width = 52
        lines = [f"\n{'═'*22} DAY {record.day} {'═'*24}"]

        # Price line
        price_parts = []
        for g in GOODS:
            price = record.prices.get(g, 0)
            direction = self._price_direction(g, price)
            price_parts.append(f"{g.capitalize()} ${price:>5.2f}{direction}")
        rounds_info = f"  ({record.rounds} rounds)" if record.rounds > 1 else ""
        price_line = "  " + "   ".join(price_parts) + rounds_info

        # Summary line
        summary_line = ""
        if record.total_inventory:
            total_inv = sum(record.total_inventory.values())
            total_prod = sum(record.total_produced.values()) if record.total_produced else 0
            total_listed = sum(record.total_listed.values()) if record.total_listed else 0
            total_sold = sum(record.total_sold.values()) if record.total_sold else 0
            summary_line = f"  inv:{total_inv:>5.1f}  prod:{total_prod:>5.1f}  listed:{total_listed:>5.1f}  sold:{total_sold:>5.1f}"

        # Box with prices and summary
        lines.append("┌" + "─" * box_width + "┐")
        lines.append("│" + price_line.ljust(box_width) + "│")
        if summary_line:
            lines.append("│" + summary_line.ljust(box_width) + "│")
        lines.append("└" + "─" * box_width + "┘")

        lines.append("  ------------- state -----------  ------ today ------")
        lines.append("      $        food   wood   hp     work    trades")

        for aid in sorted(world.agents.keys()):
            a = world.agents[aid]
            money_bar = self._bar(a.get_money(), self.max_money, 8, "●")
            food_bar = self._bar(a.get_inventory("food"), self.max_inventory, 4, "●")
            wood_bar = self._bar(a.get_inventory("wood"), self.max_inventory, 4, "●")
            health_bar = self._bar(a.get_health(), 100, 3, "♥")

            _, _, effort = record.production[aid]
            effort_bar = self._bar(effort, world.config.max_effort, 4, "●")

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
            money_bar = self._bar(a.get_money(), self.max_money, 8, "●")
            food_bar = self._bar(a.get_inventory("food"), self.max_inventory, 4, "●")
            wood_bar = self._bar(a.get_inventory("wood"), self.max_inventory, 4, "●")
            health_bar = self._bar(a.get_health(), 100, 3, "♥")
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

    def render_agent_day(self, record: DayRecord, world: World, agent_id: str) -> str:
        if agent_id not in world.agents:
            return f"Unknown agent: {agent_id}"

        a = world.agents[agent_id]
        lines = [f"  ┌─ {agent_id} ───────────────────────────────"]

        # Calculate intermediate states by working backwards from final state
        final_money = a.get_money()
        final_inv = {g: a.get_inventory(g) for g in GOODS}

        # Get production info
        prod_good, prod_amount, effort = record.production[agent_id]

        # Get trade effects
        bought = {g: 0.0 for g in GOODS}
        sold = {g: 0.0 for g in GOODS}
        money_spent = 0.0
        money_earned = 0.0
        buys = []
        sells = []
        for t in record.transactions:
            if t.buyer_id == agent_id:
                bought[t.good] += t.quantity
                money_spent += t.total
                buys.append((t.good, t.quantity, t.price, t.seller_id))
            if t.seller_id == agent_id:
                sold[t.good] += t.quantity
                money_earned += t.total
                sells.append((t.good, t.quantity, t.price, t.buyer_id))

        # Get consumption (1.0 per good, or less if unmet)
        consumed = {}
        for g in GOODS:
            if agent_id in record.unmet_needs and record.unmet_needs[agent_id].get(g, 0) > 0:
                # Partially consumed (had less than daily_consumption)
                consumed[g] = world.config.daily_consumption - record.unmet_needs[agent_id][g]
            else:
                consumed[g] = world.config.daily_consumption

        # Reconstruct states (working backwards)
        # final = start + production + bought - sold - consumed
        # start = final - production - bought + sold + consumed
        start_inv = {
            g: final_inv[g] - (prod_amount if g == prod_good else 0) - bought[g] + sold[g] + consumed[g]
            for g in GOODS
        }
        start_money = final_money + money_spent - money_earned

        after_prod_inv = {
            g: start_inv[g] + (prod_amount if g == prod_good else 0)
            for g in GOODS
        }

        after_trade_inv = {
            g: after_prod_inv[g] + bought[g] - sold[g]
            for g in GOODS
        }
        after_trade_money = start_money - money_spent + money_earned

        # 1. Beginning of day
        lines.append(f"  │ START   ${start_money:>5.1f}  f:{start_inv['food']:>4.1f}  w:{start_inv['wood']:>4.1f}")

        # 2. Production
        if prod_amount > 0:
            lines.append(f"  │ PRODUCE +{prod_amount:.1f} {prod_good} (effort {effort:.1f})")
        else:
            lines.append(f"  │ PRODUCE (resting)")
        lines.append(f"  │         ${start_money:>5.1f}  f:{after_prod_inv['food']:>4.1f}  w:{after_prod_inv['wood']:>4.1f}")

        # 3. Trades
        if sells or buys:
            lines.append(f"  │ TRADE")
            for good, qty, price, buyer in sells:
                lines.append(f"  │         -{qty:.1f}{good[0]} → {buyer} @ ${price:.1f} = +${qty*price:.1f}")
            for good, qty, price, seller in buys:
                lines.append(f"  │         +{qty:.1f}{good[0]} ← {seller} @ ${price:.1f} = -${qty*price:.1f}")
            lines.append(f"  │         ${after_trade_money:>5.1f}  f:{after_trade_inv['food']:>4.1f}  w:{after_trade_inv['wood']:>4.1f}")
        else:
            lines.append(f"  │ TRADE   (none)")

        # 4. Consumption & final state
        lines.append(f"  │ CONSUME -{consumed['food']:.1f}f -{consumed['wood']:.1f}w")
        if agent_id in record.unmet_needs:
            unmet = record.unmet_needs[agent_id]
            needs = ", ".join(f"!{g[0]}" for g, v in unmet.items() if v > 0)
            if needs:
                lines.append(f"  │         UNMET: {needs}")
        lines.append(f"  └ END     ${final_money:>5.1f}  f:{final_inv['food']:>4.1f}  w:{final_inv['wood']:>4.1f}  hp:{a.get_health():.0f}")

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
  follow X      - follow agent X (show detailed activity each day)
  follow        - stop following
  history       - show price/wealth trends
  v             - switch to verbose display
  q             - exit"""
