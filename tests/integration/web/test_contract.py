from procday.presentation.web.api.contract import CONTRACT_PATH, openapi_text


def test_shared_contract_matches_the_api():
    assert CONTRACT_PATH.read_text() == openapi_text(), (
        "the API changed; run `uv run python scripts/export_openapi.py` and update the frontends")
