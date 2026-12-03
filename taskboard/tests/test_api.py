def create(client, title="Write tests", priority="medium"):
    return client.post("/api/tasks", json={"title": title, "priority": priority})


def test_empty_board(client):
    res = client.get("/api/tasks")
    assert res.status_code == 200
    assert res.get_json() == []


def test_create_task(client):
    res = create(client, "Set up CI", "high")
    assert res.status_code == 201
    body = res.get_json()
    assert body["title"] == "Set up CI"
    assert body["priority"] == "high"
    assert body["status"] == "todo"
    assert client.get("/api/tasks").get_json()[0]["id"] == body["id"]


def test_create_task_trims_title(client):
    assert create(client, "   Deploy   ").get_json()["title"] == "Deploy"


def test_create_task_validation(client):
    assert create(client, "").status_code == 400
    assert create(client, "x" * 201).status_code == 400
    assert create(client, "ok", "urgent").status_code == 400
    assert client.post("/api/tasks", data="not json").status_code == 400


def test_move_task_through_board(client):
    task_id = create(client).get_json()["id"]
    for status in ("doing", "done"):
        res = client.patch(f"/api/tasks/{task_id}", json={"status": status})
        assert res.status_code == 200
        assert res.get_json()["status"] == status
    assert [t["id"] for t in client.get("/api/tasks?status=done").get_json()] == [task_id]


def test_update_validation(client):
    task_id = create(client).get_json()["id"]
    assert client.patch(f"/api/tasks/{task_id}", json={"status": "archived"}).status_code == 400
    assert client.patch(f"/api/tasks/{task_id}", json={"priority": "urgent"}).status_code == 400
    assert client.patch(f"/api/tasks/{task_id}", json={"title": " "}).status_code == 400
    assert client.patch("/api/tasks/999", json={"status": "done"}).status_code == 404


def test_filter_validation(client):
    assert client.get("/api/tasks?status=archived").status_code == 400


def test_delete_task(client):
    task_id = create(client).get_json()["id"]
    assert client.delete(f"/api/tasks/{task_id}").status_code == 204
    assert client.delete(f"/api/tasks/{task_id}").status_code == 404
    assert client.get("/api/tasks").get_json() == []


def test_stats(client):
    ids = [create(client, f"task {i}").get_json()["id"] for i in range(4)]
    client.patch(f"/api/tasks/{ids[0]}", json={"status": "done"})
    client.patch(f"/api/tasks/{ids[1]}", json={"status": "doing"})
    body = client.get("/api/stats").get_json()
    assert body["total"] == 4
    assert body["by_status"] == {"todo": 2, "doing": 1, "done": 1}
    assert body["done_percent"] == 25


def test_stats_empty_board(client):
    assert client.get("/api/stats").get_json()["done_percent"] == 0
