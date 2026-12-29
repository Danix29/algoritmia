"""Unit tests for the pqc_ntt_lab module (standard library only)."""
import random
import sys
import unittest

import mlwe_toy
import ntt

N, Q = ntt.N, ntt.Q


def random_poly(rng: random.Random) -> list[int]:
    return [rng.randrange(Q) for _ in range(N)]


def bit_rev7(i: int) -> int:
    return int(f"{i:07b}"[::-1], 2)


class NTTTests(unittest.TestCase):
    def setUp(self) -> None:
        self.rng = random.Random(203)

    def test_parameters_match_fips_203(self) -> None:
        self.assertEqual((N, Q, ntt.ZETA), (256, 3329, 17))
        self.assertEqual(pow(ntt.ZETA, 128, Q), Q - 1)

    def test_inverse_of_ntt_is_identity(self) -> None:
        for _ in range(100):
            f = random_poly(self.rng)
            self.assertEqual(ntt.ntt_inverse(ntt.ntt(f)), f)

    def test_ntt_output_matches_definition(self) -> None:
        # Pair i must be f mod (X^2 - gamma_i), gamma_i = zeta^(2*BitRev7(i)+1).
        f = random_poly(self.rng)
        f_hat = ntt.ntt(f)
        for i in range(128):
            gamma = pow(17, 2 * bit_rev7(i) + 1, Q)
            even = sum(f[2 * j] * pow(gamma, j, Q) for j in range(128)) % Q
            odd = sum(f[2 * j + 1] * pow(gamma, j, Q) for j in range(128)) % Q
            self.assertEqual((f_hat[2 * i], f_hat[2 * i + 1]), (even, odd))

    def test_base_case_multiply(self) -> None:
        # (1 + 2X)(3 + 4X) mod (X^2 - 5) = 43 + 10X
        self.assertEqual(ntt.base_case_multiply(1, 2, 3, 4, 5), (43, 10))

    def test_naive_multiplication_is_negacyclic(self) -> None:
        x = [0, 1] + [0] * 254
        x255 = [0] * 255 + [1]
        self.assertEqual(ntt.poly_mul_naive(x, x255), [Q - 1] + [0] * 255)

    def test_ntt_multiplication_equals_naive_on_100_random_pairs(self) -> None:
        for _ in range(100):
            f, g = random_poly(self.rng), random_poly(self.rng)
            self.assertEqual(ntt.poly_mul_ntt(f, g), ntt.poly_mul_naive(f, g))

    def test_multiplication_edge_cases(self) -> None:
        zero, one = [0] * N, [1] + [0] * (N - 1)
        top = [Q - 1] * N
        f = random_poly(self.rng)
        for a, b in ((zero, f), (one, f), (top, top)):
            self.assertEqual(ntt.poly_mul_ntt(a, b), ntt.poly_mul_naive(a, b))

    def test_coefficients_are_reduced_and_inputs_untouched(self) -> None:
        f = [-1] * N
        self.assertEqual(ntt.ntt_inverse(ntt.ntt(f)), [Q - 1] * N)
        self.assertEqual(f, [-1] * N)

    def test_rejects_wrong_length(self) -> None:
        good, bad = [0] * N, [0] * (N - 1)
        for call in (
            lambda: ntt.ntt(bad),
            lambda: ntt.ntt_inverse(bad),
            lambda: ntt.poly_mul_naive(good, bad),
            lambda: ntt.poly_mul_ntt(bad, good),
            lambda: ntt.multiply_ntts(good, bad),
        ):
            with self.assertRaises(ValueError):
                call()


