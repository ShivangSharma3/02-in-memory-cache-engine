import json
import os
from typing import Annotated

from fastapi import FastAPI, HTTPException, Path, Response

from .engine import Cache
from .schemas import CacheWrite

Key = Annotated[str, Path(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$")]
MAX_VALUE_BYTES = 64 * 1024


def create_app(cache: Cache | None = None) -> FastAPI:
    if cache is None:
        cache = Cache(
            capacity=int(os.getenv("CACHE_CAPACITY", "1000")),
            policy=os.getenv("CACHE_POLICY", "lru").lower(),
        )
    app = FastAPI(title="In-Memory Cache Engine")

    @app.get("/")
    def home():
        return {"message": "In-memory cache engine is running"}

    @app.get("/health")
    def health():
        return {"status": "healthy", "service": "cache-engine"}

    @app.put("/cache/{key}", status_code=201, responses={200: {"description": "Key updated"}})
    def write(key: Key, payload: CacheWrite, response: Response):
        try:
            stored = json.dumps(payload.value, separators=(",", ":"), allow_nan=False)
        except (ValueError, RecursionError) as exc:
            raise HTTPException(422, "Value must be serializable as JSON") from exc
        if len(stored) > MAX_VALUE_BYTES:
            raise HTTPException(413, "Serialized value exceeds 64 KiB")
        created = cache.set(key, stored, ttl_seconds=payload.ttl_seconds)
        response.status_code = 201 if created else 200
        return {"key": key, "value": payload.value, "ttl_seconds": payload.ttl_seconds}

    @app.get("/cache/{key}", responses={404: {"description": "Key missing or expired"}})
    def read(key: Key, response: Response):
        stored = cache.get(key)
        if stored is None:
            raise HTTPException(404, "Key missing or expired", {"Cache-Control": "no-store"})
        response.headers["Cache-Control"] = "no-store"
        return {"key": key, "value": json.loads(stored)}

    @app.delete("/cache/{key}", status_code=204, responses={404: {"description": "Key missing or expired"}})
    def remove(key: Key):
        if not cache.delete(key):
            raise HTTPException(404, "Key missing or expired")
        return Response(status_code=204)

    @app.get("/stats")
    def stats():
        return cache.stats()

    return app
