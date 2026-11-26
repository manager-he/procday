"""Write the API contract to web/openapi.json: `uv run python scripts/export_openapi.py`.

Every frontend in web/frontends/ is built from this file; tests/integration/web/test_contract.py fails
when it is stale.
"""

from procday.presentation.web.api.contract import CONTRACT_PATH, openapi_text

if __name__ == "__main__":
    CONTRACT_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONTRACT_PATH.write_text(openapi_text())
    print(f"wrote {CONTRACT_PATH}")
