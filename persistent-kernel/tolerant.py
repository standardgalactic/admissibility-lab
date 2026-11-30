"""A diagnosis rule that may leave an observed failure unexplained.

"python3 tolerant.py develop" chooses the minimum gain on the samples of the
first acceptance run. "python3 tolerant.py test" applies the frozen settings
to new samples, as described in PROTOCOL2.md.
"""

import json
import random
import statistics
import sys
from multiprocessing import Pool

import acceptance as a
import experiment as e

GAINS = (2, 3, 4, 5)
# Chosen by "develop"; see PROTOCOL2.md.
CHOSEN = {"traces": 5, "spelling": 5, "spelling-lex": 5}
DEV_SEEDS, TEST_SEEDS = range(101, 121), range(201, 221)


def chosen_features(feats, observed, tested, reported, min_gain):
    """Add features greedily by (failures explained - passes contradicted)."""
    items = set(tested) | {reported}
    failing = {i for i in items if i in observed or i == reported}
    passing = items - failing
    chosen, first = set(), True
    while failing:
        fails, passes = {}, {}
        for table, group in ((fails, failing), (passes, passing)):
            for i in group:
                for k in feats[i]:
                    table[k] = table.get(k, 0) + 1
        keys = feats[reported] if first else fails

        def score(k):
            f, p = fails.get(k, 0), passes.get(k, 0)
            return f - p, f / (f + p)

        scores = {k: score(k) for k in keys}
        best = max(scores.values())
        # The reported failure is trusted; any later cause must earn its place.
        if not first and best[0] < min_gain:
            break
        top = {k for k, v in scores.items() if v == best}
        chosen |= top
        failing = {i for i in failing if not feats[i] & top}
        passing = {i for i in passing if not feats[i] & top}
        first = False
    return chosen


def diagnose(feats, observed, tested, reported, min_gain):
    chosen = chosen_features(feats, observed, tested, reported, min_gain)
    return {i for i, f in enumerate(feats) if i != reported and f & chosen}


def run_sample(job):
    name, seed, noise, gains = job
    rng = random.Random(seed)
    sample = rng.sample(a.WORDS, a.SIZE)
    rows = []
    for _ in range(a.TRIALS):
        _, built, defects, reported = a.draw(sample, a.CONDITIONS[name], rng)
        s = rng.randrange(10 ** 9)
        others = defects - {reported}
        flip_rng = random.Random(s + 1)
        flips = {i for i in range(a.SIZE) if flip_rng.random() < noise}
        observed = defects ^ (flips - {reported})
        row = {}
        for method in a.METHODS:
            feats = a.features(method, sample, built)
            order = e.adaptive_order(feats, observed, reported,
                                     random.Random(s), a.BUDGET)
            found = {"old": a.diagnose(feats, observed, order, reported)}
            for g in gains[method]:
                found[str(g)] = diagnose(feats, observed, order, reported, g)
            row[method] = {
                label: (len(suspects) / len(others),
                        len(others - suspects) / len(others))
                for label, suspects in found.items()}
            row[method]["recall"] = len(set(order) & others) / len(others)
        rows.append(row)
    return name, noise, seed, rows


def run(seeds, noises, gains, path):
    jobs = [(n, s, z, gains) for z in noises for n in a.CONDITIONS
            for s in seeds]
    with Pool() as pool:
        results = pool.map(run_sample, jobs, chunksize=1)
    with open(path, "w") as f:
        json.dump(results, f)
    return results


def summary(rows, method, label):
    mean = statistics.mean
    return (mean(r[method][label][0] <= 1.5 for r in rows),
            mean(r[method][label][1] for r in rows),
            mean(r[method][label][0] for r in rows))


def develop():
    noises = (0.0, 0.1)
    results = run(DEV_SEEDS, noises, {m: GAINS for m in a.METHODS},
                  "develop_results.json")
    for method in a.METHODS:
        best = None
        for label in ["old"] + [str(g) for g in GAINS]:
            met, excess = 0, []
            print("%s, %s" % (method, label))
            for noise in noises:
                for name in a.CONDITIONS:
                    rows = [r for n, z, _, rs in results
                            if n == name and z == noise for r in rs]
                    share, miss, mean_excess = summary(rows, method, label)
                    met += (share >= .9) + (
                        miss <= (.15 if name == "combined" else .05))
                    excess.append(mean_excess)
                    print("  noise %.1f %-12s share %5.1f%% miss %5.1f%% "
                          "excess %5.2f" % (noise, name, 100 * share,
                                            100 * miss, mean_excess))
            key = (met, -statistics.mean(excess))
            print("  bounds met %d of 16, mean excess %.2f" % (met, -key[1]))
            if label != "old" and (best is None or key > best[0]):
                best = key, label
        print("CHOSEN %s: %s" % (method, best[1]))


def test():
    gains = {m: (g,) for m, g in CHOSEN.items()}
    noises = (0.0, 0.1, 0.2)
    results = run(TEST_SEEDS, noises, gains, "tolerant_results.json")
    for noise in noises:
        print("\n=== verdict noise %.1f%s" % (
            noise, "" if noise < .2 else " (reported, not judged)"))
        for name in a.CONDITIONS:
            groups = [rs for n, z, _, rs in results
                      if n == name and z == noise]
            rows = [r for g in groups for r in g]
            print("%s (%d trials)" % (name, len(rows)))
            for method in a.METHODS:
                for label in ("old", str(CHOSEN[method])):
                    share, miss, excess = summary(rows, method, label)
                    print("  %-13s %-4s share %5.1f%% miss %5.1f%% excess "
                          "%6.2f" % (method, label, 100 * share, 100 * miss,
                                     excess))
                print("  %-13s recall %5.1f%%" % (method, 100 * statistics.mean(
                    r[method]["recall"] for r in rows)))
            if noise >= .2:
                continue
            g = str(CHOSEN["traces"])
            share = lambda rs: statistics.mean(
                r["traces"][g][0] <= 1.5 for r in rs)
            miss = lambda rs: statistics.mean(r["traces"][g][1] for r in rs)
            bound = .15 if name == "combined" else .05
            low, high = a.interval(groups, share)
            print("  C1 %.3f [%.3f, %.3f] need 0.90: %s" % (
                share(rows), low, high,
                a.verdict(low >= .9, share(rows) >= .9)))
            low, high = a.interval(groups, miss)
            print("  C2 %.4f [%.4f, %.4f] bound %.2f: %s" % (
                miss(rows), low, high, bound,
                a.verdict(high <= bound, miss(rows) <= bound)))


if __name__ == "__main__":
    {"develop": develop, "test": test}[sys.argv[1]]()
