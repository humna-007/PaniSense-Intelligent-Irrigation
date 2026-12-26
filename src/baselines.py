import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from config import (
    ALL_PORTS,
    DATA_PROCESSED_DIR,
    DEPTH_PORTS,
    HORIZON_STEPS,
    METRICS_DIR,
    SETTING_A_SPLITS,
    SETTING_B_SPLITS,
)
from features import build_tabular_samples, persistence


def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    r2 = float(r2_score(y_true, y_pred))
    return {"MAE": mae, "RMSE": rmse, "R2": r2}


def port_to_depth(port: str) -> str:
    for depth, ports in DEPTH_PORTS.items():
        if port in ports:
            return depth
    return "unknown"


def run_setting(df: pd.DataFrame, setting_name: str, include_irrigation: bool, splits: dict[str, str],
                *, ports=ALL_PORTS, on_fit=None) -> pd.DataFrame:
    rows = []
    train_end = pd.Timestamp(splits["train_end"])
    val_end = pd.Timestamp(splits["val_end"])

    for horizon_label, h_steps in HORIZON_STEPS.items():
        for port in ports:
            samples = build_tabular_samples(
                df,
                port=port,
                horizon_steps=h_steps,
                include_irrigation=include_irrigation,
            )

            # Important: target timestamp is index + h_steps * 15min; keep target timestamp strictly inside split!
            target_ts = samples.index + pd.Timedelta(minutes=15 * h_steps)

            train_mask = target_ts <= train_end
            val_mask = (samples.index > train_end) & (target_ts <= val_end)
            test_mask = samples.index > val_end

            train_df = samples[train_mask]
            val_df = samples[val_mask]
            test_df = samples[test_mask]

            if len(train_df) < 100 or len(test_df) < 50:
                print(f"[Skip] {setting_name} | {horizon_label} | {port}: train={len(train_df)}, test={len(test_df)}")
                continue

            feature_cols = [c for c in samples.columns if c != "target"]
            X_train, y_train = train_df[feature_cols].values, train_df["target"].values
            X_val, y_val = val_df[feature_cols].values, val_df["target"].values
            X_test, y_test = test_df[feature_cols].values, test_df["target"].values

            # 1. Persistence baseline: y_hat(t+h) = y(t)
            for split_name, split_data in [("val", val_df), ("test", test_df)]:
                if len(split_data) > 0:
                    m = compute_metrics(split_data["target"].values, persistence(split_data["y_t"].values))
                    rows.append({
                        "setting": setting_name,
                        "model": "Persistence",
                        "horizon": horizon_label,
                        "horizon_steps": h_steps,
                        "port": port,
                        "depth": port_to_depth(port),
                        "split": split_name,
                        "n_samples": len(split_data),
                        **m,
                    })

            # 2. Random Forest baseline
            rf = RandomForestRegressor(
                n_estimators=100,
                max_depth=12,
                min_samples_leaf=5,
                random_state=42,
                n_jobs=-1,
            )
            rf.fit(X_train, y_train)
            if on_fit is not None:
                on_fit(port, horizon_label, rf)

            for split_name, X_s, y_s in [("val", X_val, y_val), ("test", X_test, y_test)]:
                if len(y_s) > 0:
                    preds = rf.predict(X_s)
                    m = compute_metrics(y_s, preds)
                    rows.append({
                        "setting": setting_name,
                        "model": "RandomForest",
                        "horizon": horizon_label,
                        "horizon_steps": h_steps,
                        "port": port,
                        "depth": port_to_depth(port),
                        "split": split_name,
                        "n_samples": len(y_s),
                        **m,
                    })

        print(f"Completed {setting_name} | Horizon {horizon_label}")

    return pd.DataFrame(rows)


def main() -> None:
    METRICS_DIR.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(DATA_PROCESSED_DIR / "master_15min.csv", parse_dates=["timestamp"], index_col="timestamp")

    res_a = run_setting(df, "Setting_A_Rain", include_irrigation=False, splits=SETTING_A_SPLITS)
    res_b = run_setting(df, "Setting_B_Rain_Irr", include_irrigation=True, splits=SETTING_B_SPLITS)

    all_res = pd.concat([res_a, res_b], ignore_index=True)
    out_path = METRICS_DIR / "baselines_results.csv"
    all_res.to_csv(out_path, index=False)
    print(f"\nSaved baseline metrics to: {out_path}")

    # Print clean Test summary grouped by Setting, Depth, Horizon, Model
    test_summary = (
        all_res[all_res["split"] == "test"]
        .groupby(["setting", "depth", "horizon", "horizon_steps", "model"], as_index=False)[["MAE", "RMSE", "R2"]]
        .mean()
        .sort_values(["setting", "depth", "horizon_steps", "model"])
    )
    print("\n=== TEST SET SUMMARY (Mean across ports per depth) ===")
    print(test_summary.to_string(index=False))


if __name__ == "__main__":
    main()
