import os, random, struct, time, statistics, platform
from cryptography.hazmat.primitives.ciphers.aead import AESGCM, ChaCha20Poly1305
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms

SYSRAND = random.SystemRandom()

# ---------------------------------------------------------------------------
# Constructions (standard library only, except the two reference AEADs)
# ---------------------------------------------------------------------------

def xor_bytes(a, b):
    n = len(a)
    return (int.from_bytes(a, "big") ^ int.from_bytes(b, "big")).to_bytes(n, "big")

def pad_encrypt(msg, key):
    # additive pad; key must be as long as the message
    return xor_bytes(msg, key)

def two_share_encrypt(msg):
    a = os.urandom(len(msg))
    return a, xor_bytes(msg, a)

def shamir_2_of_3_encrypt(msg):
    # threshold 2 of 3 over GF(257), one polynomial per byte, 16-bit shares
    coeffs = os.urandom(2 * len(msg))
    c = [(coeffs[2 * i] << 8 | coeffs[2 * i + 1]) % 257 for i in range(len(msg))]
    s1 = [(m + ci) % 257 for m, ci in zip(msg, c)]
    s2 = [(m + 2 * ci) % 257 for m, ci in zip(msg, c)]
    s3 = [(m + 3 * ci) % 257 for m, ci in zip(msg, c)]
    return s1, s2, s3

def block_permutation_encrypt(msg, perm, block=16):
    blocks = [msg[i:i + block] for i in range(0, len(msg), block)]
    return b"".join(blocks[j] for j in perm)

def fibre_resample(msg):
    # release a uniformly random rearrangement of the bytes (preserves the multiset)
    data = list(msg)
    SYSRAND.shuffle(data)
    return bytes(data)

def aggregate_with_residual(msg, q=256):
    # aggregate (sum modulo q) is public, residual coordinates retained
    return sum(msg) % q, msg[:-1]

def chacha20_block(key_words, counter, nonce_words):
    def qr(s, a, b, c, d):
        s[a] = (s[a] + s[b]) & 0xffffffff; s[d] ^= s[a]; s[d] = ((s[d] << 16) | (s[d] >> 16)) & 0xffffffff
        s[c] = (s[c] + s[d]) & 0xffffffff; s[b] ^= s[c]; s[b] = ((s[b] << 12) | (s[b] >> 20)) & 0xffffffff
        s[a] = (s[a] + s[b]) & 0xffffffff; s[d] ^= s[a]; s[d] = ((s[d] << 8) | (s[d] >> 24)) & 0xffffffff
        s[c] = (s[c] + s[d]) & 0xffffffff; s[b] ^= s[c]; s[b] = ((s[b] << 7) | (s[b] >> 25)) & 0xffffffff
    init = [0x61707865, 0x3320646e, 0x79622d32, 0x6b206574] + key_words + [counter] + nonce_words
    s = init[:]
    for _ in range(10):
        qr(s, 0, 4, 8, 12); qr(s, 1, 5, 9, 13); qr(s, 2, 6, 10, 14); qr(s, 3, 7, 11, 15)
        qr(s, 0, 5, 10, 15); qr(s, 1, 6, 11, 12); qr(s, 2, 7, 8, 13); qr(s, 3, 4, 9, 14)
    return struct.pack("<16I", *[(x + y) & 0xffffffff for x, y in zip(s, init)])

def chacha20_keystream(key, nonce, length, counter=1):
    kw = list(struct.unpack("<8I", key))
    nw = list(struct.unpack("<3I", nonce))
    out = bytearray()
    while len(out) < length:
        out += chacha20_block(kw, counter, nw)
        counter += 1
    return bytes(out[:length])

def chacha20_encrypt_pure(msg, key, nonce):
    return xor_bytes(msg, chacha20_keystream(key, nonce, len(msg)))

