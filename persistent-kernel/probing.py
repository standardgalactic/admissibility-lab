"""Spend extra retests on failures that the diagnosis leaves unexplained.

"python3 probing.py develop" chooses the number of probes per candidate on old
samples. "python3 probing.py test" applies the frozen choice to new samples, as
described in PROTOCOL3.md. All rules use the same total number of retests.
"""

import json
import random
import statistics
import sys
from multiprocessing import Pool

import acceptance as a
import experiment as e
import tolerant as t

BASE, EXTRA, GAIN = 40, 15, 5
METHODS = ("traces", "spelling-lex")
SIZES = (3, 5)
CHOSEN = {"traces": 5, "spelling-lex": 5}
DEV_SEEDS, TEST_SEEDS = range(101, 121), range(301, 321)


def probe(feats, observed, tested, reported, size, rng):
    """Diagnose, then test fresh words to confirm or reject further causes.

    Returns the suspects and the list of probed items.
    """
    chosen = t.chosen_features(feats, observed, tested, reported, GAIN)
    seen = set(tested) | {reported}
    rejected, probes = set(), []
    while EXTRA - len(probes) >= size:
        open_items = [i for i in seen if not feats[i] & chosen]
        failing = [i for i in open_items if i in observed]
        passing = [i for i in open_items if i not in observed]
        fails, passes = {}, {}
        for table, group in ((fails, failing), (passes, passing)):
            for i in group:
                for k in feats[i]:
                    table[k] = table.get(k, 0) + 1
        fresh = [i for i in range(len(feats))
                 if i not in seen and not feats[i] & chosen]
        carriers = {k: [] for k in fails if k not in rejected}
        for i in fresh:
            for k in feats[i]:
                if k in carriers:
                    carriers[k].append(i)
        usable = sorted((k for k in carriers if len(carriers[k]) >= size),
                        key=repr)
        if not usable:
            break

        def rank(k):
            f, p = fails[k], passes.get(k, 0)
            return f - p, f / (f + p), -len(carriers[k])

        rng.shuffle(usable)
        key = max(usable, key=rank)
        picked = rng.sample(carriers[key], size)
        probes += picked
        seen |= set(picked)
        if 2 * sum(i in observed for i in picked) > size:
            chosen.add(key)
        else:
            rejected.add(key)
    suspects = {i for i, f in enumerate(feats)
                if i != reported and f & chosen}
    return suspects, probes


def run_sample(job):
    name, seed, noise, sizes = job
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
        for method in METHODS:
            feats = a.features(method, sample, built)
            order = e.adaptive_order(feats, observed, reported,
                                     random.Random(s), BASE + EXTRA)

            def measure(suspects, tested):
                return (len(suspects) / len(others),
                        len(others - suspects) / len(others),
                        len(set(tested) & others) / len(others))

            row[method] = {
                "old": measure(a.diagnose(feats, observed, order, reported),
                               order),
                "gain": measure(
                    t.diagnose(feats, observed, order, reported, GAIN), order)}
            for size in sizes[method]:
                suspects, probes = probe(
                    feats, observed, order[:BASE], reported, size,
                    random.Random(s + 2))
                row[method][str(size)] = measure(
                    suspects, order[:BASE] + probes)
                row[method]["used" + str(size)] = len(probes)
        rows.append(row)
    return name, noise, seed, rows


def run(seeds, noises, sizes, path):
    jobs = [(n, s, z, sizes) for z in noises for n in a.CONDITIONS
            for s in seeds]
    with Pool() as pool:
        results = pool.map(run_sample, jobs, chunksize=1)
    with open(path, "w") as f:
        json.dump(results, f)
    return results


def values(rows, method, label):
    mean = statistics.mean
    cells = [r[method][label] for r in rows]
    return (mean(c[0] <= 1.5 for c in cells), mean(c[1] for c in cells),
            mean(c[0] for c in cells), mean(c[2] for c in cells))


def line(rows, method, label):
    share, miss, excess, recall = values(rows, method, label)
    used = ""
    if label.isdigit():
        used = " probes %4.1f" % statistics.mean(
            r[method]["used" + label] for r in rows)
    return ("  %-13s %-5s share %5.1f%% miss %5.1f%% excess %5.2f "
            "recall %5.1f%%%s" % (method, label, 100 * share, 100 * miss,
                                  excess, 100 * recall, used))


def develop():
    noises = (0.0, 0.1)
    results = run(DEV_SEEDS, noises, {m: SIZES for m in METHODS},
                  "probe_develop_results.json")
    for method in METHODS:
        best = None
        for label in ["old", "gain"] + [str(s) for s in SIZES]:
            met, excess = 0, []
            print("%s, %s" % (method, label))
            for noise in noises:
                for name in a.CONDITIONS:
                    rows = [r for n, z, _, rs in results
                            if n == name and z == noise for r in rs]
                    share, miss, mean_excess, _ = values(rows, method, label)
                    met += (share >= .9) + (
                        miss <= (.15 if name == "combined" else .05))
                    excess.append(mean_excess)
                    print("%s noise %.1f %s" % (line(rows, method, label),
                                                noise, name))
            key = (met, -statistics.mean(excess))
            print("  bounds met %d of 16, mean excess %.2f" % (met, -key[1]))
            if label.isdigit() and (best is None or key > best[0]):
                best = key, label
        print("CHOSEN %s: %s" % (method, best[1]))


def test():
    noises = (0.0, 0.1, 0.2)
    results = run(TEST_SEEDS, noises, {m: (CHOSEN[m],) for m in METHODS},
                  "probe_results.json")
    for noise in noises:
        print("\n=== verdict noise %.1f%s" % (
            noise, "" if noise < .2 else " (reported, not judged)"))
        for name in a.CONDITIONS:
            groups = [rs for n, z, _, rs in results
                      if n == name and z == noise]
            rows = [r for g in groups for r in g]
            print("%s (%d trials)" % (name, len(rows)))
            for method in METHODS:
                for label in ("old", "gain", str(CHOSEN[method])):
                    print(line(rows, method, label))
            if noise >= .2:
                continue
            c = str(CHOSEN["traces"])
            share = lambda rs: statistics.mean(
                r["traces"][c][0] <= 1.5 for r in rs)
            miss = lambda rs: statistics.mean(r["traces"][c][1] for r in rs)
            bound = .15 if name == "combined" else .05
            low, high = a.interval(groups, share)
            print("  C1 %.3f [%.3f, %.3f] need 0.90: %s" % (
                share(rows), low, high,
                a.verdict(low >= .9, share(rows) >= .9)))
            low, high = a.interval(groups, miss)
            print("  C2 %.4f [%.4f, %.4f] bound %.2f: %s" % (
                miss(rows), low, high, bound,
                a.verdict(high <= bound, miss(rows) <= bound)))
            for other in ("gain", "old"):
                diff = lambda rs: statistics.mean(
                    r["traces"][c][1] - r["traces"][other][1] for r in rs)
                low, high = a.interval(groups, diff)
                label = "C3 miss minus gain rule" if other == "gain" \
                    else "   miss minus old rule"
                tail = ": %s" % a.verdict(high < 0, diff(rows) < 0) \
                    if other == "gain" else " (not judged)"
                print("  %s: %+.4f [%+.4f, %+.4f]%s" % (
                    label, diff(rows), low, high, tail))


if __name__ == "__main__":
    {"develop": develop, "test": test}[sys.argv[1]]()
