# Changelog

All notable changes to **PaniSense** will be documented in this file.

## [0.1.0] - 2026-12-02
### Added
- Initial project directory layout (`src/`, `notebooks/`, `data/`, `outputs/`), `.gitignore`, and `requirements.txt`.
- Raw dataset inspection script (`src/inspect_data.py`) and initial schema report (`outputs/inspect_report.txt`).
- Dataset quality and timestamp audit script (`src/audit_dataset.py`) and report (`outputs/audit_report.txt`).
- Clean 15-minute master dataset builder (`src/build_dataset.py`) producing `data/processed/master_15min.csv` with contiguous soil-moisture blocks and Setting A / Setting B overlap flags.
- Timeline and seasonal distribution explorer (`src/explore_splits.py`).