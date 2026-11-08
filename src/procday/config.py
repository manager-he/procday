import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import List

CONFIG_PATH = Path(__file__).resolve().parents[2] / "config.toml"


@dataclass(frozen=True)
class UserConfig:
    ids: List[int]
    default_id: int


def load_user_config(path: Path = CONFIG_PATH) -> UserConfig:
    with path.open("rb") as file:
        data = tomllib.load(file)["users"]
    config = UserConfig(ids=list(data["ids"]), default_id=int(data["default_id"]))
    if config.default_id not in config.ids:
        raise ValueError(f"users.default_id {config.default_id} must be listed in users.ids")
    return config
