import numpy as np
import pandas as pd
from config import LOOKBACK_STEPS


def persistence(current):
    """Carry the observed soil water content forward at any horizon."""
    return current


def build_tabular_samples(
    df: pd.DataFrame,
    port: str,
    horizon_steps: int,
    include_irrigation: bool = False,
) -> pd.DataFrame:
    """
    Build strictly causal (no-future-leakage) tabular features at time t
    to predict soil water content at t + horizon_steps.
    """
    work = df.copy()

    # Ensure causal rolling sums (past window ending at t, inclusive)
    rain = work["rain_15min"]
    work["rain_sum_1h"] = rain.rolling(4, min_periods=4).sum()
    work["rain_sum_6h"] = rain.rolling(24, min_periods=24).sum()
    work["rain_sum_24h"] = rain.rolling(96, min_periods=96).sum()

    if include_irrigation:
        irr = work["irrigation_flow_ls"]
        work["irr_sum_1h"] = irr.rolling(4, min_periods=4).sum()
        work["irr_sum_6h"] = irr.rolling(24, min_periods=24).sum()
        work["irr_sum_24h"] = irr.rolling(96, min_periods=96).sum()

    # Soil moisture causal lags (all <= t)
    y = work[port]
    feat = pd.DataFrame(index=work.index)
    feat["y_t"] = y
    for lag_name, lag_steps in [("1h", 4), ("3h", 12), ("6h", 24), ("12h", 48), ("24h", 95)]:
        feat[f"y_lag_{lag_name}"] = y.shift(lag_steps)

    feat["dy_1h"] = feat["y_t"] - feat["y_lag_1h"]
    feat["dy_6h"] = feat["y_t"] - feat["y_lag_6h"]
    feat["dy_24h"] = feat["y_t"] - feat["y_lag_24h"]

    # Diurnal cycle (known at time t)
    hour_float = work.index.hour + work.index.minute / 60.0
    feat["hour_sin"] = np.sin(2 * np.pi * hour_float / 24.0)
    feat["hour_cos"] = np.cos(2 * np.pi * hour_float / 24.0)

    feat["rain_sum_1h"] = work["rain_sum_1h"]
    feat["rain_sum_6h"] = work["rain_sum_6h"]
    feat["rain_sum_24h"] = work["rain_sum_24h"]

    if include_irrigation:
        feat["irr_sum_1h"] = work["irr_sum_1h"]
        feat["irr_sum_6h"] = work["irr_sum_6h"]
        feat["irr_sum_24h"] = work["irr_sum_24h"]

    # Target at t + horizon_steps
    feat["target"] = y.shift(-horizon_steps)

    # Contiguity check: entire [t - LOOKBACK_STEPS + 1 .. t + horizon_steps] must stay inside the SAME valid SWC block
    block_start = work["swc_block_id"].shift(LOOKBACK_STEPS - 1)
    block_now = work["swc_block_id"]
    block_future = work["swc_block_id"].shift(-horizon_steps)

    same_block = (
        (block_now > 0)
        & (block_start == block_now)
        & (block_future == block_now)
    )

    if include_irrigation:
        irr_valid_window = (
            work["irrigation_flow_ls"]
            .rolling(LOOKBACK_STEPS, min_periods=LOOKBACK_STEPS)
            .count()
            == LOOKBACK_STEPS
        )
        same_block = same_block & irr_valid_window

    valid = feat[same_block].dropna().copy()
    return valid
