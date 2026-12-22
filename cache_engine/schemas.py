from pydantic import BaseModel, Field, JsonValue


class CacheWrite(BaseModel):
    value: JsonValue
    ttl_seconds: float | None = Field(default=None, gt=0, le=86400)
