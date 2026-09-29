import os
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import pytest
from app import app

@pytest.fixture
def client():
    app.config["TESTING"] = True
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