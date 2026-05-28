import pytest
from fastapi.testclient import TestClient
from src.main import app

client = TestClient(app)

def test_workflow_creation():
    response = client.post("/api/v1/workflows/", json={"name": "Test Workflow", "steps": []})
    assert response.status_code == 201
    assert response.json()["name"] == "Test Workflow"

def test_workflow_retrieval():
    response = client.get("/api/v1/workflows/1")
    assert response.status_code == 200
    assert "name" in response.json()

def test_workflow_update():
    response = client.put("/api/v1/workflows/1", json={"name": "Updated Workflow"})
    assert response.status_code == 200
    assert response.json()["name"] == "Updated Workflow"

def test_workflow_deletion():
    response = client.delete("/api/v1/workflows/1")
    assert response.status_code == 204

def test_workflow_list():
    response = client.get("/api/v1/workflows/")
    assert response.status_code == 200
    assert isinstance(response.json(), list)