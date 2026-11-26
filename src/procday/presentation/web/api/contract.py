"""The OpenAPI document every frontend is built from: web/openapi.json, shared by all of web/frontends/*."""

import json
from pathlib import Path

from procday.presentation.web.api.app import create_app

CONTRACT_PATH = Path(__file__).parents[1] / "openapi.json"


def openapi_text() -> str:
    # The schema comes from the routes alone, so no service is needed.
    return json.dumps(create_app(None).openapi(), indent=2, sort_keys=True) + "\n"
