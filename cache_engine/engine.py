"""Thread-safe, bounded, in-process cache for serialized values."""

from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
import heapq
from itertools import count
import math
from threading import Lock
from time import monotonic
from typing import Literal

Policy = Literal["lru", "lfu"]


@dataclass
class Entry:
    value: str
    expires_at: float | None
    generation: int
    frequency: int = 1


class Cache:
    def __init__(
        self, capacity: int = 1000, policy: Policy = "lru",
        clock: Callable[[], float] = monotonic,
    ):
        if capacity < 1:
            raise ValueError("capacity must be positive")
        if policy not in ("lru", "lfu"):
            raise ValueError("policy must be lru or lfu")
        self.capacity = capacity
        self.policy = policy
        self._clock = clock
        self._lock = Lock()
        self._entries: dict[str, Entry] = {}
        self._buckets: dict[int, OrderedDict[str, None]] = {}
        self._expiry: list[tuple[float, int, str]] = []
        self._generations = count()
        self._hits = self._misses = self._evictions = self._expirations = 0

    def _bucket(self, frequency: int) -> int:
        return frequency if self.policy == "lfu" else 1

    def _unlink(self, key: str, frequency: int) -> None:
        index = self._bucket(frequency)
        del self._buckets[index][key]
        if not self._buckets[index]:
            del self._buckets[index]

    def _touch(self, key: str, entry: Entry) -> None:
        self._unlink(key, entry.frequency)
        if self.policy == "lfu":
            entry.frequency += 1
        self._buckets.setdefault(self._bucket(entry.frequency), OrderedDict())[key] = None

    def _remove(self, key: str) -> None:
        entry = self._entries.pop(key)
        self._unlink(key, entry.frequency)

    def _purge_expired(self, now: float) -> None:
        while self._expiry and self._expiry[0][0] <= now:
            _, generation, key = heapq.heappop(self._expiry)
            entry = self._entries.get(key)
            if entry is not None and entry.generation == generation:
                self._remove(key)
                self._expirations += 1

    def _compact_expiry(self) -> None:
        # Overwrites and deletes can leave obsolete entries in the heap.
        if len(self._expiry) > 2 * len(self._entries) + 64:
            self._expiry = [
                (entry.expires_at, entry.generation, key)
                for key, entry in self._entries.items()
                if entry.expires_at is not None
            ]
            heapq.heapify(self._expiry)

    def set(self, key: str, value: str, ttl_seconds: float | None = None) -> bool:
        """Store a value and return whether the key was newly created."""
        if ttl_seconds is not None and (not math.isfinite(ttl_seconds) or ttl_seconds <= 0):
            raise ValueError("TTL must be finite and positive")
        with self._lock:
            now = self._clock()
            self._purge_expired(now)
            entry = self._entries.get(key)
            generation = next(self._generations)
            expires_at = None if ttl_seconds is None else now + ttl_seconds
            if entry is None:
                if len(self._entries) == self.capacity:
                    oldest_bucket = self._buckets[min(self._buckets)]
                    self._remove(next(iter(oldest_bucket)))
                    self._evictions += 1
                entry = Entry(value, expires_at, generation)
                self._entries[key] = entry
                self._buckets.setdefault(1, OrderedDict())[key] = None
                created = True
            else:
                entry.value = value
                entry.expires_at = expires_at
                entry.generation = generation
                self._touch(key, entry)
                created = False
            if expires_at is not None:
                heapq.heappush(self._expiry, (expires_at, generation, key))
            self._compact_expiry()
            return created

    def get(self, key: str) -> str | None:
        with self._lock:
            self._purge_expired(self._clock())
            self._compact_expiry()
            entry = self._entries.get(key)
            if entry is None:
                self._misses += 1
                return None
            self._touch(key, entry)
            self._hits += 1
            return entry.value

    def delete(self, key: str) -> bool:
        with self._lock:
            self._purge_expired(self._clock())
            found = key in self._entries
            if found:
                self._remove(key)
            self._compact_expiry()
            return found

    def stats(self) -> dict:
        with self._lock:
            self._purge_expired(self._clock())
            self._compact_expiry()
            lookups = self._hits + self._misses
            return {
                "policy": self.policy,
                "capacity": self.capacity,
                "size": len(self._entries),
                "hits": self._hits,
                "misses": self._misses,
                "hit_ratio": self._hits / lookups if lookups else 0.0,
                "evictions": self._evictions,
                "expirations": self._expirations,
            }
