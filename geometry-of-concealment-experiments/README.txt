Experimental source files for "The Geometry of Concealment" (Flyxion, December 2026).

Run each program with:  python3 -I <file>

1_ambiguity_and_refinement.py
    Tables 14.1 and 14.2 and the arithmetic of Table 14.3 (labels tab:avg, tab:refine, tab:other), with three
    independent exhaustive checks. Standard library only. Runs in seconds.
2_composition_preserved_substrate.py
    Shares, overlapping window sums, preserved observables, and substrate-derived
    keystreams (Tables 14.4 to 14.6). Standard library only. About 25 seconds.
3_known_plaintext.py
    Known-plaintext resistance (Table 14.7). Standard library only. About 30 seconds.
4_overhead.py
    Overhead comparison (Table 14.8). Needs the "cryptography" package for the
    AES-GCM and ChaCha20-Poly1305 references. Timings depend on the machine.

results_N.txt are the outputs recorded when the tables were produced. Programs 1 to 3
are deterministic apart from a fixed random seed in program 2; program 4 varies by machine.
