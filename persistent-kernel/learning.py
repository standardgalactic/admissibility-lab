"""Turn corrections into rules and measure the library on unseen words.

"python3 learning.py develop" compares minimum supports on development streams.
"python3 learning.py test" runs the frozen choice, as described in PROTOCOL4.md.
Needs the packages in requirements.txt.
"""

import json
import random
import statistics
import sys
import time
from multiprocessing import Pool

import acceptance as a
import prototype as p

STREAM, RESERVED, BATCH = 4000, 4000, 500
SUPPORTS = (1, 2, 4, 8)
CHOSEN = 2
DEV_SEEDS, TEST_SEEDS = range(401, 404), range(411, 421)
MARK = "*"


def rule_cost(key, sound):
    return len(key) + len(sound.split()) + 1


def exception_cost(word, target):
    return len(word) + len(target.split()) + 1


class Library:
    """Rules plus the exceptions needed to keep every known case right."""

    def __init__(self):
        self.rules = dict(p.RULES)
        self.words = {}     # word -> (accepted, target)
        self.keys = {}      # word -> keys consulted by its construction
        self.users = {}     # key -> words that consulted it
        self.wrong = set()  # known words that need an exception
        self.proposals = {}  # word -> rules that would repair it
        self.support = {}   # (key, sound) -> words it would repair
        self.built = 0      # constructions executed

    def construct(self, word, rules):
        self.built += 1
        return p.construct(word, rules)

    def repairs(self, word):
        """Single rule changes that would make this word acceptable."""
        target = self.words[word][1]
        found = set()
        for key in self.keys[word]:
            output, _ = self.construct(word, {**self.rules, key: MARK})
            tokens = output.split()
            if tokens.count(MARK) != 1:
                continue
            at = tokens.index(MARK)
            before, after = tokens[:at], tokens[at + 1:]
            goal = target.split()
            end = len(goal) - len(after)
            if (end >= at and goal[:at] == before and goal[end:] == after
                    and end - at <= 4):
                sound = " ".join(goal[at:end])
                if sound != self.rules.get(key):
                    found.add((key, sound))
        return found

    def refresh(self, word):
        """Rebuild one known case and update every index that mentions it."""
        output, queries = self.construct(word, self.rules)
        for k in self.keys.get(word, ()):
            self.users[k].discard(word)
        self.keys[word] = {k for k, _ in queries}
        for k in self.keys[word]:
            self.users.setdefault(k, set()).add(word)
        for rule in self.proposals.pop(word, ()):
            self.support[rule].discard(word)
        if output in self.words[word][0]:
            self.wrong.discard(word)
        else:
            self.wrong.add(word)
            self.proposals[word] = self.repairs(word)
            for rule in self.proposals[word]:
                self.support.setdefault(rule, set()).add(word)

    def observe(self, word, accepted, target):
        self.words[word] = accepted, target
        self.refresh(word)
        return word in self.wrong

    def change(self, key, sound, min_support):
        """Judge a rule on the cases that consulted its key; True if kept."""
        trial = {**self.rules, key: sound}
        gained, lost = [], []
        for w in sorted(self.users.get(key, ())):
            right = self.construct(w, trial)[0] in self.words[w][0]
            if right and w in self.wrong:
                gained.append(w)
            elif not right and w not in self.wrong:
                lost.append(w)
        delta = rule_cost(key, sound)
        if key in self.rules:
            delta -= rule_cost(key, self.rules[key])
        delta -= sum(exception_cost(w, self.words[w][1]) for w in gained)
        delta += sum(exception_cost(w, self.words[w][1]) for w in lost)
        if delta >= 0 or len(gained) - len(lost) < min_support:
            return False
        affected = sorted(self.users.get(key, ()))
        self.rules[key] = sound
        for w in affected:
            self.refresh(w)
        return True

    def induce(self, min_support):
        """Greedy: try candidates by support until none is accepted."""
        rejected = set()
        while True:
            ranked = sorted(
                (r for r, ws in self.support.items()
                 if len(ws) >= min_support and r not in rejected),
                key=lambda r: (-len(self.support[r]), r))
            for rule in ranked:
                if self.change(*rule, min_support):
                    break
                rejected.add(rule)
            else:
                return

    def length(self):
        return (sum(rule_cost(k, s) for k, s in self.rules.items()) +
                sum(exception_cost(w, self.words[w][1]) for w in self.wrong))


def accuracy(rules, reserved):
    return {w for w, ok in reserved if p.construct(w, rules)[0] in ok}


