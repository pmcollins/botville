# Refactoring Preferences

## SOLID Principles

- **Single Responsibility**: Extract classes when one class does too much (e.g., AgentFactory from World, ProductionStrategy from Agent)
- **Open/Closed**: Use Protocol-based strategies for pluggable behavior (PricingStrategy, ProductionStrategy)
- **Dependency Inversion**: Inject dependencies via constructors instead of using globals

## Encapsulation

- Make fields private with `_` prefix
- Provide accessor methods (`get_X()`) for reading state
- Provide mutator methods (`add_X()`, `deduct_X()`, `record_X()`) for modifying state
- External code should never directly access internal fields

## Decoupling

- **Pass specific args, not entire objects**: Strategy methods should receive only the data they need, not the whole object
  ```python
  # Bad
  def get_effort(self, agent: Agent) -> float

  # Good
  def get_effort(self, inventory: dict[str, float], health: float) -> float
  ```

- **Return values instead of mutating**: Strategies should return new values rather than mutating passed objects
  ```python
  # Bad
  def adjust_price(self, agent: Agent, good: str) -> None:
      agent.set_price(good, new_price)

  # Good
  def adjust_price(self, listed: float, sold: float, current: float) -> float:
      return new_price
  ```

## Agent-Centric Design

- Decision-making logic belongs with agents, not with abstract entities like "Market"
- The Market facilitates transactions but has no agency of its own
- Agents make all economic decisions (pricing, production, buying)

## Code Hygiene

- Remove unused methods after refactoring
- Use mypy for type checking
- Use `0.0` instead of `0` in float contexts to satisfy type checkers
- Add `Optional[]` to parameters with `None` defaults

## Immutability

- Prefer immutable types where possible
- Mutability is acceptable but be intentional about it
- Confine mutable state to fewer classes (e.g., Agent holds state, strategies are stateless)
- Strategies should be pure functions operating on data, not stateful objects

## Dataclasses

- Config, Offer, Transaction, DayRecord are value objects - direct field access is acceptable
- These are DTOs, not objects with behavior
- Consider using `frozen=True` for truly immutable dataclasses
