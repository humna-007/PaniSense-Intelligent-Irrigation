from pathlib import Path
import numpy as np
import pandas as pd
from config import DATA_PROCESSED_DIR, DATA_RAW_DIR, OUTPUTS_DIR

DATI_DIR = DATA_RAW_DIR / "dati"


def load_excel(filename: str, sheet_name: str) -> pd.DataFrame:
    return pd.read_excel(DATI_DIR / filename, sheet_name=sheet_name, engine="openpyxl")


def clean_ts_df(df: pd.DataFrame, time_col: str) -> pd.DataFrame:
    out = df.copy()
    out[time_col] = pd.to_datetime(out[time_col], errors="coerce")
    out = (
        out.dropna(subset=[time_col])
        .sort_values(time_col)
        .drop_duplicates(subset=[time_col], keep="first")
        .set_index(time_col)
    )
    return out


def build_master_15min() -> pd.DataFrame:
    # 1. Soil moisture (Ports 1-6)
    swc = clean_ts_df(load_excel("SoilWaterContent.xlsx", "Foglio1"), "Timestamps")
    swc = swc[[f"Port{i}" for i in range(1, 7)]].apply(pd.to_numeric, errors="coerce")

    # 2. Port 1 Soil Temp & Saturation
    p1 = clean_ts_df(load_excel("Porta1Completa.xlsx", "Foglio1"), "Timestamps")
    p1 = p1[["Port1:SoilTemperature", "Port1:Saturation"]].apply(pd.to_numeric, errors="coerce")

    # 3. Rainfall 5-min -> clean erroneous flag (3) -> aggregate to 15-min sum
    rain_raw = clean_ts_df(
        load_excel("Gallipoli_P_5 min - T_15_min - VV_VD_15_min.xlsx", "P_5min"),
        "Data",
    )
    rain_col = "Gallipoli | Pioggia accumulo 5min[p_sum_5min]"
    rain_flag = "Gallipoli | Pioggia accumulo 5min[p_sum_5min] - Flag Validazione"
    rain_val = pd.to_numeric(rain_raw[rain_col], errors="coerce")
    if rain_flag in rain_raw.columns:
        bad_rain = pd.to_numeric(rain_raw[rain_flag], errors="coerce") == 3
        rain_val = rain_val.mask(bad_rain, np.nan)
    rain_15m = rain_val.resample("15min", label="right", closed="right").sum(min_count=1).rename("rain_15min")

    # 4. Air temperature 15-min -> clean erroneous flag (3)
    temp_raw = clean_ts_df(
        load_excel("Gallipoli_P_5 min - T_15_min - VV_VD_15_min.xlsx", "Tmax_Tmed_Tmin_15min_"),
        "Data",
    )
    temp_col = "Gallipoli | Temperatura media 15 minuti[ta_avg_15min]"
    temp_flag = "Gallipoli | Temperatura media 15 minuti[ta_avg_15min] - Flag Validazione"
    temp_15m = pd.to_numeric(temp_raw[temp_col], errors="coerce")
    if temp_flag in temp_raw.columns:
        bad_temp = pd.to_numeric(temp_raw[temp_flag], errors="coerce") == 3
        temp_15m = temp_15m.mask(bad_temp, np.nan)
    temp_15m = temp_15m.rename("air_temp_avg_15min")

    # 5. Irrigation flow 15-min
    irr_raw = clean_ts_df(
        load_excel("TREND_Portata_Uliveto_date_convertito.xlsx", "Sheet1"),
        "Data",
    )
    irr_col = "Uliv.PORTATA (l/s)"
    irr_15m = pd.to_numeric(irr_raw[irr_col], errors="coerce").rename("irrigation_flow_ls")

    # Master 15-min grid over soil moisture observation span
    grid = pd.date_range(swc.index.min(), swc.index.max(), freq="15min")
    master = pd.DataFrame(index=grid)
    master.index.name = "timestamp"

    master = master.join(swc, how="left")
    master = master.join(p1, how="left")
    master = master.join(rain_15m, how="left")
    master = master.join(temp_15m, how="left")
    master = master.join(irr_15m, how="left")

    # Mark contiguous soil-moisture blocks (where Port1..Port6 are present without missing slots)
    has_swc = master[[f"Port{i}" for i in range(1, 7)]].notna().all(axis=1)
    master["has_all_6_ports"] = has_swc
    master["swc_block_id"] = (has_swc & (~has_swc.shift(1, fill_value=False))).cumsum()
    master.loc[~has_swc, "swc_block_id"] = -1

    # Overlap indicators for Setting A (SWC + Rain) and Setting B (SWC + Rain + Irrigation)
    master["setting_a_available"] = has_swc & master["rain_15min"].notna()
    master["setting_b_available"] = (
        has_swc & master["rain_15min"].notna() & master["irrigation_flow_ls"].notna()
    )

    return master


def main() -> None:
    DATA_PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

    master = build_master_15min()
    out_csv = DATA_PROCESSED_DIR / "master_15min.csv"
    master.to_csv(out_csv)

    print(f"Saved master dataset: {out_csv} | Shape: {master.shape}")
    print(f"Total 15-min rows: {len(master)}")
    print(f"Rows with all 6 SWC ports: {master['has_all_6_ports'].sum()}")
    print(f"Setting A (SWC + Rain) available rows: {master['setting_a_available'].sum()}")
    print(f"Setting B (SWC + Rain + Irrigation) available rows: {master['setting_b_available'].sum()}")

    valid_blocks = master[master["swc_block_id"] > 0].groupby("swc_block_id").size()
    print(f"Contiguous SWC blocks count: {len(valid_blocks)}")
    print("Top 10 longest contiguous SWC blocks (in 15-min steps):")
    print(valid_blocks.sort_values(ascending=False).head(10))


if __name__ == "__main__":
    main()