"""Minimal persistent learning kernel (standard library only).

History is an append-only list of events. Everything else is computed from it.
Components are versioned. Results record every query they made, including
queries that found nothing. A report opens a review; only a failed test
withdraws support.
"""

import hashlib
import json


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


class History:
    """Append-only, hash-chained event log."""

    def __init__(self):
        self._lines = []  # canonical JSON text, so callers cannot mutate it

    def append(self, kind, **data):
        event = {
            "n": len(self._lines),
            "kind": kind,
            "data": data,
            "parent": self.event(-1)["id"] if self._lines else None,
        }
        event["id"] = hashlib.sha256(canonical(event).encode()).hexdigest()
        self._lines.append(canonical(event))
        return event["n"]

    def event(self, n):
        return json.loads(self._lines[n])

    def events(self, kind=None):
        for line in self._lines:
            event = json.loads(line)
            if kind is None or event["kind"] == kind:
                yield event

    def save(self, path):
        with open(path, "w", encoding="utf-8") as out:
            out.write("".join(line + "\n" for line in self._lines))

    @classmethod
    def load(cls, path):
        """Rebuild a history, rejecting altered or reordered events.

        Truncation of the tail is only detectable against a saved head id.
        """
        history = cls()
        with open(path, encoding="utf-8") as source:
            for line in source:
                stored = json.loads(line)
                history.append(stored["kind"], **stored["data"])
                if history.event(-1) != stored:
                    raise ValueError("history altered at event %d" % stored["n"])
        return history


# ---------------------------------------------------------------- components

def set_component(history, name, table):
    """Record a new immutable version of a component (a string table)."""
    return history.append("component", name=name, table=table)


def environment(history):
    """Latest version of every component."""
    return {e["data"]["name"]: e["data"]["table"]
            for e in history.events("component")}


# ---------------------------------------------------------------- construction

def pronounce(word, ask):
    """Deterministic construction. It sees the environment only through ask."""
    entry = ask("lexicon", word)
    if entry is not None:
        phonemes = entry
    else:
        sounds = []
        i = 0
        while i < len(word):
            for size in (2, 1):  # longest spelling first
                piece = word[i:i + size]
                if len(piece) < size:
                    continue
                sound = None
                if i + size == len(word):  # word-final rule, written "e$"
                    sound = ask("rules", piece + "$")
                if sound is None:
                    sound = ask("rules", piece)
                if sound is not None:
                    sounds.append(sound)
                    i += size
                    break
            else:
                sounds.append("?")
                i += 1
        phonemes = " ".join(s for s in sounds if s)
    # Stand-in for neural weights: a recorded setting that formats the output.
    style = ask("voice", "format")
    return style.format(phonemes)


def construct(word, env):
    """Run the construction and return (output, recorded queries)."""
    queries = []

    def ask(component, key):
        answer = env.get(component, {}).get(key)
        queries.append([component, key, answer])
        return answer

    return pronounce(word, ask), queries


def build(history, word):
    output, queries = construct(word, environment(history))
    return history.append("result", word=word, output=output, queries=queries)


def results(history):
    return {e["n"]: e["data"] for e in history.events("result")}


def stale(history):
    """Results for which some recorded query now has a different answer."""
    env = environment(history)
    return sorted(
        n for n, r in results(history).items()
        if any(env.get(c, {}).get(k) != a for c, k, a in r["queries"]))


# ---------------------------------------------------------------- evidence

def expect(history, word, output, source):
    """Record what an identified source says the output should be."""
    return history.append("expectation", word=word, output=output,
                          source=source)


def retract(history, expectation, reason):
    return history.append("retraction", expectation=expectation, reason=reason)


def qualifying_expectations(history):
    gone = {e["data"]["expectation"] for e in history.events("retraction")}
    return {e["n"]: e["data"] for e in history.events("expectation")
            if e["n"] not in gone}


def test(history, result):
    """Compare a recorded output with qualifying expectations."""
    record = results(history)[result]
    basis = [n for n, x in qualifying_expectations(history).items()
             if x["word"] == record["word"]]
    wanted = {qualifying_expectations(history)[n]["output"] for n in basis}
    if len(wanted) != 1:
        verdict = "unknown"  # no evidence, or evidence in conflict
    elif record["output"] in wanted:
        verdict = "pass"
    else:
        verdict = "fail"
    history.append("test", result=result, verdict=verdict, basis=basis)
    return verdict


def status(history, result):
    """Computed view of the claim 'this result is correct'.

    Support rests on the expectations a test cited (justification), not on
    the components that built the result (construction).
    """
    live = qualifying_expectations(history)
    support, against, open_reviews = [], [], set()
    for e in history.events():
        d = e["data"]
        if e["kind"] == "review" and result in d["suspects"]:
            open_reviews.add(e["n"])
        elif e["kind"] == "cleared" and result in d["results"]:
            open_reviews.discard(d["review"])
        elif e["kind"] == "test" and d["result"] == result:
            if d["verdict"] != "unknown":
                open_reviews.clear()
    for e in history.events("test"):
        d = e["data"]
        if d["result"] != result or not all(n in live for n in d["basis"]):
            continue
        if d["verdict"] == "pass":
            support.append(e["n"])
        elif d["verdict"] == "fail":
            against.append(e["n"])
    return {"support": support, "against": against,
            "accepted": bool(support) and not against,
            "review": bool(open_reviews)}


# ---------------------------------------------------------------- correction

def users_of(history, queries):
    """Results that made any of these (component, key) queries."""
    wanted = {(c, k) for c, k in queries}
    return sorted(
        n for n, r in results(history).items()
        if any((c, k) in wanted for c, k, _ in r["queries"]))


def report(history, result, intended, source):
    """Open a review of everything sharing a component with the result."""
    record = results(history)[result]
    expect(history, record["word"], intended, source)
    used = {c for c, _, _ in record["queries"]}
    suspects = sorted(
        n for n, r in results(history).items()
        if used & {c for c, _, _ in r["queries"]})
    return history.append("review", result=result, suspects=suspects)


def localize(history, review, implicated, reason, source):
    """Narrow a review to users of implicated queries.

    The diagnosis is a recorded judgment by its source, not a proof.
    """
    opened = history.event(review)["data"]
    narrowed = set(users_of(history, implicated)) | {opened["result"]}
    cleared = sorted(set(opened["suspects"]) - narrowed)
    history.append("cleared", review=review, results=cleared,
                   implicated=implicated, reason=reason, source=source)
    return sorted(narrowed & set(opened["suspects"]))
