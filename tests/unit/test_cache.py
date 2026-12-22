from concurrent.futures import ThreadPoolExecutor

import pytest

from cache_engine.engine import Cache


def test_lru_uses_recent_access():
    cache = Cache(2, "lru")
    cache.set("a", "A")
    cache.set("b", "B")
    assert cache.get("a") == "A"
    cache.set("c", "C")
    assert cache.get("b") is None
    assert cache.stats()["evictions"] == 1


def test_lfu_keeps_frequent_keys_and_breaks_ties_by_recency():
    cache = Cache(3, "lfu")
    for key in ("a", "b", "c"):
        cache.set(key, key)
    for key in ("a", "a", "b", "c"):
        assert cache.get(key) == key
    cache.set("d", "d")
    assert cache.get("b") is None
    assert cache.get("a") == "a"
    assert cache.get("c") == "c"


def test_expiry_frees_capacity_without_eviction():
    now = [0.0]
    cache = Cache(1, clock=lambda: now[0])
    cache.set("a", "A", 5)
    now[0] = 5
    cache.set("b", "B")
    assert cache.get("a") is None
    stats = cache.stats()
    assert stats["expirations"] == 1
    assert stats["evictions"] == 0
    assert stats["size"] == 1


def test_overwrite_and_reinsert_ignore_old_deadlines():
    now = [0.0]
    cache = Cache(2, clock=lambda: now[0])
    assert cache.set("a", "old", 5)
    assert not cache.set("a", "new", 10)
    assert cache.delete("a")
    assert cache.set("a", "final")
    now[0] = 12
    assert cache.get("a") == "final"
    assert cache.stats()["expirations"] == 0


def test_heap_compaction_keeps_current_deadline():
    now = [0.0]
    cache = Cache(1, clock=lambda: now[0])
    for index in range(1000):
        cache.set("key", "value", index + 1)
    assert len(cache._expiry) <= 66
    now[0] = 1000
    assert cache.get("key") is None


@pytest.mark.parametrize("policy", ["lru", "lfu"])
def test_concurrent_requests_keep_bounded_state(policy):
    cache = Cache(16, policy)

    def work(index):
        key = f"key-{index % 29}"
        cache.set(key, key)
        cache.get(key)
        if index % 4 == 0:
            cache.delete(key)

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(work, range(500)))
    stats = cache.stats()
    assert stats["size"] <= 16
    assert stats["hits"] + stats["misses"] == 500