def run_stream(job):
    seed, support = job
    rng = random.Random(seed)
    drawn = rng.sample(a.WORDS, STREAM + RESERVED)
    stream, reserved = drawn[:STREAM], drawn[STREAM:]
    memory_right = accuracy(p.RULES, reserved)
    learner = Library()
    previous = memory_right
    batches = []
    spent = {"incremental": 0.0, "rebuild": 0.0}
    rebuilt_total = 0
    for start in range(0, STREAM, BATCH):
        batch = stream[start:start + BATCH]
        # Errors are counted as each word arrives, before it is learned.
        errors = {"memorizer": sum(
            p.construct(w, p.RULES)[0] not in ok for w, ok in batch)}
        errors["incremental"] = sum(
            p.construct(w, learner.rules)[0] not in ok for w, ok in batch)
        errors["rebuild"] = (
            sum(p.construct(w, fresh.rules)[0] not in ok for w, ok in batch)
            if start else errors["memorizer"])
        clock = time.process_time()
        for w, ok in batch:
            learner.observe(w, ok, sorted(ok)[0])
        learner.induce(support)
        spent["incremental"] += time.process_time() - clock
        clock = time.process_time()
        fresh = Library()
        for w, ok in stream[:start + BATCH]:
            fresh.observe(w, ok, sorted(ok)[0])
        fresh.induce(support)
        spent["rebuild"] += time.process_time() - clock
        rebuilt_total += fresh.built
        right = accuracy(learner.rules, reserved)
        base_wrong = sum(p.construct(w, p.RULES)[0] not in ok
                         for w, ok in stream[:start + BATCH])
        batches.append({
            "seen": start + len(batch), "errors": errors,
            "reserved": {
                "memorizer": len(memory_right) / RESERVED,
                "incremental": len(right) / RESERVED,
                "rebuild": len(accuracy(fresh.rules, reserved)) / RESERVED},
            "exceptions": {"memorizer": base_wrong,
                           "incremental": len(learner.wrong),
                           "rebuild": len(fresh.wrong)},
            "length": {"incremental": learner.length(),
                       "rebuild": fresh.length()},
            "built": {"incremental": learner.built,
                      "rebuild": rebuilt_total},
            "cpu": dict(spent),
            "lost": len(previous - right), "won": len(right - previous)})
        previous = right
    # Selective rechecking must agree with a full replay.
    replay = {w for w, (ok, _) in learner.words.items()
              if p.construct(w, learner.rules)[0] not in ok}
    keys_match = all(
        {k for k, _ in p.construct(w, learner.rules)[1]} == learner.keys[w]
        for w in learner.words)
    changed = {k: s for k, s in learner.rules.items() if p.RULES.get(k) != s}
    return {"seed": seed, "support": support, "batches": batches,
            "replay_matches": replay == learner.wrong and keys_match,
            "changed": changed}


def show(result):
    last = result["batches"][-1]
    print("seed %d support %d replay %s rules changed %d" % (
        result["seed"], result["support"], result["replay_matches"],
        len(result["changed"])))
    for name in ("reserved", "exceptions", "errors", "length", "built", "cpu"):
        print("  %-11s %s" % (name, "  ".join(
            "%s %.4g" % kv for kv in last[name].items())))
    print("  reserved by batch (incremental): " + " ".join(
        "%.1f" % (100 * b["reserved"]["incremental"])
        for b in result["batches"]))


def develop():
    with Pool() as pool:
        results = pool.map(run_stream, [(s, m) for m in SUPPORTS
                                        for s in DEV_SEEDS], chunksize=1)
    with open("learning_develop_results.json", "w") as f:
        json.dump(results, f)
    for r in results:
        show(r)
    scores = {m: statistics.mean(
        r["batches"][-1]["reserved"]["incremental"]
        for r in results if r["support"] == m) for m in SUPPORTS}
    print("mean reserved accuracy by support:", scores)
    print("CHOSEN", max(scores, key=scores.get))


def interval(values, repeats=2000):
    rng = random.Random(0)
    means = sorted(statistics.mean(rng.choices(values, k=len(values)))
                   for _ in range(repeats))
    return means[int(0.025 * repeats)], means[int(0.975 * repeats)]


def test():
    with Pool() as pool:
        results = pool.map(run_stream, [(s, CHOSEN) for s in TEST_SEEDS],
                           chunksize=1)
    with open("learning_results.json", "w") as f:
        json.dump(results, f)
    for r in results:
        show(r)
    mean = statistics.mean
    print("\nmeans over %d streams, by words seen" % len(results))
    for i in range(STREAM // BATCH):
        rows = [r["batches"][i] for r in results]
        print("seen %d  won %.1f lost %.1f" % (
            rows[0]["seen"], mean(b["won"] for b in rows),
            mean(b["lost"] for b in rows)))
        for name in ("reserved", "exceptions", "errors", "built", "cpu",
                     "length"):
            print("  %-11s %s" % (name, "  ".join(
                "%s %.4f" % (k, mean(b[name][k] for b in rows))
                for k in rows[0][name])))

    def final(r, name, who):
        return r["batches"][-1][name][who]

    def judge(label, values, need, upper=False):
        low, high = interval(values)
        point = mean(values)
        if upper:
            result = a.verdict(high <= need, point <= need)
        else:
            result = a.verdict(low >= need, point >= need)
        print("%s: %.4f [%.4f, %.4f] need %s %s: %s" % (
            label, point, low, high, "<=" if upper else ">=", need, result))

    print()
    judge("C1 reserved, incremental minus memorizer", [
        final(r, "reserved", "incremental") -
        final(r, "reserved", "memorizer") for r in results], 0.05)
    judge("C2 reserved, incremental minus rebuild", [
        final(r, "reserved", "incremental") -
        final(r, "reserved", "rebuild") for r in results], -0.01)
    judge("C3 exceptions, incremental over memorizer", [
        final(r, "exceptions", "incremental") /
        final(r, "exceptions", "memorizer") for r in results], 0.90, True)
    judge("C4 last-batch errors, incremental over memorizer", [
        final(r, "errors", "incremental") /
        final(r, "errors", "memorizer") for r in results], 0.90, True)
    judge("C5 constructions, incremental over rebuild", [
        final(r, "built", "incremental") /
        final(r, "built", "rebuild") for r in results], 0.50, True)
    print("C6 selective rechecking equals full replay: %d of %d" % (
        sum(r["replay_matches"] for r in results), len(results)))


if __name__ == "__main__":
    {"develop": develop, "test": test}[sys.argv[1]]()
