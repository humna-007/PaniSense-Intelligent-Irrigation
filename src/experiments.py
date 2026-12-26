"""Input ablation (RQ2) and leave-one-sensor-out test (RQ3). Run: python src/experiments.py"""
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from baselines import compute_metrics
from config import ALL_PORTS, DATA_PROCESSED_DIR, DEPTH_PORTS, HORIZON_STEPS, METRICS_DIR, SETTING_B_SPLITS
from features import build_tabular_samples

INPUTS = {"soil_only": ("rain", "irr"), "soil_rain": ("irr",), "soil_rain_irrigation": ()}


def split(samples, steps):
    """Chronological split; targets never cross a boundary."""
    train_end, val_end = (pd.Timestamp(SETTING_B_SPLITS[k]) for k in ("train_end", "val_end"))
    target = samples.index + pd.Timedelta(minutes=15 * steps)
    return (samples[target <= train_end],
            {"val_irrigation_season": samples[(samples.index > train_end) & (target <= val_end)],
             "test_off_season": samples[samples.index > val_end]})


def models():
    yield "RandomForest", RandomForestRegressor(n_estimators=50, max_depth=12, min_samples_leaf=5,
                                                random_state=42, n_jobs=-1)
    yield "FNN", make_pipeline(StandardScaler(), MLPRegressor(hidden_layer_sizes=(64, 32), max_iter=200,
                                                              early_stopping=True, random_state=42))


def score(rows, train, parts, drop, **info):
    cols = [c for c in train if c != "target" and not c.startswith(drop or ("\0",))]
    for name, model in models():
        if info["experiment"] == "unseen_sensor" and name != "RandomForest":
            continue
        model.fit(train[cols].values, train["target"].values)
        for split_name, part in parts.items():
            rows.append(dict(info, model=name, split=split_name, n_samples=len(part),
                             **compute_metrics(part["target"].values, model.predict(part[cols].values))))


def main():
    df = pd.read_csv(DATA_PROCESSED_DIR / "master_15min.csv", parse_dates=["timestamp"], index_col="timestamp")
    rows = []
    for horizon, steps in HORIZON_STEPS.items():
        data = {p: split(build_tabular_samples(df, p, steps, True), steps) for p in ALL_PORTS}
        for port, (train, parts) in data.items():
            for inputs, drop in INPUTS.items():
                score(rows, train, parts, drop, experiment="ablation", inputs=inputs, horizon=horizon, port=port)
            peers = next(v for v in DEPTH_PORTS.values() if port in v)
            others = pd.concat([data[p][0] for p in peers if p != port])
            score(rows, others, parts, (), experiment="unseen_sensor", inputs="soil_rain_irrigation",
                  horizon=horizon, port=port)
        print("done", horizon, flush=True)
    result = pd.DataFrame(rows)
    result.to_csv(METRICS_DIR / "experiments_results.csv", index=False)
    print(result.groupby(["experiment", "split", "model", "inputs", "horizon"]).MAE.mean().unstack().round(4))


if __name__ == "__main__":
    main()
