"""Bridge between PaniSense's experiment runners and the local web application."""
import argparse
from functools import lru_cache
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

import joblib
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from baselines import run_setting
from config import (ALL_PORTS, DATA_PROCESSED_DIR, HORIZON_STEPS, INTERVAL_MINUTES,
                    LOOKBACK_STEPS, OUTPUTS_DIR, SETTING_A_SPLITS, SETTING_B_SPLITS)
from features import build_tabular_samples, persistence
from train_fnn import run_fnn_setting

MASTER = DATA_PROCESSED_DIR / "master_15min.csv"
STEP = pd.Timedelta(minutes=INTERVAL_MINUTES)
SETTINGS = {"A": ("Setting_A_Rain", SETTING_A_SPLITS),
            "B": ("Setting_B_Rain_Irr", SETTING_B_SPLITS)}
MODELS = ("RandomForest", "FNN", "LSTM", "Persistence")
RAIN = "rain_15min"
FLOW = "irrigation_flow_ls"


@lru_cache
def dataset():
    frame = pd.read_csv(MASTER, parse_dates=["timestamp"], index_col="timestamp")
    required = [*ALL_PORTS, RAIN, FLOW, "swc_block_id"]
    if not set(required).issubset(frame) or not isinstance(frame.index, pd.DatetimeIndex):
        raise ValueError("Invalid master dataset. Rebuild with src/build_dataset.py.")
    if not (frame.index.to_series().diff().iloc[1:] == STEP).all():
        raise ValueError("The master dataset needs a regular 15-minute index.")
    return frame


@lru_cache
def origins(setting):
    """Allow only complete historical windows after validation."""
    frame = dataset()
    columns = [*ALL_PORTS, RAIN] + ([FLOW] if setting == "B" else [])
    valid = np.isfinite(frame[columns]).all(axis=1) & (frame.swc_block_id > 0)
    complete = valid.rolling(LOOKBACK_STEPS).sum() == LOOKBACK_STEPS
    after_validation = frame.index > pd.Timestamp(SETTINGS[setting][1]["val_end"])
    return frame.index[complete & after_validation]


def window_at(setting, timestamp):
    times = origins(setting)
    if not len(times):
        raise ValueError("No complete test windows in this setting.")
    end = times[-1] if timestamp is None else pd.Timestamp(timestamp)
    if end not in times:
        raise ValueError("Choose a complete 24-hour window after the validation split.")
    return dataset().loc[end - (LOOKBACK_STEPS - 1) * STEP:end].copy()


@lru_cache
def cache_folder():
    # Invalidate locally trained models when data, training code or dependencies change.
    digest = sha256(MASTER.read_bytes())
    for name in ("config", "features", "train_lstm", "train_fnn", "baselines", "forecast"):
        digest.update(Path(__file__).with_name(name + ".py").read_bytes())
    for package in ("numpy", "pandas", "torch", "scikit-learn", "joblib"):
        digest.update(version(package).encode())
    return OUTPUTS_DIR / "models" / digest.hexdigest()[:16]


def artifact(model, setting, port):
    return cache_folder() / f"{model}-{setting}-{port}.joblib"


def ready(model, setting, port):
    return model == "Persistence" or artifact(model, setting, port).is_file()


def train(model, setting, port, progress=None):
    if ready(model, setting, port):
        return
    runner = {"RandomForest": run_setting, "FNN": run_fnn_setting}.get(model)
    if model == "LSTM":
        import torch
        from train_lstm import run_lstm_setting
        torch.set_num_threads(min(torch.get_num_threads(), 4))
        runner = run_lstm_setting

    fitted = {}

    def collect(sensor, horizon, estimator):
        fitted[horizon] = estimator
        if progress:
            progress(len(fitted))

    name, splits = SETTINGS[setting]
    with threadpool_limits(limits=1, user_api="blas"):
        runner(dataset(), name, setting == "B", splits, ports=[port], on_fit=collect)
    if fitted.keys() != HORIZON_STEPS.keys():
        raise ValueError("Insufficient training or test samples to fit every horizon.")
    path = artifact(model, setting, port)
    path.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=path.parent) as folder:
        temp = Path(folder) / path.name
        joblib.dump(fitted, temp, compress=2)
        temp.replace(path)


@lru_cache(maxsize=4)
def load(model, setting, port):
    # Only read artifacts created locally by train(). Never accept uploaded models.
    return joblib.load(artifact(model, setting, port))


def predict(frame, model, setting, port):
    """Use a zero offset only to extract features at t without requiring future data."""
    if model == "Persistence":
        return {h: persistence(float(frame[port].iloc[-1])) for h in HORIZON_STEPS}

    fitted = load(model, setting, port)
    irrigation = setting == "B"
    if model == "LSTM":
        import torch
        from train_lstm import LSTMForecaster, build_sequences
        x, _, _ = build_sequences(frame, port, 0, irrigation)
        net = LSTMForecaster(input_size=x.shape[-1])
        net.eval()
        values = {}
        with torch.no_grad():
            for h, (state, scaler) in fitted.items():
                net.load_state_dict(state)
                seq = scaler.transform(x[0]).reshape(x.shape)
                values[h] = net(torch.from_numpy(seq)).item()
        return values

    x = build_tabular_samples(frame, port, 0, irrigation).drop(columns="target")
    if len(x) != 1:
        raise ValueError("Incomplete feature window.")
    return {h: float(est.predict(x.values)[0]) for h, est in fitted.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Pre-fit and check local forecast models")
    parser.add_argument("--models", nargs="+", choices=MODELS, default=["RandomForest"])
    parser.add_argument("--ports", nargs="+", choices=ALL_PORTS, default=["Port1"])
    parser.add_argument("--setting", choices=SETTINGS, default="B")
    args = parser.parse_args()
    for sensor in args.ports:
        for kind in args.models:
            train(kind, args.setting, sensor)
            print(kind, args.setting, sensor, predict(window_at(args.setting, None), kind, args.setting, sensor))
