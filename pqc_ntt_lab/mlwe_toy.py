"""Toy Module-LWE public-key encryption. EDUCATIONAL ONLY, NOT FOR PRODUCTION.

It shows t = A*s + e (mod q), CBD noise and coefficient compression, and it
serializes objects with the same byte lengths as ML-KEM. It is NOT ML-KEM:

* t, s and A stay in the coefficient domain, so keys do not interoperate
  with FIPS 203;
* there is no Fujisaki-Okamoto transform, so it is only a CPA-style toy that
  falls to chosen-ciphertext attacks;
* nothing runs in constant time.

For real use pick a vetted ML-KEM implementation.
"""
from __future__ import annotations

import hashlib
import secrets
from collections.abc import Sequence
from dataclasses import dataclass

from ntt import N, Q, poly_mul_ntt

Poly = list[int]


@dataclass(frozen=True)
class Params:
    k: int
    eta1: int
    eta2: int
    du: int
    dv: int


# FIPS 203, Table 2.
PARAMS = {
    512: Params(k=2, eta1=3, eta2=2, du=10, dv=4),
    768: Params(k=3, eta1=2, eta2=2, du=10, dv=4),
    1024: Params(k=4, eta1=2, eta2=2, du=11, dv=5),
}


def public_key_size(p: Params) -> int:
    """k polynomials of t at 12 bits per coefficient, plus the 32-byte seed rho."""
    return 384 * p.k + 32


def ciphertext_size(p: Params) -> int:
    """u at du bits per coefficient (k polynomials) plus v at dv bits."""
    return 32 * (p.du * p.k + p.dv)


def centered(x: int) -> int:
    """Representative of x mod q in [-(q-1)/2, (q-1)/2]."""
    x %= Q
    return x - Q if x > Q // 2 else x


