from procday.persistence.interface import UserRepository
from procday.persistence.factory import PersistenceFactory
from procday.domain.user import User
from typing import List
from procday.logging.logging import get_logger

logger = get_logger(__name__)

class Service:
    def __init__(self, repo_factory: PersistenceFactory, from_db = True) -> None:
        self.repo_factory = repo_factory
        self.from_db = from_db
        logger.info(f"Initializing Service, from db: {from_db}")

    def get_user_names(self, user_ids: List[int]) -> List[str]:
        logger.info(f"Service: getting user names for {user_ids}")
        with self.repo_factory.create_user_repo(from_db=self.from_db) as repo:
            users = [repo.get(user_id) for user_id in user_ids]
            return [f"{user.id}-{user.name}" for user in users if user is not None]

    def create_user(self, name, uid = -1, email=None, address=None):
        logger.info(f"Service: creating user {name} with uid {uid}")
        with self.repo_factory.create_user_repo(from_db=self.from_db) as repo:
            user = User(id=uid, name=name, email=email, address=address)
            repo.create(user)
            return user

    