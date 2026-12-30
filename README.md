# Algorithms & Complexity — UAH (`algoritmia`)

**Algorithm design, empirical complexity analysis & post-quantum NTT** (*Algoritmia y Complejidad · Universidad de Alcalá, GII · 2025–26*) — combining a **dual-constraint 0/1 Knapsack + TSP Branch & Bound logistics engine** over the UAH campus graph with an educational **FIPS 203 NTT & Module-LWE lab** (`pqc_ntt_lab/`).

[![CI](https://github.com/Danix29/algoritmia/actions/workflows/ci.yml/badge.svg)](https://github.com/Danix29/algoritmia/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12_stdlib-3776AB?style=flat-square&logo=python&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-31_passing-0F766E?style=flat-square)
![PQC](https://img.shields.io/badge/FIPS_203-NTT_%26_Module--LWE-D97706?style=flat-square)
![UAH](https://img.shields.io/badge/UAH-GII_2025--26-085041?style=flat-square)
[![License: MIT](https://img.shields.io/badge/License-MIT-334155?style=flat-square)](LICENSE)

---

## Campus UAH topology & optimal route (`escenario_ruteo_complejo.json`)

Visualized directly from [`topologia_uah.json`](practica4-5-logistica/src/topologia_uah.json) (10 buildings, 13 weighted edges) and the real output of `main.py` — combining **Floyd-Warshall** shortest paths, **2D Dynamic Programming** cargo selection, **Branch & Bound TSP**, and **LIFO** van loading:

![Campus UAH Topology and Optimal Route with LIFO stack](docs/assets/uah-campus-route.png)

---

## Measured performance — all 6 scenarios + FIPS 203 NTT

![Branch and Bound pruning across 6 scenarios and FIPS 203 NTT speedup](docs/assets/dp-vs-greedy-pruning.png)

### Scenario comparison (Python 3.12, Linux x86_64)

| Scenario | Orders | Capacity (kg / m³) | DP Optimal (€) | Greedy (€) | DP Time | Unpruned Nodes | Pruned Nodes | Pruning | Optimal Tour |
|---|--:|--:|--:|--:|--:|--:|--:|--:|---|
| `escenario_basico.json` | 5 | 30 / 100 | 210 € | 210 € | 6.03 ms | 326 | 310 | **−4.9%** | `EPS→ENF→AMB→FAR→MED→HOS→EPS` |
| `escenario_capacidad_critica.json` | 9 | 15 / 50 | 330 € | 330 € | 2.85 ms | 986,410 | 275,657 | **−72.1%** | `EPS→ENF→MED→AMB→QUI→FAR→CIE→BOT→RES→HOS→EPS` |
| `escenario_generado.json` | 4 | 16 / 21 | 272 € | 272 € | 0.67 ms | 65 | 64 | **−1.5%** | `EPS→ENF→AMB→CIE→HOS→EPS` |
| `escenario_libre.json` | 7 | 40 / 150 | 485 € | 485 € | 17.79 ms | 13,700 | 9,138 | **−33.3%** | `EPS→ENF→MED→AMB→QUI→FAR→RES→HOS→EPS` |
| `escenario_poda.json` | 5 | 50 / 200 | 250 € | 250 € | 23.64 ms | 326 | 312 | **−4.3%** | `EPS→ENF→MED→FAR→CIE→AMB→EPS` |
| `escenario_ruteo_complejo.json` | 5 | 50 / 200 | 250 € | 250 € | 21.44 ms | 326 | 291 | **−10.7%** | `EPS→ENF→MED→FAR→QUI→AMB→EPS` |

> **Honest note on greedy vs DP:** in the 6 shipped JSON scenarios, the greedy ratio heuristic happens to match the exact DP optimum. The unit test [`test_pedido_trampa_rechazado`](practica4-5-logistica/src/tests/test_dp.py) covers an adversarial trap instance where greedy is strictly suboptimal and DP finds the true optimum.

---

## Real execution & test suite (31/31 passing)

![Real stdout capture of main.py and all unit test suites](docs/assets/cli-execution.png)

---

## Algorithm pipeline & complexity

```mermaid
flowchart LR
    DATA["JSON Scenario<br/>orders + campus graph"] --> DP["0/1 Knapsack (2D DP)<br/>weight × volume"]
    DP --> CMP["Greedy vs DP<br/>+ Quicksort ranking"]
    CMP --> FW["Floyd-Warshall<br/>all-pairs shortest paths"]
    FW --> BB["Branch &amp; Bound TSP<br/>distance + time + LIFO"]
    BB --> INC["Edge-cut recalculation<br/>+ Binary search C_min"]
```

| Module | Technique | Time Complexity | Space Complexity |
|---|---|---|---|
| `dp_seleccion.py` | 0/1 Knapsack with weight & volume constraints | $O(n \cdot W \cdot V)$ | $O(n \cdot W \cdot V)$ |
| `backtracking_ruta.py` | TSP Backtracking with Branch & Bound pruning | $O(k!)$ worst case (up to **−72.1%** nodes pruned) | $O(k)$ |
| `mejoras/floyd_warshall.py` | All-pairs shortest paths + path reconstruction | $O(\|V\|^3)$ | $O(\|V\|^2)$ |
| `mejoras/quicksort_pedidos.py` | Multi-criteria Divide & Conquer ranking | $O(n \log n)$ avg | $O(\log n)$ |
| `mejoras/busqueda_binaria.py` | Binary search for minimum capacity $C_{\min}$ per target | $O(\log W \cdot n \cdot W \cdot V)$ | $O(n \cdot W \cdot V)$ |
| `mejoras/comparador_voraz.py` | Greedy density heuristic baseline vs exact DP | $O(n \log n)$ | $O(n)$ |
| `pqc_ntt_lab/ntt.py` | Incomplete negacyclic NTT in $\mathbb{Z}_{3329}[X]/(X^{256}+1)$ | $O(n \log n)$ (**8.5×** faster in CPython 3.12) | $O(n)$ |

---

## Post-quantum lab — [`pqc_ntt_lab/`](pqc_ntt_lab/)

Self-contained Python module (standard library only) linking classic Divide & Conquer algorithmics to the byte sizes of **NIST FIPS 203 (ML-KEM)**:

- **`ntt.py`:** implements FIPS 203 Algorithms 9–12 (`ntt`, `ntt_inverse`, `multiply_ntts`, `base_case_multiply`) and compares against schoolbook $O(n^2)$ multiplication (`11.24 ms` vs `1.32 ms`, **65,536 → 3,584** modular multiplications).
- **`mlwe_toy.py`:** educational Module-LWE (`t = A·s + e` with CBD noise), verifying exact serialized lengths on real bytes: **ML-KEM-512** (`800 B` / `768 B`), **ML-KEM-768** (`1,184 B` / `1,088 B`), **ML-KEM-1024** (`1,568 B` / `1,568 B`).
- **Further reading:** [`pqc_ntt_lab/README.md`](pqc_ntt_lab/README.md) · [`pqc-notes` Note 03](https://github.com/Danix29/pqc-notes/blob/main/notes/03-lwe-and-module-lwe.md) · [`pq-tls-lab`](https://github.com/Danix29/pq-tls-lab) · [`mlkem-ct-lab`](https://github.com/Danix29/mlkem-ct-lab).

---

## Quick start

```bash
# Run interactive logistics optimizer
python3 practica4-5-logistica/src/main.py

# Run all 31 unit tests (same checks as CI)
python3 practica4-5-logistica/src/tests/test_dp.py
python3 practica4-5-logistica/src/tests/test_backtracking.py
python3 pqc_ntt_lab/test_ntt.py

# Standalone PQC NTT & Module-LWE demos
python3 pqc_ntt_lab/ntt.py
python3 pqc_ntt_lab/mlwe_toy.py
```

---

## Project structure

```text
algoritmia/
├── .github/workflows/ci.yml
├── docs/assets/                   # Visuals generated from real runs
├── practica4-5-logistica/
│   ├── Informe_Practica_AyC.pdf   # Submitted report
│   └── src/
│       ├── main.py                # Full pipeline runner
│       ├── dp_seleccion.py        # 2D 0/1 Knapsack DP
│       ├── backtracking_ruta.py   # Branch & Bound TSP + LIFO penalty
│       ├── Grafo.py               # Graph model
│       ├── topologia_uah.json     # Real UAH campus graph (10 nodes, 13 edges)
│       ├── data/escenarios/       # 6 JSON benchmark scenarios
│       ├── mejoras/               # Floyd-Warshall, Quicksort, Binary search, Greedy
│       ├── utils/                 # Scenario generator & ASCII visualizer
│       └── tests/                 # test_dp.py (6) & test_backtracking.py (7)
└── pqc_ntt_lab/                   # FIPS 203 NTT & educational Module-LWE (18 tests)
```

---

<sub>Algoritmia y Complejidad · Grado en Ingeniería Informática · Universidad de Alcalá (2025–26) · [MIT License](LICENSE)</sub>
