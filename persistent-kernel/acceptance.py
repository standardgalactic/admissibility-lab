"""Acceptance experiment. The design and criteria are fixed in PROTOCOL.md.

Needs the packages in requirements.txt. "python3 acceptance.py" runs the whole
experiment (tens of minutes); "python3 acceptance.py time" runs the timing part
alone and should be run on an otherwise idle machine.
"""

import json
import math
import random
import statistics
import sys
import time
from multiprocessing import Pool

import cmudict
from wordfreq import top_n_list

import experiment as e
import prototype as p

SIZE, BUDGET, SEEDS, TRIALS = 1600, 40, range(101, 121), 30
METHODS = ("traces", "spelling", "spelling-lex")
CONDITIONS = {
    "multi-letter": ["missing multi-letter"],
    "word-final": ["missing word-final"],
    "letter": ["wrong letter"],
    "combined": ["missing multi-letter", "wrong letter"],
}


def candidates():
    """Every candidate word, and a lexicon for those the rules get wrong."""
    listed = cmudict.dict()
    words, lexicon = [], {}
    for w in top_n_list("en", 60000):
        if p.re.fullmatch("[a-z]{3,10}", w) and w in listed:
            ok = {" ".join(s.rstrip("012") for s in v) for v in listed[w]}
            words.append((w, ok))
            if p.construct(w, p.RULES)[0] not in ok:
                lexicon[w] = sorted(ok)[0]
    return words, lexicon


WORDS, LEXICON = candidates()


def construct(word, rules):
    entry = LEXICON.get(word)
    if entry is not None:
        return entry, [("lex:" + word, entry)]
    output, queries = p.construct(word, rules)
    return output, [("lex:" + word, None)] + queries


def plain(word, rules):
    """The same construction without keeping a record."""
    entry = LEXICON.get(word)
    if entry is not None:
        return entry
    sounds, i = [], 0
    while i < len(word):
        for size in (3, 2, 1):
            piece = word[i:i + size]
            if len(piece) < size:
                continue
            sound = rules.get(piece + "$") if i + size == len(word) else None
            if sound is None:
                sound = rules.get(piece)
            if sound is not None:
                sounds.append(sound)
                i += size
                break
        else:
            sounds.append("?")
            i += 1
    return " ".join(s for s in sounds if s)


def features(method, sample, built):
    if method == "traces":
        return [{k for k, _ in q} for _, q in built]
    if method == "spelling":
        return [p.spelling(w) for w, _ in sample]
    # A private feature keeps lexicon words rankable while matching nothing.
    return [{("lexicon", w)} if w in LEXICON else p.spelling(w)
            for w, _ in sample]


def diagnose(feats, observed, tested, reported):
    failed = {i for i in tested if i in observed} | {reported}
    passed = [i for i in tested if i not in observed]
    passes = {}
    for i in passed:
        for k in feats[i]:
            passes[k] = passes.get(k, 0) + 1
    remaining, chosen = set(failed), set()
    while remaining:
        fails = {}
        for i in remaining:
            for k in feats[i]:
                fails[k] = fails.get(k, 0) + 1
        score = {k: f / math.sqrt(len(remaining) * (f + passes.get(k, 0)))
                 for k, f in fails.items()}
        best = max(score.values())
        top = {k for k, v in score.items() if v >= best - 1e-12}
        chosen |= top
        remaining = {i for i in remaining if not feats[i] & top}
    return {i for i, f in enumerate(feats) if i != reported and f & chosen}


def draw(sample, families, rng):
    """One fault set with at least 3 defective words."""
    while True:
        faulty, keys = dict(p.RULES), []
        for family in families:
            key = p.pick_fault(family, rng)
            while key in keys:
                key = p.pick_fault(family, rng)
            keys.append(key)
            if family == "wrong letter":
                faulty[key] = "?"
            else:
                del faulty[key]
        built = [construct(w, faulty) for w, _ in sample]
        defects = {i for i, (_, ok) in enumerate(sample)
                   if built[i][0] not in ok}
        if len(defects) >= 3:
            return faulty, built, defects, rng.choice(sorted(defects))


def run_sample(job):
    name, seed, noise = job
    rng = random.Random(seed)
    sample = rng.sample(WORDS, SIZE)
    rows = []
    for _ in range(TRIALS):
        _, built, defects, reported = draw(sample, CONDITIONS[name], rng)
        s = rng.randrange(10 ** 9)
        others = defects - {reported}
        flip_rng = random.Random(s + 1)
        flips = {i for i in range(SIZE) if flip_rng.random() < noise}
        observed = defects ^ (flips - {reported})
        row = {"D": len(others), "ceiling": min(1, BUDGET / len(others)),
               "regular_defects": sum(sample[i][0] not in LEXICON
                                      for i in others)}
        for method in METHODS:
            feats = features(method, sample, built)
            order = e.adaptive_order(feats, observed, reported,
                                     random.Random(s), BUDGET)
            suspects = diagnose(feats, observed, order, reported)
            row[method] = {
                "recall": len(set(order) & others) / len(others),
                "excess": len(suspects) / len(others),
                "miss": len(others - suspects) / len(others)}
        rows.append(row)
    return name, noise, seed, rows


def interval(groups, statistic, repeats=2000):
    """95 percent interval, resampling whole samples."""
    rng = random.Random(0)
    values = sorted(
        statistic([r for g in rng.choices(groups, k=len(groups)) for r in g])
        for _ in range(repeats))
    return values[int(0.025 * repeats)], values[int(0.975 * repeats)]


