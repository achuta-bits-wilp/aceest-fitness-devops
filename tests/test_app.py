import pytest

from app import create_app

@pytest.fixture
def client(tmp_path):
    app = create_app({
        "TESTING": True,
        "DATABASE": tmp_path / "test.db",
        "RELEASE": "1.1.0",
        "REVISION": "test-revision",
    })
    with app.test_client() as client:
        yield client

def test_home_endpoint(client):
    res = client.get("/")
    assert res.status_code == 200
    assert res.get_json()["system"] == "ACEest Functional Fitness API"

def test_get_programs(client):
    res = client.get("/programs")
    assert res.status_code == 200
    data = res.get_json()
    assert "Fat Loss (FL)" in data
    assert data["Fat Loss (FL)"] == 22

def test_add_client_success(client):
    payload = {
        "name": "Jane Doe",
        "age": 28,
        "weight": 60.0,
        "program": "Fat Loss (FL)"
    }
    res = client.post("/clients", json=payload)
    assert res.status_code == 201
    assert res.get_json()["calories"] == int(60.0 * 22)

def test_get_client_not_found(client):
    res = client.get("/clients/UnknownUser")
    assert res.status_code == 404


def test_health_readiness_and_release(client):
    assert client.get("/healthz").status_code == 200
    assert client.get("/readyz").status_code == 200
    res = client.get("/version")
    assert res.get_json() == {"version": "1.1.0", "revision": "test-revision"}
    assert res.headers["Cache-Control"] == "no-store"
    assert client.get("/programs").headers["X-ACEest-Release"] == "1.1.0"


def test_readiness_fails_when_database_is_missing(client, tmp_path):
    client.application.config["DATABASE"] = tmp_path / "missing.db"
    assert client.get("/healthz").status_code == 200
    assert client.get("/readyz").status_code == 503


def test_shadow_request_creates_trace_record(client, caplog):
    demo_id = "a" * 32
    response = client.get("/shadow/version", query_string={"demo_id": demo_id})
    assert response.get_json()["version"] == "1.1.0"
    assert f"demo_id={demo_id} release=1.1.0" in caplog.text


@pytest.mark.parametrize("weight", ["60", -2, True, None])
def test_invalid_weights_are_rejected(client, weight):
    res = client.post("/clients", json={"name": "Demo", "program": "Beginner (BG)", "weight": weight})
    assert res.status_code == 400


def test_valid_client_can_be_read_back(client):
    payload = {"name": "Demo", "program": "Beginner (BG)", "weight": 52, "age": 24}
    assert client.post("/clients", json=payload).status_code == 201
    result = client.get("/clients/Demo")
    assert result.status_code == 200
    assert result.get_json() == {**payload, "calories": 1352}
