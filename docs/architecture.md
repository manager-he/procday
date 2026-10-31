# Layered Architecture

## Layers

1. **Presentation** — Handles user input and formats output. Use [](../src/procday/console.py) for current simple interaction. It depends on business layer to submit user request. 
2. **Service** — Business layer, perform complex bussiness logic. It depends on persistence layer to load and store data.
4. **Persistence** — Use Repository Pattern Design to determine how data is stored, loaded and updated. It offers interface for abstract data access object (create, update, delete, get) [](../src/procday/persistence/interface.py)
3. **Domain** — Defines shared dataclass, transmitted accross layers. It contains the core data features relected on dataset.

other layers:
* **logging** - Config onece, provide get logger interface shared by all layers to record logs.


## Life Circle

globle config in main, create repo factory, service, console, run console (loop inside)
user repo factory to create two different repo: in memory repo and db repo
When console get a instruction from user, it pass it to service, service use repo factory to create a stateless repo with session. service execute business logic and use repo API to connect with db. When a service is finished, the session is automatically commited and released.


## Design Principles

Isolate each layers, domain is shared by different layers so it is convinient to transfer information but the data is also untrustworthy.


# Persistence

interface

User: create, update, delete, get, search