class ToyMLWETests(unittest.TestCase):
    def setUp(self) -> None:
        self.rng = random.Random(768)

    def random_bytes(self, n: int = 32) -> bytes:
        return self.rng.randbytes(n)

    def test_fips_203_size_formulas(self) -> None:
        expected = {512: (800, 768), 768: (1184, 1088), 1024: (1568, 1568)}
        for level, (ek_len, ct_len) in expected.items():
            p = mlwe_toy.PARAMS[level]
            self.assertEqual(mlwe_toy.public_key_size(p), ek_len)
            self.assertEqual(mlwe_toy.ciphertext_size(p), ct_len)

    def test_serialized_objects_have_fips_203_lengths(self) -> None:
        for p in mlwe_toy.PARAMS.values():
            ek, dk = mlwe_toy.keygen(p, self.random_bytes())
            ct = mlwe_toy.encrypt(p, ek, self.random_bytes(), self.random_bytes())
            self.assertEqual(len(ek), mlwe_toy.public_key_size(p))
            self.assertEqual(len(ct), mlwe_toy.ciphertext_size(p))
            self.assertEqual(len(dk), 384 * p.k)

    def test_public_key_is_a_times_s_plus_small_error(self) -> None:
        p = mlwe_toy.PARAMS[768]
        ek, dk = mlwe_toy.keygen(p, self.random_bytes())
        t = [mlwe_toy.byte_decode(12, ek[384 * i:384 * (i + 1)]) for i in range(p.k)]
        s = [mlwe_toy.byte_decode(12, dk[384 * i:384 * (i + 1)]) for i in range(p.k)]
        matrix = mlwe_toy.expand_matrix(ek[-32:], p.k)
        for i in range(p.k):
            a_s = [0] * N
            for j in range(p.k):
                a_s = [(x + y) % Q for x, y in zip(a_s, ntt.poly_mul_naive(matrix[i][j], s[j]))]
            error = [mlwe_toy.centered(x - y) for x, y in zip(t[i], a_s)]
            self.assertLessEqual(max(map(abs, error)), p.eta1)

    def test_decrypt_recovers_message(self) -> None:
        for p in mlwe_toy.PARAMS.values():
            for _ in range(15):
                ek, dk = mlwe_toy.keygen(p, self.random_bytes())
                message = self.random_bytes()
                ct = mlwe_toy.encrypt(p, ek, message, self.random_bytes())
                self.assertEqual(mlwe_toy.decrypt(p, dk, ct), message)

    def test_fresh_randomness_by_default(self) -> None:
        p = mlwe_toy.PARAMS[768]
        ek, dk = mlwe_toy.keygen(p)
        self.assertNotEqual(ek, mlwe_toy.keygen(p)[0])
        message = bytes(32)
        first = mlwe_toy.encrypt(p, ek, message)
        self.assertNotEqual(first, mlwe_toy.encrypt(p, ek, message))
        self.assertEqual(mlwe_toy.decrypt(p, dk, first), message)

    def test_cbd_is_bounded_and_deterministic(self) -> None:
        for eta in (2, 3):
            seed = self.random_bytes()
            poly = mlwe_toy.sample_cbd(eta, seed, 0)
            self.assertEqual(poly, mlwe_toy.sample_cbd(eta, seed, 0))
            self.assertNotEqual(poly, mlwe_toy.sample_cbd(eta, seed, 1))
            self.assertLessEqual(max(abs(mlwe_toy.centered(c)) for c in poly), eta)

    def test_byte_encoding_round_trip(self) -> None:
        for d in (1, 4, 5, 10, 11, 12):
            limit = Q if d == 12 else 1 << d
            poly = [self.rng.randrange(limit) for _ in range(N)]
            data = mlwe_toy.byte_encode(d, poly)
            self.assertEqual(len(data), 32 * d)
            self.assertEqual(mlwe_toy.byte_decode(d, data), poly)

    def test_compression_error_is_bounded(self) -> None:
        for d in (1, 4, 5, 10, 11):
            bound = (Q + (1 << d)) // (1 << (d + 1))  # round(q / 2^(d+1))
            for x in range(Q):
                y = mlwe_toy.compress(d, x)
                self.assertLess(y, 1 << d)
                error = mlwe_toy.centered(mlwe_toy.decompress(d, y) - x)
                self.assertLessEqual(abs(error), bound)

    def test_rejects_malformed_input(self) -> None:
        p = mlwe_toy.PARAMS[768]
        ek, dk = mlwe_toy.keygen(p, bytes(32))
        ct = mlwe_toy.encrypt(p, ek, bytes(32), bytes(32))
        out_of_range_ek = b"\xff" * (len(ek) - 32) + ek[-32:]
        for call in (
            lambda: mlwe_toy.keygen(p, b"short"),
            lambda: mlwe_toy.encrypt(p, ek[:-1], bytes(32)),
            lambda: mlwe_toy.encrypt(p, out_of_range_ek, bytes(32)),
            lambda: mlwe_toy.encrypt(p, ek, bytes(31)),
            lambda: mlwe_toy.encrypt(p, ek, bytes(32), b"short"),
            lambda: mlwe_toy.decrypt(p, dk[:-1], ct),
            lambda: mlwe_toy.decrypt(p, dk, ct[:-1]),
        ):
            with self.assertRaises(ValueError):
                call()


if __name__ == "__main__":
    program = unittest.main(verbosity=2, exit=False)
    # Informative only: timings vary between machines, so they are never asserted.
    ntt.main()
    sys.exit(not program.result.wasSuccessful())
