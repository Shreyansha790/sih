# E2E Test Infra: Sovereign AI Workbench Phase 3

## Test Philosophy
- Opaque-box, requirement-driven, 100% air-gapped offline test verification.
- Zero external socket egress enforced by active `SovereigntySocketInterceptor`.
- Quantitative precision gating for industrial search and zero regression on existing 142-test baseline.

## Feature Inventory & Test Coverage
| # | Feature | Source (Requirement) | Tier 1 (Unit) | Tier 2 (Boundary) | Tier 3 (Integration) | Tier 4 (E2E & Stress) |
|---|---------|----------------------|:-------------:|:-----------------:|:--------------------:|:---------------------:|
| 18 | Industrial P&ID Drawing Intelligence | ORIGINAL_REQUEST §R1 | 5 | 5 | ✓ | ✓ |
| 19 | Advanced Hierarchical SOP Engine & Tag Normalizer | ORIGINAL_REQUEST §R2 | 5 | 5 | ✓ | ✓ |
| 20 | Golden Datasets & Quantitative Stress Harness | ORIGINAL_REQUEST §R3 | 5 | 5 | ✓ | ✓ (P@3 >= 95%, MRR >= 0.90) |

## Golden Demonstration Datasets
1. **Dataset A (High-Noise Scanned NDT Report)**: 12-point Ultrasonic Thickness grid, Magnetic Particle (MT) weld seam crack indication (`W-01-SH1`, 4.2mm HAZ defect), Radiographic (RT) weld defect log (`W-01-A` LOP), OCR confusion noise.
2. **Dataset B (Complex P&ID Diagram)**: Crude Distillation Unit (`UNIT-10`) with 8 equipment entities (`F-101`, `C-101`, `E-101A/B`, `V-102`, `P-101A/B`, `K-101A`), 7 process lines, 4 ISA-5.1 control loops (`LOOP-101` Flow, `LOOP-201` Pressure, `LOOP-102` Level, `LOOP-301` Temperature), 2 ESD safety interlocks (`ESD-XV-204`, `PSV-301`), and normalized coordinate bounding boxes $[0..1000]$.
3. **Dataset C (Multi-Page OISD / ASME Standard)**: OISD-118 Table 1.1 safety separation distance matrix, Clause 1.4 fire water protection, ASME B31.3 Clause 304.1.2 straight pipe wall thickness formula, Table 2.1 allowable stresses, and Table 2.2 weld imperfection limits.

## Quantitative Benchmark Thresholds
- **Top-3 Precision ($P@3$)**: $\ge 95.0\%$ across 30 golden industrial queries.
- **Mean Reciprocal Rank ($MRR@10$)**: $\ge 0.90$.
- **Test Pass Rate**: 100% (0 failures, 0 errors across 142 existing tests + all new Phase 3 tests).
- **Network Egress**: 0 outbound external socket connection attempts.
