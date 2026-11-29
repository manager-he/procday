USER_NAME_MAX_LENGTH = 30


class User:
    def __init__(self, id, name, email = None, address = None) -> None:
        self._id = id
        self.name = name
        self.email = email
        self.address = address

    @property
    def id(self):
        return self._id