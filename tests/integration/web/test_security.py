"""The web API under attack from a browser or a hostile local client: cross-site requests, DNS rebinding,
mass assignment, path traversal into the frontend folder, and input that should be a 4xx but is not.
No request may be a 500, change data it should not, or leak files or internals."""

import pytest
from fastapi.testclient import TestClient

from procday.domain.kinds import TASK
from procday.presentation.web.api.app import create_app
from tests.known_issues import known_issue

CREATE_PATHS = {"tasks": {"title": "t"}, "events": {"title": "e"}, "reminders": {"title": "r"},
                "records": {"title": "r", "value": "1", "unit": "USD"}}


@pytest.fixture
def raw_client(service):
    """A client that returns 500 responses instead of raising the server's exception."""
    return TestClient(create_app(service), raise_server_exceptions=False)


@pytest.fixture
def site(service, tmp_path):
    """A client for an app serving a built frontend, with a secret file next to the build folder."""
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>app</html>")
    (dist / "assets" / "app.js").write_text("console.log('app')")
    (tmp_path / "secret.txt").write_text("TOP-SECRET")
    return TestClient(create_app(service, frontend_dir=dist), raise_server_exceptions=False)


def stored_tasks(service):
    return service.list(TASK, include_undated=True)


# Cross-site requests from a page in the user's browser.

@pytest.mark.parametrize("headers, body", [
    ({"Content-Type": "text/plain"}, '{"title": "csrf"}'),
    ({"Content-Type": "application/x-www-form-urlencoded"}, "title=csrf"),
    ({"Content-Type": "multipart/form-data; boundary=x"}, '--x\r\nContent-Disposition: form-data; name="title"\r\n\r\ncsrf\r\n--x--'),
    ({}, '{"title": "csrf"}'),
])
def test_requests_a_page_can_send_without_a_preflight_cannot_write(raw_client, service, headers, body):
    response = raw_client.post("/api/tasks", content=body, headers=headers)
    assert response.status_code == 422
    assert stored_tasks(service) == []


