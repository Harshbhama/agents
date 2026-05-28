from fastapi.testclient import TestClient
from src.main import app

client = TestClient(app)

def test_create_document():
    response = client.post("/api/v1/documents/", json={"title": "Test Document", "content": "This is a test."})
    assert response.status_code == 201
    assert response.json()["title"] == "Test Document"

def test_get_document():
    response = client.get("/api/v1/documents/1")
    assert response.status_code == 200
    assert "title" in response.json()

def test_update_document():
    response = client.put("/api/v1/documents/1", json={"title": "Updated Document"})
    assert response.status_code == 200
    assert response.json()["title"] == "Updated Document"

def test_delete_document():
    response = client.delete("/api/v1/documents/1")
    assert response.status_code == 204

def test_get_nonexistent_document():
    response = client.get("/api/v1/documents/999")
    assert response.status_code == 404