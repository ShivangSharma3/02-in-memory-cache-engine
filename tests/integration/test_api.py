from fastapi.testclient import TestClient

from cache_engine.engine import Cache
from cache_engine.api import create_app


def test_json_round_trip_update_delete_and_stats():
    with TestClient(create_app(Cache(2))) as client:
        assert client.put("/cache/item", json={"value": {"tags": [1, True]}}).status_code == 201
        assert client.get("/cache/item").json()["value"] == {"tags": [1, True]}
        assert client.put("/cache/item", json={"value": None}).status_code == 200
        assert client.get("/cache/item").json()["value"] is None
        assert client.delete("/cache/item").status_code == 204
        assert client.get("/cache/item").status_code == 404
        assert client.delete("/cache/item").status_code == 404
        stats = client.get("/stats").json()
        assert (stats["hits"], stats["misses"], stats["size"]) == (2, 1, 0)


def test_invalid_keys_ttl_and_size():
    with TestClient(create_app(Cache())) as client:
        assert client.get("/health").status_code == 200
        assert client.put("/cache/bad%20key", json={"value": "ok"}).status_code == 422
        assert client.put("/cache/key", json={"value": "ok", "ttl_seconds": 0}).status_code == 422
        assert client.put("/cache/key", json={"value": "x" * 65536}).status_code == 413
        assert client.get("/stats").json()["size"] == 0
