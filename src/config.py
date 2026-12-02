from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_RAW_DIR = BASE_DIR / "data" / "raw"
DATA_PROCESSED_DIR = BASE_DIR / "data" / "processed"
OUTPUTS_DIR = BASE_DIR / "outputs"

# 15-minute intervals: 1h=4, 6h=24, 24h=96, 48h=192
INTERVAL_MINUTES = 15
HORIZON_STEPS = {
    "1h": 4,
    "6h": 24,
    "24h": 96,
    "48h": 192,
}

DEPTH_30CM_PORTS = [1, 3, 5]
DEPTH_60CM_PORTS = [2, 4, 6]