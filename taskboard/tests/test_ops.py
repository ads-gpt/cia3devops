"""Probes, version endpoint, UI and Prometheus metrics."""


def test_health(client):
    assert client.get("/health").get_json() == {"status": "UP"}


def test_ready_when_db_up(client):
    res = client.get("/ready")
    assert res.status_code == 200
    assert res.get_json()["database"] == "UP"


def test_ready_when_db_down(app, client, monkeypatch):
    monkeypatch.setattr("app.routes.db_ok", lambda _app: False)
    res = client.get("/ready")
    assert res.status_code == 503
    assert res.get_json()["database"] == "DOWN"


def test_version(client):
    body = client.get("/api/version").get_json()
    assert body["version"] == "test"
    assert body["commit"] == "abc1234"


def test_index_page(client):
    res = client.get("/")
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert "TaskBoard" in html
    assert "vtest" in html
    assert "abc1234" in html


def test_metrics_exposed(client):
    client.post("/api/tasks", json={"title": "metric me", "priority": "low"})
    client.get("/api/tasks")
    text = client.get("/metrics").get_data(as_text=True)
    assert 'taskboard_build_info{commit="abc1234",version="test"} 1.0' in text
    assert 'taskboard_http_requests_total{method="POST",route="/api/tasks",status="201"}' in text
    assert "taskboard_http_request_duration_seconds_bucket" in text
    assert 'taskboard_tasks{status="todo"} 1.0' in text
    assert "taskboard_db_up 1.0" in text


def test_unknown_route_returns_json_404(client):
    res = client.get("/nope")
    assert res.status_code == 404
    assert "error" in res.get_json()
