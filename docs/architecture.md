# Layered Architecture

## Layers

1. **Presentation** — Handles user input and formats output. Use [](../src/procday/console.py) for current simple interaction. It depends on business layer to submit user request. 
2. **Service** — Business layer, perform complex bussiness logic. It depends on persistence layer to load and store data.
4. **Persistence** — Use Repository Pattern Design to determine how data is stored, loaded and updated. It offers interface for abstract data access object (create, update, delete, get) [](../src/procday/persistence/interface.py)
3. **Domain** — Defines shared dataclass, transmitted accross layers. It contains the core data features relected on dataset.

