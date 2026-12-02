from itertools import product
from math import comb, log2, pi, e
from collections import Counter, defaultdict

def entropy(counter):
    total = sum(counter.values())
    return -sum(c / total * log2(c / total) for c in counter.values())

def binom_entropy(m):
    h = 0.0
    for r in range(m + 1):
        p = comb(m, r) / 2 ** m
        h -= p * log2(p)
    return h

def closed_form_cond(m):
    # H(X | weight(X)) for X uniform on {0,1}^m
    return m - binom_entropy(m)

def asymptotic(m):
    return m - 0.5 * log2(pi * e * m / 2)

# ---- Independent checks by exhaustive enumeration -------------------------

def brute_cond_entropy_weight(n):
    # H(X | Y) with Y = Hamming weight, by grouping all 2^n strings into fibres
    fibres = Counter(sum(x) for x in product((0, 1), repeat=n))
    total = 2 ** n
    return sum(size / total * log2(size) for size in fibres.values())

def brute_cond_entropy_refined(n, k):
    # H(X | Y, E) where E reveals the first k coordinates, by grouping strings
    # according to the pair (weight, revealed prefix)
    groups = Counter((sum(x), x[:k]) for x in product((0, 1), repeat=n))
    total = 2 ** n
    return sum(size / total * log2(size) for size in groups.values())

def brute_pad_reuse_information(n):
    # I(M1,M2 ; C1,C2) computed from the exact joint distribution of
    # (M1, M2, K) uniform on n-bit strings, C_i = M_i xor K
    joint = Counter()
    for m1, m2, key in product(range(2 ** n), repeat=3):
        joint[((m1, m2), (m1 ^ key, m2 ^ key))] += 1
    total = sum(joint.values())
    pm, pc = Counter(), Counter()
    for (m, c), cnt in joint.items():
        pm[m] += cnt
        pc[c] += cnt
    info = 0.0
    for (m, c), cnt in joint.items():
        info += cnt / total * log2((cnt * total) / (pm[m] * pc[c]))
    return info

print("Check A: exhaustive enumeration against closed form, Hamming weight")
worst = 0.0
for n in range(1, 19):
    d = abs(brute_cond_entropy_weight(n) - closed_form_cond(n))
    worst = max(worst, d)
print("  n = 1..18, largest absolute difference:", f"{worst:.2e}")

print("Check B: exhaustive enumeration against closed form, partial evidence (n = 12)")
worst = 0.0
for k in range(0, 13):
    d = abs(brute_cond_entropy_refined(12, k) - closed_form_cond(12 - k))
    worst = max(worst, d)
print("  k = 0..12, largest absolute difference:", f"{worst:.2e}")

print("Check C: pad reuse, mutual information from the exact joint distribution")
for n in (1, 2, 3, 4):
    print("  n =", n, " I(M1,M2;C1,C2) =", round(brute_pad_reuse_information(n), 6))

# ---- Closed-form tables ---------------------------------------------------

print()
print("Table 14.1: averaging of n bits (weight revealed)")
print("n, log2 C(n,n/2), H(X|Y), asymptotic, H(Y)")
for n in (4, 8, 12, 16, 20, 24, 32, 64, 128):
    print(n, round(log2(comb(n, n // 2)), 3), round(closed_form_cond(n), 3),
          round(asymptotic(n), 3), round(binom_entropy(n), 3))

print()
print("Table 14.2: n = 64, k coordinates revealed")
n = 64
for k in (0, 8, 16, 32, 48, 56, 60, 63, 64):
    m = n - k
    h = closed_form_cond(m) if m > 0 else 0.0
    print(k, round(h, 3), round(h / n, 4))

print()
print("Last unknown coordinates: m, H, drop from previous m")
prev = 0.0
for m in range(1, 9):
    h = closed_form_cond(m)
    print(m, round(h, 3), round(h - prev, 3))
    prev = h

print()
print("Arithmetic (no experiment): commitments and offsets")
for N in (10**3, 10**6, 10**9):
    print(N, round(log2(N) + 64, 2))
for L in (10**5, 1.2 * 10**6, 10**8):
    print(L, round(log2(L), 2))

print()
print("Entropy of a biased bit, P(X=1)=0.99:",
      round(-(0.99 * log2(0.99) + 0.01 * log2(0.01)), 4))