def verdict(passes, point):
    return "pass" if passes else "inconclusive" if point else "FAIL"


def report(groups, name, judged):
    rows = [r for g in groups for r in g]
    mean = statistics.mean

    def over(f):
        return lambda rs: mean(f(r) for r in rs)

    regular = sum(r["regular_defects"] for r in rows)
    ceiling = mean(r["ceiling"] for r in rows)
    print("\n%s: %d trials, mean D %.1f, mean ceiling %.1f%%, "
          "defects outside lexicon %.0f%%" % (
              name, len(rows), mean(r["D"] for r in rows), 100 * ceiling,
              100 * regular / sum(r["D"] for r in rows)))
    for m in METHODS:
        print("  %-13s recall %5.1f%%  excess mean %5.2f median %5.2f "
              "share<=1.5 %5.1f%%  miss %5.1f%%" % (
                  m, 100 * mean(r[m]["recall"] for r in rows),
                  mean(r[m]["excess"] for r in rows),
                  statistics.median(r[m]["excess"] for r in rows),
                  100 * mean(r[m]["excess"] <= 1.5 for r in rows),
                  100 * mean(r[m]["miss"] for r in rows)))
    if not judged:
        return
    share = over(lambda r: r["traces"]["excess"] <= 1.5)
    low, high = interval(groups, share)
    print("  C1 excess: %.3f [%.3f, %.3f] %s" % (
        share(rows), low, high, verdict(low >= .9, share(rows) >= .9)))
    for m in METHODS:
        bound = .15 if name == "combined" else .05
        miss = over(lambda r: r[m]["miss"])
        low, high = interval(groups, miss)
        label = "C2 miss" if m == "traces" else "   (%s meets it?)" % m
        print("  %s: %.4f [%.4f, %.4f] bound %.2f %s" % (
            label, miss(rows), low, high, bound,
            verdict(high <= bound, miss(rows) <= bound)))
    base = max(METHODS[1:], key=lambda m: mean(r[m]["recall"] for r in rows))
    gap = ceiling - mean(r[base]["recall"] for r in rows)
    need = .05 if gap >= .10 else -.02
    diff = over(lambda r: r["traces"]["recall"] - r[base]["recall"])
    low, high = interval(groups, diff)
    print("  C3 discovery vs %s (%.1f points below ceiling): "
          "%+.2f [%+.2f, %+.2f] points, need %+.0f: %s" % (
              base, 100 * gap, 100 * diff(rows), 100 * low, 100 * high,
              100 * need, verdict(low >= need, diff(rows) >= need)))


def timing():
    clock = time.process_time
    print("CPU seconds for 30 episodes, seed 101, median of 5")
    for name, families in CONDITIONS.items():
        rng = random.Random(101)
        sample = rng.sample(WORDS, SIZE)
        episodes = [draw(sample, families, rng) +
                    (rng.randrange(10 ** 9),) for _ in range(30)]
        totals, verdicts = {}, {}
        for method in METHODS + ("exhaustive",):
            runs = []
            for _ in range(5):
                count = 0
                start = clock()
                if method == "traces":
                    # Charge only what recording adds to the first build.
                    t = clock()
                    for w, _ in sample:
                        plain(w, p.RULES)
                    bare = clock() - t
                    t = clock()
                    built = [construct(w, p.RULES) for w, _ in sample]
                    features(method, sample, built)
                    recorded = clock() - t
                    index = recorded - bare
                elif method != "exhaustive":
                    t = clock()
                    features(method, sample, None)
                    index = clock() - t
                else:
                    index = 0.0
                spent = index
                for faulty, built, defects, reported, s in episodes:
                    if method != "exhaustive":
                        feats = features(method, sample, built)
                    t = clock()
                    if method == "exhaustive":
                        check = [i for i in range(SIZE) if i != reported]
                    else:
                        order = e.adaptive_order(
                            feats, defects, reported, random.Random(s),
                            BUDGET)
                        check = set(order) | diagnose(
                            feats, defects, order, reported)
                    for i in check:
                        if method == "traces":
                            construct(sample[i][0], faulty)
                        else:
                            plain(sample[i][0], faulty)
                    spent += clock() - t
                    count += len(check)
                runs.append(spent)
            totals[method] = statistics.median(runs)
            verdicts[method] = count
        print("\n" + name)
        for m in totals:
            line = "  %-13s %8.3f s  verdicts %6d" % (
                m, totals[m], verdicts[m])
            if m != "exhaustive":
                saved = verdicts["exhaustive"] - verdicts[m]
                line += "  break-even price per verdict %.2e s" % (
                    max(0, totals[m] - totals["exhaustive"]) / saved)
            print(line)


def main():
    assert all(plain(w, p.RULES) == construct(w, p.RULES)[0] for w, _ in WORDS)
    print("%d words, %d with lexicon entries" % (len(WORDS), len(LEXICON)))
    jobs = [(n, s, noise) for noise in (0.0, 0.1) for n in CONDITIONS
            for s in SEEDS]
    with Pool() as pool:
        results = pool.map(run_sample, jobs, chunksize=1)
    with open("acceptance_results.json", "w") as f:
        json.dump(results, f)
    for noise in (0.0, 0.1):
        print("\n=== verdict noise %.1f%s" % (
            noise, "" if noise == 0 else " (reported, not judged)"))
        for name in CONDITIONS:
            groups = [r for n, z, _, r in results if n == name and z == noise]
            report(groups, name, noise == 0)


if __name__ == "__main__":
    if sys.argv[1:] == ["time"]:
        timing()
    else:
        main()
