import pandas as pd
from config import DATA_PROCESSED_DIR


def main() -> None:
    df = pd.read_csv(DATA_PROCESSED_DIR / "master_15min.csv", parse_dates=["timestamp"], index_col="timestamp")

    df["month"] = df.index.month
    df["is_irrigation_season"] = df["month"].isin([5, 6, 7, 8, 9])

    for setting, col in [("Setting A (SWC + Rain)", "setting_a_available"), ("Setting B (SWC + Rain + Irr)", "setting_b_available")]:
        sub = df[df[col]]
        print(f"\n=== {setting} ===")
        print(f"Start: {sub.index.min()}  -->  End: {sub.index.max()} | Count: {len(sub)}")
        print(f"Irrigation season (May-Sep) rows: {sub['is_irrigation_season'].sum()}")
        print(f"Non-irrigation season (Oct-Apr) rows: {(~sub['is_irrigation_season']).sum()}")
        print("Monthly counts:")
        print(sub.resample("ME").size())


if __name__ == "__main__":
    main()