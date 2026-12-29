"""Unit tests for the pqc_ntt_lab module (standard library only)."""
import random
import sys
import unittest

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


if __name__ == "__main__":
    program = unittest.main(verbosity=2, exit=False)
    # Informative only: timings vary between machines, so they are never asserted.
    ntt.main()
    sys.exit(not program.result.wasSuccessful())
