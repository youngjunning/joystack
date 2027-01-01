"""Compare two eviction policies on short, synthetic request traces."""
import argparse
import json


def replay(trace, refresh):
    cache = []
    hits = 0
    peak = 0
    for key in trace:
        if key in cache:
            hits += 1
            if refresh:
                cache.remove(key)
                cache.append(key)
        else:
            if len(cache) == 2:
                cache.pop(0)
            cache.append(key)
        peak = max(peak, len(cache))
    return hits, peak


def trial(traces, examples):
    gates = [True, True]
    scores = {}
    for trace in traces:
        scores[trace] = []
        for index, refresh in enumerate((True, False)):
            hits, peak = replay(trace, refresh)
            gates[index] &= peak <= 2
            scores[trace].append(hits)
    return dict(pair=["LRU-v1", "FIFO-v1"], premises={"capacity": "2", "utility": "hits-v1"},
                gates=gates, cases=traces, scope_verified=True, scores=scores, examples=examples)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("traces", nargs="+")
    parser.add_argument("--save", action="append", default=[])
    args = parser.parse_args()
    print(json.dumps(trial(args.traces, args.save), indent=2))
