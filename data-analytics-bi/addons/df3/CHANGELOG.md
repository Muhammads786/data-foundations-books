# Changelog — `DF3-ADDON` (`bi_ref.store_monthly_targets`)

## 1.0.1 (2026-12-12)
- Added `--verify-curated` / `reconcile_against_curated()` to `addons/df3/generate_targets.py` confirming `0` differences across all `299` store-months against `curated.daily_sales`.
- Frozen target data files (`store_monthly_targets.csv` SHA256 `33cb97ea988b1f43ea3743e4018038fdcc706c84d38f00e427aa84a02a0fb531` and `store_monthly_targets.parquet` SHA256 `db2247ad79ce55552b29769af48f9bba2d5efc6c0dd36e52b5f8578c06339ccc`) remain byte-for-byte identical to `1.0.0`.

## 1.0.0 (2026-12-11)
- Initial frozen release: 227 store-month targets across FY25 and H1 FY26 (`seed 2026`, `+15%` non-circular uplift on H2 FY24 run-rate × seasonal index × seeded noise clipped to `[0.90, 1.12]`).