def test_other_origins_are_not_allowed_to_read_responses(raw_client):
    response = raw_client.get("/api/user", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in response.headers


def test_other_origins_get_no_preflight_approval(raw_client):
    response = raw_client.options("/api/tasks/1", headers={"Origin": "https://evil.example",
                                                           "Access-Control-Request-Method": "DELETE"})
    assert "access-control-allow-origin" not in response.headers
    assert response.status_code >= 400


@pytest.mark.parametrize("host", ["localhost:8000", "127.0.0.1:8000", "testserver"])
def test_requests_for_this_machine_are_served(raw_client, host):
    assert raw_client.get("/api/user", headers={"Host": host}).status_code == 200


@known_issue("Web API accepts any Host header")
@pytest.mark.parametrize("host", ["evil.example", "evil.example:8000", "127.0.0.1.nip.io"])
def test_requests_for_another_host_are_refused(raw_client, host):
    assert raw_client.get("/api/user", headers={"Host": host}).status_code == 400


# Mass assignment.

@pytest.mark.parametrize("path", CREATE_PATHS)
@pytest.mark.parametrize("field, value", [("id", 99), ("user_id", 2), ("recurrence_id", 1),
                                          ("completed_at", "2026-01-01T00:00:00"), ("kind", "task")])
def test_fields_the_service_owns_are_rejected_on_create(raw_client, path, field, value):
    assert raw_client.post(f"/api/{path}", json={**CREATE_PATHS[path], field: value}).status_code == 422


@pytest.mark.parametrize("path", CREATE_PATHS)
@pytest.mark.parametrize("field, value", [("id", 99), ("user_id", 2), ("recurrence_id", 1),
                                          ("recurrence", {"frequency": "daily"})])
def test_fields_the_service_owns_are_rejected_on_update(raw_client, path, field, value):
    item = raw_client.post(f"/api/{path}", json=CREATE_PATHS[path]).json()
    assert raw_client.patch(f"/api/{path}/{item['id']}", json={field: value}).status_code == 422
    assert raw_client.get(f"/api/{path}/{item['id']}").json() == item


@pytest.mark.parametrize("path", CREATE_PATHS)
def test_responses_never_carry_the_owner(raw_client, path):
    item = raw_client.post(f"/api/{path}", json=CREATE_PATHS[path]).json()
    assert "user_id" not in item


@pytest.mark.parametrize("method", ["put", "post"])
def test_unsupported_methods_on_an_item_are_405(raw_client, method):
    task = raw_client.post("/api/tasks", json={"title": "t"}).json()
    assert getattr(raw_client, method)(f"/api/tasks/{task['id']}", json={"title": "x"}).status_code == 405


# The built frontend.

@pytest.mark.parametrize("path", [
    "/../secret.txt", "/..%2fsecret.txt", "/%2e%2e/secret.txt", "/assets/../../secret.txt",
    "/assets/%2e%2e/%2e%2e/secret.txt", "/..\\secret.txt", "/%252e%252e/secret.txt",
    "/../../../../etc/passwd", "//etc/passwd",
])
def test_paths_cannot_leave_the_frontend_folder(site, path):
    response = site.get(path)
    assert "TOP-SECRET" not in response.text and "root:" not in response.text
    assert response.status_code in (200, 404)


def test_frontend_files_are_served_and_unknown_files_are_404(site):
    assert site.get("/assets/app.js").text == "console.log('app')"
    assert site.get("/assets/missing.js").status_code == 404


def test_api_paths_never_fall_back_to_the_frontend(site):
    for path in ("/api/nope", "/api/tasks/1/extra", "/api"):
        response = site.get(path)
        assert response.status_code in (404, 405) and "<html>" not in response.text


# Errors.

def test_error_bodies_are_json_with_a_text_detail(raw_client):
    for response in (raw_client.get("/api/tasks/999"), raw_client.post("/api/tasks", json={"title": " "})):
        assert isinstance(response.json()["detail"], str)


def test_a_server_error_does_not_leak_a_traceback(raw_client):
    response = raw_client.get("/api/reports/weekly-summary", params={"reference_date": "9999-12-31"})
    assert "Traceback" not in response.text and "File \"" not in response.text


@known_issue("Out-of-range integers crash calls")
@pytest.mark.parametrize("request_args", [
    ("get", "/api/tasks/99999999999999999999", None),
    ("patch", "/api/tasks/99999999999999999999", {"title": "x"}),
    ("delete", "/api/tasks/99999999999999999999", None),
    ("post", "/api/tasks", {"title": "x", "priority": 99999999999999999999}),
])
def test_numbers_too_large_to_store_are_a_client_error(raw_client, request_args):
    method, path, body = request_args
    response = raw_client.request(method, path, json=body)
    assert response.status_code in (404, 422)


@known_issue("Dates near the calendar limits crash calls")
def test_the_weekly_summary_of_the_last_week_is_not_a_server_error(raw_client):
    response = raw_client.get("/api/reports/weekly-summary", params={"reference_date": "9999-12-31"})
    assert response.status_code < 500


@known_issue("Record values outside the stored precision are changed silently")
def test_a_huge_record_value_cannot_break_later_reads(raw_client):
    raw_client.post("/api/records", json={"title": "r", "value": "1e400", "unit": "u", "record_date": "2026-01-01"})
    assert raw_client.get("/api/records", params={"start": "2026-01-01", "end": "2026-01-31"}).status_code == 200
    assert raw_client.get("/api/reports/monthly-overview", params={"year": 2026, "month": 1}).status_code == 200


@known_issue("Deeply nested JSON crashes the request")
def test_deeply_nested_json_is_a_client_error(raw_client):
    body = '{"title": "x", "tags": ' + "[" * 10_000 + "]" * 10_000 + "}"
    response = raw_client.post("/api/tasks", content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 422


@known_issue("No length limits on text fields")
def test_a_huge_title_is_a_client_error(raw_client):
    assert raw_client.post("/api/tasks", json={"title": "x" * 1_000_000}).status_code == 422


@known_issue("Event links accept any URL scheme")
@pytest.mark.parametrize("link", ["javascript:alert(document.cookie)", "data:text/html,<script>alert(1)</script>"])
def test_script_links_are_rejected(raw_client, link):
    assert raw_client.post("/api/events", json={"title": "e", "link": link}).status_code == 422
