from pathlib import Path
import pandas as pd
from config import DATA_RAW_DIR, OUTPUTS_DIR

DATI_DIR = DATA_RAW_DIR / "dati"


def load_sheet(filename: str, sheet_name: str | None = None) -> pd.DataFrame:
    path = DATI_DIR / filename
    return pd.read_excel(path, sheet_name=sheet_name, engine="openpyxl")


def check_time_series(df: pd.DataFrame, time_col: str, name: str, expected_freq: str = "15min") -> pd.DataFrame:
    out = df.copy()
    out[time_col] = pd.to_datetime(out[time_col], errors="coerce")
    n_bad_ts = out[time_col].isna().sum()
    n_dups = out[time_col].duplicated().sum()
    is_sorted = out[time_col].dropna().is_monotonic_increasing

    out = out.dropna(subset=[time_col]).sort_values(time_col).drop_duplicates(subset=[time_col])
    t_min, t_max = out[time_col].min(), out[time_col].max()
    full_grid = pd.date_range(t_min, t_max, freq=expected_freq)
    missing_grid_slots = len(full_grid.difference(out[time_col]))

    print(f"\n==================== {name} ====================")
    print(f"Rows: {len(df)} -> after valid/unique ts: {len(out)} | Bad ts: {n_bad_ts} | Dup ts: {n_dups} | Sorted: {is_sorted}")
    print(f"Range: {t_min}  -->  {t_max} | Expected {expected_freq} slots: {len(full_grid)} | Missing slots: {missing_grid_slots}")
    print("Nulls per column:")
    for col in out.columns:
        if col != time_col:
            null_cnt = out[col].isna().sum()
            pct = 100.0 * null_cnt / max(len(out), 1)
            print(f"  - {col}: {null_cnt} ({pct:.2f}%)")
    return out


def main() -> None:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Legenda & validation flags
    legenda = load_sheet("Gallipoli_P_5 min - T_15_min - VV_VD_15_min.xlsx", "Legenda")
    print("=== LEGENDA ===")
    print(legenda.dropna(how="all"))

    # 2. Soil Water Content (6 ports)
    swc = check_time_series(load_sheet("SoilWaterContent.xlsx", "Foglio1"), "Timestamps", "SoilWaterContent (Ports 1-6)", "15min")

    # 3. Port 1 Soil Temp & Saturation
    p1 = check_time_series(load_sheet("Porta1Completa.xlsx", "Foglio1"), "Timestamps", "Porta1Completa", "15min")

    # 4. Rainfall (5-min)
    rain5 = check_time_series(
        load_sheet("Gallipoli_P_5 min - T_15_min - VV_VD_15_min.xlsx", "P_5min"),
        "Data",
        "Gallipoli Rainfall (5min)",
        "5min",
    )

    # 5. Air Temp (15-min)
    temp15 = check_time_series(
        load_sheet("Gallipoli_P_5 min - T_15_min - VV_VD_15_min.xlsx", "Tmax_Tmed_Tmin_15min_"),
        "Data",
        "Gallipoli Air Temp (15min)",
        "15min",
    )

    # 6. Irrigation Flow (15-min)
    irr = check_time_series(
        load_sheet("TREND_Portata_Uliveto_date_convertito.xlsx", "Sheet1"),
        "Data",
        "Irrigation Flow (Uliveto 15min)",
        "15min",
    )

    # Flag distributions where present
    for label, dframe in [("Rain 5min", rain5), ("Temp 15min", temp15)]:
        flag_cols = [c for c in dframe.columns if "Flag" in str(c)]
        for fc in flag_cols:
            print(f"\nFlag counts [{label} - {fc}]:")
            print(dframe[fc].value_counts(dropna=False))

    # Non-zero irrigation check
    irr_col = [c for c in irr.columns if c != "Data"][0]
    non_zero_irr = (irr[irr_col].fillna(0) > 0).sum()
    print(f"\nIrrigation non-zero rows: {non_zero_irr} / {len(irr)}")


if __name__ == "__main__":
    main()