def compress(d: int, x: int) -> int:
    """round(2^d / q * x) mod 2^d, in integer arithmetic."""
    return (((x << d) + Q // 2) // Q) % (1 << d)


def decompress(d: int, y: int) -> int:
    """round(q / 2^d * y), in integer arithmetic."""
    return (y * Q + (1 << (d - 1))) >> d


def byte_encode(d: int, poly: Sequence[int]) -> bytes:
    """Pack 256 d-bit coefficients into 32*d bytes, little-endian."""
    packed = 0
    for i, c in enumerate(poly):
        packed |= c << (d * i)
    return packed.to_bytes(32 * d, "little")


def byte_decode(d: int, data: bytes) -> Poly:
    packed = int.from_bytes(data, "little")
    mask = (1 << d) - 1
    return [(packed >> (d * i)) & mask for i in range(N)]


def sample_uniform(seed: bytes) -> Poly:
    """Rejection-sample a uniform polynomial from SHAKE128(seed)."""
    length = 672
    while True:
        # A longer SHAKE digest extends the shorter one, so retrying is consistent.
        stream = hashlib.shake_128(seed).digest(length)
        coeffs: Poly = []
        for i in range(0, length - 2, 3):
            b0, b1, b2 = stream[i : i + 3]
            for value in (b0 + 256 * (b1 % 16), b1 // 16 + 16 * b2):
                if value < Q and len(coeffs) < N:
                    coeffs.append(value)
        if len(coeffs) == N:
            return coeffs
        length += 168


def expand_matrix(rho: bytes, k: int) -> list[list[Poly]]:
    """Public k x k matrix A, fully determined by the 32-byte seed rho."""
    return [[sample_uniform(rho + bytes((j, i))) for j in range(k)] for i in range(k)]


def sample_cbd(eta: int, seed: bytes, nonce: int) -> Poly:
    """Centered binomial noise: each coefficient is a difference of eta-bit sums."""
    stream = hashlib.shake_256(seed + bytes((nonce,))).digest(64 * eta)
    bits = int.from_bytes(stream, "little")
    mask = (1 << eta) - 1
    coeffs = []
    for i in range(N):
        chunk = bits >> (2 * eta * i)
        x = bin(chunk & mask).count("1")
        y = bin((chunk >> eta) & mask).count("1")
        coeffs.append((x - y) % Q)
    return coeffs


def _add(*polys: Sequence[int]) -> Poly:
    return [sum(column) % Q for column in zip(*polys)]


def _inner_product(a: Sequence[Poly], b: Sequence[Poly]) -> Poly:
    return _add(*(poly_mul_ntt(x, y) for x, y in zip(a, b)))


def _require_length(name: str, data: bytes, length: int) -> None:
    if len(data) != length:
        raise ValueError(f"{name} must be {length} bytes, got {len(data)}")


def _decode_vector(d: int, data: bytes, k: int) -> list[Poly]:
    size = 32 * d
    return [byte_decode(d, data[size * i : size * (i + 1)]) for i in range(k)]


def keygen(p: Params, seed: bytes | None = None) -> tuple[bytes, bytes]:
    """Return (ek, dk). A fixed seed is only meant for tests and demos."""
    seed = secrets.token_bytes(32) if seed is None else seed
    _require_length("seed", seed, 32)
    expanded = hashlib.sha3_512(seed + bytes((p.k,))).digest()
    rho, sigma = expanded[:32], expanded[32:]

    matrix = expand_matrix(rho, p.k)
    s = [sample_cbd(p.eta1, sigma, n) for n in range(p.k)]
    e = [sample_cbd(p.eta1, sigma, p.k + n) for n in range(p.k)]
    t = [_add(_inner_product(row, s), noise) for row, noise in zip(matrix, e)]

    ek = b"".join(byte_encode(12, poly) for poly in t) + rho
    dk = b"".join(byte_encode(12, poly) for poly in s)
    return ek, dk


def encrypt(p: Params, ek: bytes, message: bytes, coins: bytes | None = None) -> bytes:
    """Encrypt a 32-byte message. Fixed coins are only meant for tests and demos."""
    coins = secrets.token_bytes(32) if coins is None else coins
    _require_length("public key", ek, public_key_size(p))
    _require_length("message", message, 32)
    _require_length("coins", coins, 32)

    t = _decode_vector(12, ek, p.k)
    if any(c >= Q for poly in t for c in poly):
        raise ValueError("public key holds a coefficient outside Z_q")
    matrix = expand_matrix(ek[-32:], p.k)

    r = [sample_cbd(p.eta1, coins, n) for n in range(p.k)]
    e1 = [sample_cbd(p.eta2, coins, p.k + n) for n in range(p.k)]
    e2 = sample_cbd(p.eta2, coins, 2 * p.k)

    transposed = zip(*matrix)
    u = [_add(_inner_product(column, r), noise) for column, noise in zip(transposed, e1)]
    # Each message bit becomes 0 or about q/2, far enough apart to survive the noise.
    encoded = [decompress(1, bit) for bit in byte_decode(1, message)]
    v = _add(_inner_product(t, r), e2, encoded)

    c1 = b"".join(byte_encode(p.du, [compress(p.du, c) for c in poly]) for poly in u)
    c2 = byte_encode(p.dv, [compress(p.dv, c) for c in v])
    return c1 + c2


def decrypt(p: Params, dk: bytes, ciphertext: bytes) -> bytes:
    """Recover the message from v - s^T u, rounding away the accumulated noise."""
    _require_length("private key", dk, 384 * p.k)
    _require_length("ciphertext", ciphertext, ciphertext_size(p))

    split = 32 * p.du * p.k
    u = [
        [decompress(p.du, c) for c in poly]
        for poly in _decode_vector(p.du, ciphertext[:split], p.k)
    ]
    v = [decompress(p.dv, c) for c in byte_decode(p.dv, ciphertext[split:])]
    s = _decode_vector(12, dk, p.k)

    noisy = [(a - b) % Q for a, b in zip(v, _inner_product(s, u))]
    return byte_encode(1, [compress(1, c) for c in noisy])


def main() -> None:
    print("Toy Module-LWE - EDUCATIONAL ONLY, NOT FOR PRODUCTION\n")
    for level, p in PARAMS.items():
        ek, dk = keygen(p)
        message = secrets.token_bytes(32)
        ct = encrypt(p, ek, message)
        ok = decrypt(p, dk, ct) == message
        print(
            f"ML-KEM-{level:<4} shape (k={p.k}, du={p.du}, dv={p.dv}): "
            f"ek={len(ek):,} B  ct={len(ct):,} B  decrypt={'ok' if ok else 'FAILED'}"
        )


if __name__ == "__main__":
    main()
