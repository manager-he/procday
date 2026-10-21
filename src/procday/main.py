from procday.console import Console
from procday.persistence.memory import InMemoryUserRepository
from procday.service.service import Service
from procday.domain.user import User
repo = InMemoryUserRepository()

def main():
    u1 = User(1, "name1")
    u2 = User(2, "name2")
    u3 = User(3, "name3")
    repo.create(u1)
    repo.create(u2)
    repo.create(u3)

    service = Service(repo)
    ui = Console(service)
    ui.run()