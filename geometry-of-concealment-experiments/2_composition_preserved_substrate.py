import random
from itertools import product
from math import log2
from collections import Counter

def H(counter):
    total = sum(counter.values())
    return -sum(c / total * log2(c / total) for c in counter.values())

def mutual_information(joint):
    # joint: Counter over pairs (a, b)
    ca, cb = Counter(), Counter()
    for (a, b), c in joint.items():
        ca[a] += c
        cb[b] += c
    return H(ca) + H(cb) - H(joint)

# =========================================================================
# Experiment 2: composition
# =========================================================================
print("Experiment 2a: shares of an n-bit secret S, A uniform, B = S xor A")
for n in (1, 2, 3, 4):
    jA, jB, jAB = Counter(), Counter(), Counter()
    for s, a in product(range(2 ** n), repeat=2):
        b = s ^ a
        jA[(s, a)] += 1
        jB[(s, b)] += 1
        jAB[(s, (a, b))] += 1
    print(" n =", n, " I(S;A) =", round(mutual_information(jA), 6),
          " I(S;B) =", round(mutual_information(jB), 6),
          " I(S;A,B) =", round(mutual_information(jAB), 6))

print()
print("Experiment 2b: overlapping window sums of a 12-bit string")
n, w = 12, 4
windows = [tuple(range(i, i + w)) for i in range(n - w + 1)]
strings = list(product((0, 1), repeat=n))
def obs(x, j):
    return sum(x[i] for i in windows[j])
single = []
for j in range(len(windows)):
    single.append(H(Counter(obs(x, j) for x in strings)))
print(" individual leakage I(X;Y_j) = H(Y_j):", [round(v, 3) for v in single])
print(" j, sum of individual leakages, joint leakage, H(X | Y_1..Y_j)")
for j in range(0, len(windows) + 1):
    if j == 0:
        joint_leak, sum_ind = 0.0, 0.0
    else:
        joint_leak = H(Counter(tuple(obs(x, i) for i in range(j)) for x in strings))
        sum_ind = sum(single[:j])
    print(" ", j, round(sum_ind, 3), round(joint_leak, 3), round(n - joint_leak, 3))

# =========================================================================
# Experiment 3: release that preserves selected observables
# =========================================================================
print()
print("Experiment 3: X uniform on {0,1,2,3}^5; release Y uniform over the fibre of f(X)")
alphabet, length = 4, 5
space = list(product(range(alphabet), repeat=length))
def f_sum(x): return sum(x)
def f_mean_var(x): return (sum(x), sum(v * v for v in x))
def f_hist(x): return tuple(sorted(x))
print(" observable, H(f(X)), I(X;Y) for fibre-resampling, H(X|Y), H(X)-H(f(X)), I(X;Y) when Y=(f(X),X_1)")
HX = log2(len(space))
for name, f in (("sum", f_sum), ("sum and sum of squares", f_mean_var), ("sorted multiset", f_hist)):
    fibres = {}
    for x in space:
        fibres.setdefault(f(x), []).append(x)
    Hf = H(Counter(f(x) for x in space))
    joint = Counter()
    for x in space:
        fib = fibres[f(x)]
        for y in fib:
            joint[(x, y)] += 1.0 / len(fib)
    # joint masses are proportional to probabilities; scale to integers for H()
    scale = 10 ** 9
    joint_int = Counter({k: v * scale for k, v in joint.items()})
    I1 = mutual_information(joint_int)
    joint2 = Counter(((x), (f(x), x[0])) for x in space)
    I2 = mutual_information(joint2)
    print(" ", name, round(Hf, 4), round(I1, 4), round(HX - I1, 4), round(HX - Hf, 4), round(I2, 4))

# =========================================================================
# Experiment 4: substrate-derived families
# =========================================================================
print()
print("Experiment 4: keystream read from a public random text, 3-letter messages, mod 26")
msgs = list(product(range(26), repeat=3))

def exact_ambiguity(corpus, keys):
    # keys: list of (offset, step); X uniform on msgs, K uniform on keys
    L = len(corpus)
    streams = [tuple(corpus[(o + i * s) % L] for i in range(3)) for o, s in keys]
    joint = Counter()
    for x in msgs:
        for st in streams:
            y = tuple((x[i] + st[i]) % 26 for i in range(3))
            joint[(x, y)] += 1
    marg = Counter()
    for (x, y), c in joint.items():
        marg[y] += c
    return H(joint) - H(marg), len(set(streams))

random.seed(20261201)
print(" 4a. fixed key space of 16 offsets x 4 steps = 64 keys, corpus length L varies")
print(" L, distinct keystreams, H(X|Y,P) in bits, log2 of key space")
for L in (16, 32, 64, 256, 1024, 4096):
    corpus = [random.randrange(26) for _ in range(L)]
    keys = [(o, s) for o in range(16) for s in (1, 2, 3, 4)]
    h, d = exact_ambiguity(corpus, keys)
    print(" ", L, d, round(h, 4), round(log2(len(keys)), 4))

print(" 4b. key is an offset into the whole text (step 1), key space grows with L")
print(" L, H(X|Y,P) in bits, log2 L")
for L in (16, 32, 64, 128, 256):
    corpus = [random.randrange(26) for _ in range(L)]
    keys = [(o, 1) for o in range(L)]
    h, d = exact_ambiguity(corpus, keys)
    print(" ", L, round(h, 4), round(log2(L), 4))

print(" 4c. a repetitive corpus: the same text repeated, so streams collide")
for L, period in ((64, 4), (64, 8), (64, 16)):
    base = [random.randrange(26) for _ in range(period)]
    corpus = [base[i % period] for i in range(L)]
    keys = [(o, 1) for o in range(L)]
    h, d = exact_ambiguity(corpus, keys)
    print("  L =", L, "period =", period, "distinct keystreams =", d, "H =", round(h, 4), "log2 L =", round(log2(L), 4))
