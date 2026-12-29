"""Polynomial arithmetic in R_q = Z_q[X]/(X^256 + 1) with the FIPS 203 NTT.

Educational code: not constant-time. Do not use it to protect real data.
"""
from __future__ import annotations

import random
import timeit
from collections.abc import Sequence

N = 256
Q = 3329
ZETA = 17
_INV_128 = pow(128, -1, Q)  # 3303


def _bit_rev7(i: int) -> int:
    return int(f"{i:07b}"[::-1], 2)


# zeta^BitRev7(i) drives the butterflies; zeta^(2*BitRev7(i)+1) the 128 base cases.
_ZETAS = tuple(pow(ZETA, _bit_rev7(i), Q) for i in range(128))
_GAMMAS = tuple(pow(ZETA, 2 * _bit_rev7(i) + 1, Q) for i in range(128))


def _reduced(f: Sequence[int]) -> list[int]:
    """Validate the length and return a fresh copy reduced mod q."""
    if len(f) != N:
        raise ValueError(f"expected {N} coefficients, got {len(f)}")
    return [c % Q for c in f]


def poly_mul_naive(f: Sequence[int], g: Sequence[int]) -> list[int]:
    """Schoolbook negacyclic product, O(n^2): X^256 wraps around as -1."""
    a, b = _reduced(f), _reduced(g)
    h = [0] * N
    for i, ai in enumerate(a):
        for j, bj in enumerate(b):
            k = i + j
            if k < N:
                h[k] += ai * bj
            else:
                h[k - N] -= ai * bj
    return [c % Q for c in h]


def ntt(f: Sequence[int]) -> list[int]:
    """FIPS 203, Algorithm 9."""
    f_hat = _reduced(f)
    i = 1
    length = 128
    while length >= 2:
        for start in range(0, N, 2 * length):
            zeta = _ZETAS[i]
            i += 1
            for j in range(start, start + length):
                t = zeta * f_hat[j + length] % Q
                f_hat[j + length] = (f_hat[j] - t) % Q
                f_hat[j] = (f_hat[j] + t) % Q
        length //= 2
    return f_hat


def ntt_inverse(f_hat: Sequence[int]) -> list[int]:
    """FIPS 203, Algorithm 10."""
    f = _reduced(f_hat)
    i = 127
    length = 2
    while length <= 128:
        for start in range(0, N, 2 * length):
            zeta = _ZETAS[i]
            i -= 1
            for j in range(start, start + length):
                t = f[j]
                f[j] = (t + f[j + length]) % Q
                f[j + length] = zeta * (f[j + length] - t) % Q
        length *= 2
    return [c * _INV_128 % Q for c in f]


def base_case_multiply(a0: int, a1: int, b0: int, b1: int, gamma: int) -> tuple[int, int]:
    """FIPS 203, Algorithm 12: (a0 + a1 X)(b0 + b1 X) mod (X^2 - gamma)."""
    return (a0 * b0 + a1 * b1 * gamma) % Q, (a0 * b1 + a1 * b0) % Q


def multiply_ntts(f_hat: Sequence[int], g_hat: Sequence[int]) -> list[int]:
    """FIPS 203, Algorithm 11."""
    a, b = _reduced(f_hat), _reduced(g_hat)
    h = [0] * N
    for i, gamma in enumerate(_GAMMAS):
        h[2 * i], h[2 * i + 1] = base_case_multiply(
            a[2 * i], a[2 * i + 1], b[2 * i], b[2 * i + 1], gamma
        )
    return h


def poly_mul_ntt(f: Sequence[int], g: Sequence[int]) -> list[int]:
    """Negacyclic product through the NTT domain, O(n log n)."""
    return ntt_inverse(multiply_ntts(ntt(f), ntt(g)))


def benchmark(rounds: int = 20, repeats: int = 5) -> tuple[float, float]:
    """Return (naive_seconds, ntt_seconds) per multiplication, best of `repeats`."""
    rng = random.Random(0)
    f = [rng.randrange(Q) for _ in range(N)]
    g = [rng.randrange(Q) for _ in range(N)]

    def best(multiply) -> float:
        return min(timeit.repeat(lambda: multiply(f, g), number=rounds, repeat=repeats)) / rounds

    return best(poly_mul_naive), best(poly_mul_ntt)


def main() -> None:
    naive, fast = benchmark()
    print(f"schoolbook O(n^2):   {naive * 1e3:7.3f} ms")
    print(f"NTT O(n log n):      {fast * 1e3:7.3f} ms")
    print(f"speedup:             {naive / fast:7.1f}x")


if __name__ == "__main__":
    main()
