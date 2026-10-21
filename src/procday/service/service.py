from procday.persistence.interface import UserRepository
from typing import List

class Service:
    def __init__(self, repository: UserRepository) -> None:
        self.repository = repository

    def get_user_names(self, user_ids: List[int]) -> List[str]:
        users = [self.repository.get(user_id) for user_id in user_ids]
        return [user.name for user in users]

    