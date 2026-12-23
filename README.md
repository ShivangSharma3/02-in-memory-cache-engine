# In-Memory Cache Engine

Open the [browser interface](http://127.0.0.1:8001/ui/) after starting the server. HTML, CSS and JavaScript live in `frontend/`. Use the editor to store JSON and inspect live cache statistics.

A thread-safe Python cache with a FastAPI interface. It stores JSON values, expires keys using a time to live (TTL), and compares least recently used (LRU) and least frequently used (LFU) eviction under different workloads.

## Run locally

Requires Python 3.11 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn core.main:app --port 8001
```

Open [Swagger UI](http://127.0.0.1:8001/docs). Port 8001 leaves port 8000 available for the URL shortener project.

| Setting | Default | Meaning |
| --- | --- | --- |
| `CACHE_CAPACITY` | `1000` | Maximum number of live entries |
| `CACHE_POLICY` | `lru` | Eviction policy, either `lru` or `lfu` |

To try LFU with a smaller cache, run `CACHE_POLICY=lfu CACHE_CAPACITY=3 python -m uvicorn core.main:app --port 8001`. To run the containerized version, use `docker compose up --build`.

## Try the API

In Swagger UI, expand **PUT /cache/{key}**, select **Try it out**, enter `demo` in **key**, then paste `{"value":{"message":"hello"},"ttl_seconds":60}` into **Request body** and click **Execute**. Then expand **GET /cache/{key}** and enter the same key before the TTL expires.

```bash
curl -i -X PUT http://127.0.0.1:8001/cache/demo \
  -H 'Content-Type: application/json' \
  -d '{"value":{"message":"hello"},"ttl_seconds":60}'
curl -i http://127.0.0.1:8001/cache/demo
curl -sS http://127.0.0.1:8001/stats
curl -i -X DELETE http://127.0.0.1:8001/cache/demo
```

| Endpoint | Behavior |
| --- | --- |
| `PUT /cache/{key}` | Stores a JSON value. Returns 201 for a new key or 200 for a replacement. |
| `GET /cache/{key}` | Returns the stored JSON value or 404 if missing or expired. |
| `DELETE /cache/{key}` | Returns 204 on deletion or 404 if missing or expired. |
| `GET /stats` | Reports size, capacity, policy, hits, misses, hit ratio, evictions, and expirations. |
| `GET /health` | Reports application liveness. |

A TTL can be any positive number up to 86,400 seconds. Omitting it leaves the entry without a deadline, including on replacement. Reads keep the existing deadline. Serialized values are limited to 64 KiB using ASCII-escaped JSON. Capacity counts keys. Actual process memory also includes cache metadata and Python overhead.

## Project structure

| Path | Responsibility |
| --- | --- |
| `core/main.py` | Uvicorn entry point |
| `cache_engine/api.py` | Application factory, configuration and HTTP routes |
| `cache_engine/schemas.py` | Request validation |
| `cache_engine/engine.py` | Storage, expiration, locking, eviction and metrics |
| `tests/unit/` | Cache behavior and concurrency tests |
| `tests/integration/` | HTTP request and response tests |
| `benchmarks/policies.py` | Reproducible LRU and LFU comparison |

## Architecture

```mermaid
flowchart LR
    Client --> API[FastAPI]
    API --> Cache[Cache engine]
    Cache --> Entries[Key dictionary]
    Cache --> Expiry[Expiry heap]
    Cache --> Eviction[Ordered eviction buckets]
```

The engine coordinates these data structures with one lock. LRU evicts the key with the oldest successful read or write. LFU evicts the lowest-frequency key and uses recency to break ties. Expired keys are removed on the next cache operation. The cache lives in one process and clears on restart. Run one worker for consistent results.

## Tests and policy benchmark

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m benchmarks.policies --requests 20000 --capacity 50
```

The benchmark replays identical traces under both policies. Each miss inserts the requested key. These hit ratios came from 20,000 lookups per trace with capacity 50 and random seed 42.

| Workload | LRU | LFU |
| --- | ---: | ---: |
| Uniform keys | 12.80% | 12.52% |
| Stable hot keys | 78.59% | 86.87% |
| Shifting hot keys | 82.68% | 21.75% |

LFU retained popular keys in the stable workload. In the shifting workload, old frequency counts kept formerly popular keys in the cache. The script measures the Python engine directly. Its throughput excludes HTTP and JSON processing.
