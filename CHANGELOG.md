# Changelog

All notable changes to **PaniSense** will be documented in this file.

## [0.5.0] - 2026-12-26
### Added
- Flask web application (`src/app.py`, `src/forecast.py`, `web/`) and data restoration script, developed with AI assistance.
- Experimental dry-soil warning based on training-period percentiles.
- Input ablation and unseen-sensor experiments (`src/experiments.py`).
- Application tests (`tests/test_app.py`).

## [0.4.0] - 2026-12-04
### Added
- LSTM sequence forecasting experiments (`lstm_experiments.ipynb`) using causal 24-hour (96-step) windows across `1h`, `6h`, `24h`, and `48h` horizons for `30cm` and `60cm` ports under Setting A and Setting B.
- Saved LSTM test and validation metrics to `outputs/metrics/lstm_results.csv`.

## [0.3.0] - 2026-12-02
### Added
- Feed-Forward Neural Network (`MLPRegressor` with train-fitted `StandardScaler` and validation selection) in `src/train_fnn.py`, saving metrics to `outputs/metrics/fnn_results.csv`.

## [0.2.0] - 2026-12-02
### Added
- Locked chronological split configuration (`SETTING_A_SPLITS`, `SETTING_B_SPLITS`), lookback window, forecast horizons (`1h`, `6h`, `24h`, `48h`), and depth groupings (`30cm`, `60cm`) in `src/config.py`.
- Causal, gap-aware feature & sample builder (`src/features.py`) preventing future leakage and cross-gap windows.
- Baseline evaluation pipeline (`src/baselines.py`) implementing Persistence and Random Forest across Setting A and Setting B, saving metrics to `outputs/metrics/baselines_results.csv`.

## [0.1.0] - 2026-12-02
### Added
- Initial project directory layout (`src/`, `notebooks/`, `data/`, `outputs/`), `.gitignore`, and `requirements.txt`.
- Raw dataset inspection script (`src/inspect_data.py`) and initial schema report (`outputs/inspect_report.txt`).
- Dataset quality and timestamp audit script (`src/audit_dataset.py`) and report (`outputs/audit_report.txt`).
- Clean 15-minute master dataset builder (`src/build_dataset.py`) producing `data/processed/master_15min.csv` with contiguous soil-moisture blocks and Setting A / Setting B overlap flags.
- Timeline and seasonal distribution explorer (`src/explore_splits.py`).