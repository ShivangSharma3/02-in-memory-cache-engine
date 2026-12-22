"""Compare eviction policies on identical, reproducible request sequences."""

import argparse
from collections import Counter
import json
import random
from time import perf_counter

from cache_engine.engine import Cache


def run(policy, capacity, trace):
    cache = Cache(capacity, policy)
    start = perf_counter()
    for key in trace:
        if cache.get(key) is None:
            cache.set(key, key)
    elapsed = perf_counter() - start
    return {**cache.stats(), "lookups_per_second": round(len(trace) / elapsed)}


def build_traces(requests):
    rng = random.Random(42)
    uniform = [f"key-{rng.randrange(400)}" for _ in range(requests)]
    hot = [f"key-{rng.randrange(40 if rng.random() < 0.85 else 400)}" for _ in range(requests)]
    shifting = [
        f"key-{(index // max(1, requests // 4)) * 100 + rng.randrange(60)}"
        for index in range(requests)
    ]
    return {"uniform": uniform, "hot_keys": hot, "shifting_hot_keys": shifting}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--requests", type=int, default=20000)
    parser.add_argument("--capacity", type=int, default=50)
    args = parser.parse_args()
    if args.requests < 1 or args.capacity < 1:
        parser.error("requests and capacity must be positive")

    results = {}
    for name, trace in build_traces(args.requests).items():
        results[name] = {
            "distinct_keys": len(Counter(trace)),
            **{policy: run(policy, args.capacity, trace) for policy in ("lru", "lfu")},
        }
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
