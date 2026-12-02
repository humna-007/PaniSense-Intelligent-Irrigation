from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_RAW_DIR = BASE_DIR / "data" / "raw"
DATA_PROCESSED_DIR = BASE_DIR / "data" / "processed"
OUTPUTS_DIR = BASE_DIR / "outputs"
METRICS_DIR = OUTPUTS_DIR / "metrics"
FIGURES_DIR = OUTPUTS_DIR / "figures"

INTERVAL_MINUTES = 15
LOOKBACK_STEPS = 96  # 24 hours history (96 * 15 min)

HORIZON_STEPS = {
    "1h": 4,
    "6h": 24,
    "24h": 96,
    "48h": 192,
}

DEPTH_PORTS = {
    "30cm": ["Port1", "Port3", "Port5"],
    "60cm": ["Port2", "Port4", "Port6"],
}
ALL_PORTS = ["Port1", "Port2", "Port3", "Port4", "Port5", "Port6"]

# Chronological splits (strictly no future leakage)
# Setting A covers 2021-06-30 to 2023-02-28
SETTING_A_SPLITS = {
    "train_end": "2022-06-30 23:45:00",
    "val_end": "2022-09-30 23:45:00",
}

# Setting B starts 2022-04-07 (irrigation records start)
# Train: Apr-Jul 2022, Val: Aug-Sep 2022 (peak irrigation), Test: Oct 2022-Feb 2023
SETTING_B_SPLITS = {
    "train_end": "2022-07-31 23:45:00",
    "val_end": "2022-09-30 23:45:00",
}