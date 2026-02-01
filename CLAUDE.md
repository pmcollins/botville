# Project Guidelines

## Code Style

### Immutability
- Prefer immutable types where possible
- Mutability is acceptable but be intentional about it
- Confine mutable state to fewer classes (e.g., Agent holds state, strategies are stateless)
- Strategies should be pure functions operating on data, not stateful objects

### Encapsulation
- Make fields private with `_` prefix
- Provide accessor methods (`get_X()`) for reading state
- Provide mutator methods (`add_X()`, `deduct_X()`, `record_X()`) for modifying state
- External code should never directly access internal fields

### Decoupling
- Pass specific args to functions, not entire objects
- Return values instead of mutating parameters
- Strategies receive only the data they need

### SOLID
- Single Responsibility: Extract classes when one does too much
- Open/Closed: Use Protocol-based strategies for pluggable behavior
- Dependency Inversion: Inject dependencies via constructors, avoid globals

### Agent-Centric Design
- Decision-making logic belongs with agents, not abstract entities like "Market"
- Agents make all economic decisions; Market only facilitates transactions

### Code Hygiene
- Remove unused methods after refactoring
- Use mypy for type checking
- Use `0.0` instead of `0` in float contexts
- Add `Optional[]` to parameters with `None` defaults

### Dataclasses
- Config, Offer, Transaction, DayRecord are value objects - direct field access is acceptable
- Consider `frozen=True` for truly immutable dataclasses
