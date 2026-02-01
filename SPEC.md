# Village Economy Simulation - Specification

A simple economic simulation demonstrating emergent price discovery, specialization, and market dynamics.

## Overview

Six agents live in a village, producing and trading two goods (food and wood). Each agent has different skills, creating natural specialization. Agents must consume both goods daily to survive.

## Agents

### Skills
Each agent has production skills for each good (units produced per effort):

| Agent | Food Skill | Wood Skill | Type |
|-------|------------|------------|------|
| A | 1.5 | 0.4 | Food specialist |
| B | 1.5 | 0.5 | Food specialist |
| C | 1.5 | 1.5 | Generalist |
| D | 1.5 | 1.5 | Generalist |
| E | 0.5 | 1.5 | Wood specialist |
| F | 0.4 | 1.5 | Wood specialist |

### Initial State
- Money: $20
- Inventory: 1 unit of each good
- Health: 100

## Daily Cycle

Each day proceeds in four phases:

### 1. Production
- **Choose good**: Pick the good with highest `price × skill`
- **Calculate effort**: Based on inventory shortage and health
  - `shortage = sum of (target - inventory) for each good where inventory < target`
  - `target = daily_consumption (1) + buffer_days (2) = 3`
  - Low health increases effort (survival instinct)
- **Skip if surplus**: Don't produce if inventory >= target AND healthy
- **Produce**: `amount = effort × skill`

### 2. Market (Multiple Rounds)
Trading continues in rounds until no more trades occur (max 10 rounds).

#### Each Round:
1. **Create offers**: Agents list surplus inventory (above 3-unit reserve)
2. **Buyers shuffled**: Random order each round
3. **Buying**: Each buyer tries to purchase goods they're short on
   - Prioritize lowest inventory goods
   - Buy from cheapest offers first
   - Minimum trade size: 0.5 units
4. **Desperation pricing**: Buyers pay up to 2x based on:
   - Health deficit: `(1 - health/100)`
   - Inventory deficit: `(1 - inventory/target)`
   - Final multiplier: `1 + max(health_desperation, inventory_desperation)`
5. **Intra-day adjustment**: Sellers who sold out raise prices 5% and re-list

### 3. Consumption
- Each agent consumes 1 unit of each good
- **Unmet needs**: If inventory < 1, lose 10 health per missing good
- **Recovery**: If all needs met, recover 5 health (max 100)

### 4. Price Adjustment
Each agent adjusts their ask prices based on sales:

| Sold Ratio | Adjustment |
|------------|------------|
| 100% | +10% |
| 80-99% | +5% |
| 20-79% | No change (stable zone) |
| 1-19% | -5% |
| 0% | -10% |

### Market Price Updates
- If transactions occurred: market price = average transaction price
- If no transactions but unmet demand: market price rises 10% (scarcity signal)

## Key Mechanics

### Effort Calculation
```
effort = min_effort + (shortage / num_goods) × (max_effort - min_effort)
```
Where:
- `min_effort = 0.0` (can completely stop working)
- `max_effort = 1.4`
- Health urgency overrides shortage-based effort

### Price Discovery
Prices emerge from:
1. Individual agent ask prices (adjusted based on sales)
2. Desperation premiums (buyers pay more when desperate)
3. Scarcity signals (prices rise when goods unavailable)
4. Multiple trading rounds (intra-day price adjustment)

### Specialization
- Agents naturally specialize based on comparative advantage
- Specialists produce more of their good but depend on trade
- Switching production is free (no switching cost)

## Architecture

### Agent-Centric Design
All decision-making logic lives in the Agent class. The Market only facilitates transactions—it has no agency of its own.

### Pluggable Pricing Strategy
Each agent has a `PricingStrategy` that controls:
- `adjust_ask_price(agent, good)` - end-of-day price adjustment based on sales
- `on_sold_out(agent, good)` - mid-day reaction to selling out
- `max_buy_price(agent, good, base_price)` - willingness to pay (desperation pricing)

The default `StandardPricing` implements the behaviors documented above. Different agents can use different strategies.

## Configuration

```python
initial_money = 20.0
initial_inventory = 1.0
initial_health = 100.0
initial_price = 10.0
max_effort = 1.4
min_effort = 0.0
buffer_days = 2
daily_consumption = 1.0
health_penalty = 10.0
health_recovery = 5.0
min_price = 0.01
min_trade = 0.5
```

## Display

### Compact Display Format
```
══════════════════════ DAY N ════════════════════════
  Food $XX.XX▲   Wood $XX.XX▼  (N rounds)
  ------------- state -----------  ------ today ------
      $        food   wood   hp     work    trades
A [$$$$$$$$]  [FFFF] [WWWW] [HHH]  [EEEE]  -2f +1w
```

- `$`: Money (8 chars, max $100)
- `F/W`: Inventory (4 chars each, max 10 units)
- `H`: Health (3 chars, max 100)
- `E`: Effort (4 chars, max 1.4)
- `-Nf/+Nw`: Sold/bought goods
- `!f/!w`: Unmet needs (starvation)
- `▲▼─`: Price direction vs previous day

## Known Dynamics

### Healthy Economy
- Prices stabilize around production costs
- Agents maintain buffer inventory
- Multiple trading rounds clear the market

### Stress Patterns
- **Scarcity spiral**: Low supply → high prices → desperate buying → price spikes
- **Liquidity trap**: Agent has goods but no buyers → no money → can't buy what they need
- **Specialist vulnerability**: Agents dependent on trade suffer when market is thin