# ---------------------------------------------------------------------------
# Correctness check of the pure-Python ChaCha20 against the library
# ---------------------------------------------------------------------------
key = os.urandom(32); nonce = os.urandom(12)
lib = Cipher(algorithms.ChaCha20(key, struct.pack("<I", 1) + nonce), mode=None).encryptor()
ref = lib.update(b"\x00" * 1000)
assert chacha20_keystream(key, nonce, 1000) == ref, "pure ChaCha20 disagrees with the library"
print("pure-Python ChaCha20 agrees with the library keystream on 1000 bytes")

# ---------------------------------------------------------------------------
# Timing
# ---------------------------------------------------------------------------
def timeit(fn, repeats):
    best = []
    for _ in range(repeats):
        t0 = time.perf_counter(); fn(); best.append(time.perf_counter() - t0)
    return statistics.median(best)

sizes = {1024: 9, 65536: 5, 1048576: 3}
print()
print("Python", platform.python_version(), "|", platform.machine(), "| 2 shared cores, Xeon 2.30 GHz; medians; MB/s = 10^6 bytes per second")
print("name | size | seconds | MB/s")
rows = []
def bench(name, make, size, repeats):
    fn = make(size)
    fn()  # warm up
    t = timeit(fn, repeats)
    rate = size / t / 1e6
    rows.append((name, size, t, rate))
    print(f"{name} | {size} | {t:.6f} | {rate:.2f}", flush=True)

for size, rep in sizes.items():
    msg = os.urandom(size)
    pad_key = os.urandom(size)
    nblocks = size // 16
    perm = list(range(nblocks)); SYSRAND.shuffle(perm)
    k = os.urandom(32); n = os.urandom(12)
    aes = AESGCM(AESGCM.generate_key(128)); chacha = ChaCha20Poly1305(os.urandom(32))
    bench("AES-128-GCM (library, C)",           lambda s: (lambda: aes.encrypt(n, msg, None)), size, rep)
    bench("ChaCha20-Poly1305 (library, C)",     lambda s: (lambda: chacha.encrypt(n, msg, None)), size, rep)
    bench("ChaCha20 (pure Python)",             lambda s: (lambda: chacha20_encrypt_pure(msg, k, n)), size, max(1, rep // 3) if size > 65536 else rep)
    bench("Additive pad, key reused",           lambda s: (lambda: pad_encrypt(msg, pad_key)), size, rep)
    bench("Two-share XOR with fresh randomness", lambda s: (lambda: two_share_encrypt(msg)), size, rep)
    bench("Shamir 2-of-3 over GF(257)",         lambda s: (lambda: shamir_2_of_3_encrypt(msg)), size, max(1, rep // 3) if size > 65536 else rep)
    bench("Secret block permutation (16-byte blocks)", lambda s: (lambda: block_permutation_encrypt(msg, perm)), size, rep)
    bench("Fibre resampling (random byte shuffle)",    lambda s: (lambda: fibre_resample(msg)), size, max(1, rep // 3) if size > 65536 else rep)
    bench("Aggregate with private residual",    lambda s: (lambda: aggregate_with_residual(msg)), size, rep)

print()
print("Expansion and randomness per input byte (analytic from the constructions)")
print("AES-GCM: +28 bytes fixed (12-byte nonce, 16-byte tag); key 16 bytes")
print("ChaCha20-Poly1305: +28 bytes fixed; key 32 bytes")
print("Pure ChaCha20: +12 bytes nonce; key 32 bytes")
print("Additive pad: x1.0; 1.0 key byte per message byte")
print("Two-share XOR: x2.0; 1.0 random byte per message byte")
print("Shamir 2-of-3 over GF(257): x6.0 (three 16-bit shares); 2.0 random bytes per message byte")
print("Block permutation: x1.0; key log2(N!) bits for N blocks")
print("Fibre resampling: x1.0; lossy")
print("Aggregate with residual: x1.0; keeps n-1 bytes private")
