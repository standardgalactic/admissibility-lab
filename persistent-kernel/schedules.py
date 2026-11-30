"""How often should the library be rebuilt from its history?

"python3 schedules.py develop" runs development streams; "python3 schedules.py
test" runs new ones, judged as described in PROTOCOL5.md.
"""

import json
import random
import statistics
import sys
from multiprocessing import Pool

import acceptance as a
import learning as l
import prototype as p

# name: (rebuild every this many batches, learn between rebuilds)
SCHEDULES = {
    "never": (None, True),
    "hybrid-8": (8, True),
    "hybrid-4": (4, True),
    "hybrid-2": (2, True),
    "every": (1, True),
    "wait-2": (2, False),
    "wait-4": (4, False),
    "wait-8": (8, False),
}
DEV_SEEDS, TEST_SEEDS = range(401, 404), range(421, 431)


def rebuild(words):
    fresh = l.Library()
    for w, ok in words:
        fresh.observe(w, ok, sorted(ok)[0])
    fresh.induce(l.CHOSEN)
    return fresh


def follow(stream, reserved, every, between):
    """One schedule over one stream; all schedules see the same words."""
    library = l.Library()
    spent = 0  # constructions in libraries that have since been replaced
    errors, accuracy = [], []
    for number in range(1, l.STREAM // l.BATCH + 1):
        start = (number - 1) * l.BATCH
        batch = stream[start:start + l.BATCH]
        errors.append(sum(p.construct(w, library.rules)[0] not in ok
                          for w, ok in batch))
        if every and number % every == 0:
            spent += library.built
            library = rebuild(stream[:start + l.BATCH])
        elif between:
            for w, ok in batch:
                library.observe(w, ok, sorted(ok)[0])
            library.induce(l.CHOSEN)
        accuracy.append(len(l.accuracy(library.rules, reserved)) / l.RESERVED)
    return {"built": spent + library.built, "errors": sum(errors),
            "final": accuracy[-1], "mean": statistics.mean(accuracy),
            "by_batch": accuracy}


def run_stream(seed):
    rng = random.Random(seed)
    drawn = rng.sample(a.WORDS, l.STREAM + l.RESERVED)
    stream, reserved = drawn[:l.STREAM], drawn[l.STREAM:]
    return {"seed": seed, "schedules": {
        name: follow(stream, reserved, *plan)
        for name, plan in SCHEDULES.items()}}


def averages(results):
    return {name: {k: statistics.mean(r["schedules"][name][k] for r in results)
                   for k in ("built", "errors", "final", "mean")}
            for name in SCHEDULES}


def envelope(table):
    """Cheapest schedule for each price of an error, in constructions."""
    def cheapest(price):
        return min(table, key=lambda n: table[n]["built"] +
                   price * table[n]["errors"])

    crossings = sorted({
        (table[x]["built"] - table[y]["built"]) /
        (table[y]["errors"] - table[x]["errors"])
        for x in table for y in table
        if table[x]["errors"] != table[y]["errors"]})
    edges = [0.0] + [c for c in crossings if c > 0]
    ranges = []
    for low, high in zip(edges, edges[1:] + [None]):
        price = (low + high) / 2 if high else low * 2 + 1
        name = cheapest(price)
        if ranges and ranges[-1][0] == name:
            ranges[-1][2] = high
        else:
            ranges.append([name, low, high])
    return ranges


def show(results):
    table = averages(results)
    print("%-9s %13s %8s %7s %7s" % (
        "schedule", "constructions", "errors", "final", "mean"))
    for name, row in table.items():
        print("%-9s %13.0f %8.1f %6.2f%% %6.2f%%" % (
            name, row["built"], row["errors"], 100 * row["final"],
            100 * row["mean"]))
    print("cheapest schedule by price of one error, in constructions:")
    for name, low, high in envelope(table):
        print("  %-9s from %8.1f to %s" % (
            name, low, "%.1f" % high if high else "any larger price"))


def run(seeds, path):
    with Pool() as pool:
        results = pool.map(run_stream, seeds, chunksize=1)
    with open(path, "w") as f:
        json.dump(results, f)
    show(results)
    return results


if __name__ == "__main__":
    if sys.argv[1] == "develop":
        run(DEV_SEEDS, "schedules_develop_results.json")
    else:
        results = run(TEST_SEEDS, "schedules_results.json")
        import judge_schedules
        judge_schedules.judge(results)
