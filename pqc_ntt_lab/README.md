# pqc_ntt_lab: NTT and Module-LWE, from algorithmics to ML-KEM

Self-contained module, Python standard library only. It links the classic
divide-and-conquer idea behind the NTT with the byte sizes of ML-KEM.

> [!WARNING]
> **Educational code, not for production.** Nothing here is constant-time, and
> `mlwe_toy.py` is not ML-KEM: no interoperability and no Fujisaki-Okamoto
> transform, so it falls to chosen-ciphertext attacks.

```bash
python3 pqc_ntt_lab/test_ntt.py   # 18 tests + timing
python3 pqc_ntt_lab/ntt.py        # O(n^2) vs O(n log n)
python3 pqc_ntt_lab/mlwe_toy.py   # keygen / encrypt / decrypt and sizes
```

On Windows use `python` instead of `python3`.

## `ntt.py`: arithmetic in Z_3329[X]/(X^256 + 1)

| Function | FIPS 203 | Cost |
|---|---|---|
| `ntt` | Algorithm 9 | O(n log n) |
| `ntt_inverse` | Algorithm 10 | O(n log n) |
| `multiply_ntts` | Algorithm 11 | O(n) |
| `base_case_multiply` | Algorithm 12 | O(1) |
| `poly_mul_naive` | schoolbook reference | O(n^2) |

`q - 1 = 3328` is divisible by 256 but not by 512, so the NTT is *incomplete*:
it stops at 128 quadratic factors, which is why `BaseCaseMultiply` exists.

### Measured speedup

| Path | Multiplications mod q | Time per product |
|---|--:|--:|
| Schoolbook | 65,536 | 5.6-6.6 ms |
| 2 NTT + `MultiplyNTTs` + inverse NTT | 3,584 | 0.60-0.69 ms |

Roughly **9x** faster (8.8-9.6x across runs; CPython 3.11, Windows 11, Intel Family 6 Model 183; best
of 5). It is below the 18x ratio of multiplications because additions,
reductions and interpreter overhead also count. Numbers vary by machine.

## `mlwe_toy.py`: where 1,184 B and 1,088 B come from

```mermaid
flowchart LR
    KG["keygen<br/>t = A·s + e"] -->|"ek = t ‖ ρ"| ENC["encrypt<br/>u = Aᵀr + e₁<br/>v = tᵀr + e₂ + ⌈q/2⌋·m"]
    ENC -->|"c = Compress(u) ‖ Compress(v)"| DEC["decrypt<br/>m = Compress₁(v − sᵀu)"]
```

For the ML-KEM-768 shape (`k=3, du=10, dv=4`):

- public key: `3 * 256 * 12 / 8 + 32 (seed ρ)` = **1,184 B**
- ciphertext: `32 * (10 * 3 + 4)` = **1,088 B**

The tests check the lengths of the serialized objects, not only the formulas.
The private key here is just `s` (1,152 B); ML-KEM's 2,400 B decapsulation key
also stores what the Fujisaki-Okamoto transform needs.

## Further reading

- [pqc-notes, Note 03: From LWE to Module-LWE](https://github.com/Danix29/pqc-notes/blob/main/notes/03-lwe-and-module-lwe.md): the derivation of these sizes.
- [pq-tls-lab](https://github.com/Danix29/pq-tls-lab): the same 1,184 B / 1,088 B measured in TLS 1.3 handshakes.
- [mlkem-ct-lab](https://github.com/Danix29/mlkem-ct-lab): a constant-time FIPS 203 implementation in Rust.
- [NIST FIPS 203](https://csrc.nist.gov/pubs/fips/203/final).
