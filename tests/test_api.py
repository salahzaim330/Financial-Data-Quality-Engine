from fastapi.testclient import TestClient
from app.main import app
client = TestClient(app)
def test_health_endpoint():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}
def test_empty_batch():
    r = client.post("/analyze", json={"invoices": []})
    assert r.status_code == 200
    assert r.json() == {"analyzed_count": 0, "findings": []}
