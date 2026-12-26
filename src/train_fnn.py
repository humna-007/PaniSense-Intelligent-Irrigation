import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from config import (
    ALL_PORTS,
    DATA_PROCESSED_DIR,
    DEPTH_PORTS,
    HORIZON_STEPS,
    METRICS_DIR,
    SETTING_A_SPLITS,
    SETTING_B_SPLITS,
)
from features import build_tabular_samples


def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    return {
        "MAE": float(mean_absolute_error(y_true, y_pred)),
        "RMSE": float(np.sqrt(mean_squared_error(y_true, y_pred))),
        "R2": float(r2_score(y_true, y_pred)),
    }


def port_to_depth(port: str) -> str:
    for depth, ports in DEPTH_PORTS.items():
        if port in ports:
            return depth
    return "unknown"


def run_fnn_setting(
    df: pd.DataFrame,
    setting_name: str,
    include_irrigation: bool,
    splits: dict[str, str],
    *, ports=ALL_PORTS, on_fit=None,
) -> pd.DataFrame:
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

            target_ts = samples.index + pd.Timedelta(minutes=15 * h_steps)
            train_df = samples[target_ts <= train_end]
            val_df = samples[(samples.index > train_end) & (target_ts <= val_end)]
            test_df = samples[samples.index > val_end]

            if len(train_df) < 100 or len(test_df) < 50:
                continue

            feature_cols = [c for c in samples.columns if c != "target"]
            X_train, y_train = train_df[feature_cols].values, train_df["target"].values
            X_val, y_val = val_df[feature_cols].values, val_df["target"].values
            X_test, y_test = test_df[feature_cols].values, test_df["target"].values

            # Select best alpha on validation set (strictly no test leakage)
            best_model = None
            best_val_rmse = float("inf")
            for alpha in [1e-4, 1e-3, 1e-2]:
                pipe = make_pipeline(
                    StandardScaler(),
                    MLPRegressor(
                        hidden_layer_sizes=(64, 32),
                        activation="relu",
                        alpha=alpha,
                        max_iter=200,
                        early_stopping=True,
                        validation_fraction=0.15,
                        random_state=42,
                    ),
                )
                pipe.fit(X_train, y_train)
                if len(y_val) > 0:
                    val_pred = pipe.predict(X_val)
                    val_rmse = float(np.sqrt(mean_squared_error(y_val, val_pred)))
                    if val_rmse < best_val_rmse:
                        best_val_rmse = val_rmse
                        best_model = pipe
                elif best_model is None:
                    best_model = pipe

            if on_fit is not None and best_model is not None:
                on_fit(port, horizon_label, best_model)

            for split_name, X_s, y_s in [("val", X_val, y_val), ("test", X_test, y_test)]:
                if len(y_s) > 0 and best_model is not None:
                    preds = best_model.predict(X_s)
                    m = compute_metrics(y_s, preds)
                    rows.append({
                        "setting": setting_name,
                        "model": "FNN",
                        "horizon": horizon_label,
                        "horizon_steps": h_steps,
                        "port": port,
                        "depth": port_to_depth(port),
                        "split": split_name,
                        "n_samples": len(y_s),
                        **m,
                    })

        print(f"Completed FNN | {setting_name} | Horizon {horizon_label}")

    return pd.DataFrame(rows)


def main() -> None:
    METRICS_DIR.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(DATA_PROCESSED_DIR / "master_15min.csv", parse_dates=["timestamp"], index_col="timestamp")

    res_a = run_fnn_setting(df, "Setting_A_Rain", include_irrigation=False, splits=SETTING_A_SPLITS)
    res_b = run_fnn_setting(df, "Setting_B_Rain_Irr", include_irrigation=True, splits=SETTING_B_SPLITS)

    all_fnn = pd.concat([res_a, res_b], ignore_index=True)
    out_path = METRICS_DIR / "fnn_results.csv"
    all_fnn.to_csv(out_path, index=False)
    print(f"\nSaved FNN metrics to: {out_path}")

    test_summary = (
        all_fnn[all_fnn["split"] == "test"]
        .groupby(["setting", "depth", "horizon", "horizon_steps", "model"], as_index=False)[["MAE", "RMSE", "R2"]]
        .mean()
        .sort_values(["setting", "depth", "horizon_steps"])
    )
    print("\n=== FNN TEST SET SUMMARY ===")
    print(test_summary.to_string(index=False))


if __name__ == "__main__":
    main()
