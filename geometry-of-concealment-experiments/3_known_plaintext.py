from itertools import product, permutations
from math import log2
from collections import Counter, defaultdict

def entropy_of(counter):
    total = sum(counter.values())
    return -sum(c / total * log2(c / total) for c in counter.values())

def known_plaintext(enc, A, t):
    # enc[k][x] is the observation of message x under key k; every enc[k] is a
    # bijection on {0,...,A-1}. Messages and keys are uniform and independent,
    # and t earlier pairs (x_i, enc_k(x_i)) made with the same key are known.
    K = len(enc)
    inv = []
    for k in range(K):
        table = [0] * A
        for x in range(A):
            table[enc[k][x]] = x
        inv.append(table)
    h_key = 0.0     # expected H(K | history)
    h_msg = 0.0     # expected H(X_new | Y_new, history)
    for xs in product(range(A), repeat=t):
        classes = defaultdict(list)
        for k in range(K):
            classes[tuple(enc[k][x] for x in xs)].append(k)
        for members in classes.values():
            weight = len(members) / K
            h_key += weight * log2(len(members)) / (A ** t)
            avg = 0.0
            for y in range(A):
                avg += entropy_of(Counter(inv[k][y] for k in members)) / A
            h_msg += weight * avg / (A ** t)
    return h_key, h_msg

def block_permutation_family(m, a):
    msgs = list(product(range(a), repeat=m))
    index = {x: i for i, x in enumerate(msgs)}
    enc = []
    for pi in permutations(range(m)):
        enc.append([index[tuple(x[pi[j]] for j in range(m))] for x in msgs])
    return enc, len(msgs)

def additive_family(n, q):
    msgs = list(product(range(q), repeat=n))
    index = {x: i for i, x in enumerate(msgs)}
    enc = []
    for key in msgs:
        enc.append([index[tuple((x[j] + key[j]) % q for j in range(n))] for x in msgs])
    return enc, len(msgs)

def affine_family(p):
    enc = []
    for a in range(1, p):
        for b in range(p):
            enc.append([(a * x + b) % p for x in range(p)])
    return enc, p

rows = []
def run(name, enc, A, tmax):
    K = len(enc)
    for t in range(0, tmax + 1):
        hk, hm = known_plaintext(enc, A, t)
        rows.append((name, K, A, t, hk, hm))
        print(f"{name} | key bits {log2(K):.3f} | message bits {log2(A):.3f} | t={t} | "
              f"H(K|hist)={hk:.4f} | H(X_new|Y_new,hist)={hm:.4f}", flush=True)

print("Experiment 1: known-plaintext resistance with a reused secret")
enc, A = block_permutation_family(4, 2); run("permutation of 4 binary blocks", enc, A, 3)
enc, A = block_permutation_family(4, 3); run("permutation of 4 ternary blocks", enc, A, 2)
enc, A = block_permutation_family(5, 2); run("permutation of 5 binary blocks", enc, A, 2)
enc, A = additive_family(3, 4);          run("reused additive keystream, 3 symbols mod 4", enc, A, 2)
enc, A = affine_family(7);               run("secret affine map modulo 7", enc, A, 3)

print()
print("Chain of Theorem 6.2 with the history as evidence: H(X_new|Y_new,hist) <= H(K|hist) <= H(K)")
ok = all(hm <= hk + 1e-9 and hk <= log2(K) + 1e-9 for (_, K, A, t, hk, hm) in rows)
print("holds in every row:", ok)
