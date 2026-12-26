import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.preprocessing import StandardScaler
from torch.utils.data import DataLoader, TensorDataset

from config import (
    ALL_PORTS,
    DATA_PROCESSED_DIR,
    DEPTH_PORTS,
    HORIZON_STEPS,
    LOOKBACK_STEPS,
    METRICS_DIR,
    SETTING_A_SPLITS,
    SETTING_B_SPLITS,
)


class LSTMForecaster(nn.Module):
    def __init__(self, input_size: int, hidden_size: int = 64):
        super().__init__()
        self.lstm = nn.LSTM(input_size=input_size, hidden_size=hidden_size, batch_first=True)
        self.fc = nn.Linear(hidden_size, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out, _ = self.lstm(x)
        return self.fc(out[:, -1, :]).squeeze(-1)


def build_sequences(
    df: pd.DataFrame,
    port: str,
    horizon_steps: int,
    include_irrigation: bool = False,
) -> tuple[np.ndarray, np.ndarray, pd.DatetimeIndex]:
    """
    Build strictly causal sequence windows [t - LOOKBACK_STEPS + 1 .. t]
    predicting target at t + horizon_steps within the same contiguous SWC block.
    """
    seq_cols = [port, "rain_15min"]
    if include_irrigation:
        seq_cols.append("irrigation_flow_ls")

    vals = df[seq_cols].astype(np.float32).values
    target_vals = df[port].astype(np.float32).values
    blocks = df["swc_block_id"].values
    idx = df.index

    X_list, y_list, ts_list = [], [], []
    start_min = LOOKBACK_STEPS - 1
    end_max = len(df) - horizon_steps

    for t in range(start_min, end_max):
        w_start = t - LOOKBACK_STEPS + 1
        t_future = t + horizon_steps

        # Must remain in the same valid contiguous block without gaps
        b = blocks[t]
        if b <= 0 or blocks[w_start] != b or blocks[t_future] != b:
            continue

        x_win = vals[w_start : t + 1]
        y_fut = target_vals[t_future]

        if np.isnan(x_win).any() or np.isnan(y_fut):
            continue

        X_list.append(x_win)
        y_list.append(y_fut)
        ts_list.append(idx[t])

    if not X_list:
        return np.empty((0, LOOKBACK_STEPS, len(seq_cols)), dtype=np.float32), np.empty((0,), dtype=np.float32), pd.DatetimeIndex([])

    return np.stack(X_list), np.array(y_list, dtype=np.float32), pd.DatetimeIndex(ts_list)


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


def run_lstm_setting(
    df: pd.DataFrame,
    setting_name: str,
    include_irrigation: bool,
    splits: dict[str, str],
    epochs: int = 15,
    batch_size: int = 128,
    *, ports=ALL_PORTS, on_fit=None,
) -> pd.DataFrame:
    torch.manual_seed(42)
    np.random.seed(42)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    rows = []
    train_end = pd.Timestamp(splits["train_end"])
    val_end = pd.Timestamp(splits["val_end"])

    for horizon_label, h_steps in HORIZON_STEPS.items():
        for port in ports:
            X, y, ts = build_sequences(df, port=port, horizon_steps=h_steps, include_irrigation=include_irrigation)
            if len(y) == 0:
                continue

            target_ts = ts + pd.Timedelta(minutes=15 * h_steps)
            tr_mask = target_ts <= train_end
            va_mask = (ts > train_end) & (target_ts <= val_end)
            te_mask = ts > val_end

            if tr_mask.sum() < 100 or te_mask.sum() < 50:
                continue

            # Fit scaler ONLY on training features (no leakage)
            n_feat = X.shape[-1]
            scaler = StandardScaler()
            X_tr_scaled = scaler.fit_transform(X[tr_mask].reshape(-1, n_feat)).reshape(X[tr_mask].shape)
            y_tr = y[tr_mask]

            model = LSTMForecaster(input_size=n_feat, hidden_size=64).to(device)
            optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
            criterion = nn.MSELoss()

            ds = TensorDataset(torch.from_numpy(X_tr_scaled), torch.from_numpy(y_tr))
            loader = DataLoader(ds, batch_size=batch_size, shuffle=True)

            model.train()
            for _ in range(epochs):
                for bx, by in loader:
                    bx, by = bx.to(device), by.to(device)
                    optimizer.zero_grad()
                    pred = model(bx)
                    loss = criterion(pred, by)
                    loss.backward()
                    optimizer.step()

            model.eval()
            if on_fit is not None:
                on_fit(port, horizon_label, (model.cpu().state_dict(), scaler))
                model.to(device)
            with torch.no_grad():
                for split_name, mask in [("val", va_mask), ("test", te_mask)]:
                    if mask.sum() > 0:
                        X_s = scaler.transform(X[mask].reshape(-1, n_feat)).reshape(X[mask].shape)
                        y_s = y[mask]
                        preds = model(torch.from_numpy(X_s).to(device)).cpu().numpy()
                        m = compute_metrics(y_s, preds)
                        rows.append({
                            "setting": setting_name,
                            "model": "LSTM",
                            "horizon": horizon_label,
                            "horizon_steps": h_steps,
                            "port": port,
                            "depth": port_to_depth(port),
                            "split": split_name,
                            "n_samples": int(mask.sum()),
                            **m,
                        })

        print(f"Completed LSTM | {setting_name} | Horizon {horizon_label}")

    return pd.DataFrame(rows)


def main() -> None:
    METRICS_DIR.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(DATA_PROCESSED_DIR / "master_15min.csv", parse_dates=["timestamp"], index_col="timestamp")

    res_a = run_lstm_setting(df, "Setting_A_Rain", include_irrigation=False, splits=SETTING_A_SPLITS)
    res_b = run_lstm_setting(df, "Setting_B_Rain_Irr", include_irrigation=True, splits=SETTING_B_SPLITS)

    out_df = pd.concat([res_a, res_b], ignore_index=True)
    out_path = METRICS_DIR / "lstm_results.csv"
    out_df.to_csv(out_path, index=False)
    print(f"\nSaved LSTM metrics to: {out_path}")

    test_summary = (
        out_df[out_df["split"] == "test"]
        .groupby(["setting", "depth", "horizon", "horizon_steps", "model"], as_index=False)[["MAE", "RMSE", "R2"]]
        .mean()
        .sort_values(["setting", "depth", "horizon_steps"])
    )
    print("\n=== LSTM TEST SET SUMMARY ===")
    print(test_summary.to_string(index=False))


if __name__ == "__main__":
    main()
