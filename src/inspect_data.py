from pathlib import Path
import pandas as pd
from config import DATA_RAW_DIR


def list_raw_files(root: Path) -> list[Path]:
    return sorted([p for p in root.rglob("*") if p.is_file()])


def load_csv_smart(file_path: Path) -> pd.DataFrame:
    df = pd.read_csv(file_path)
    if df.shape[1] == 1 and ";" in str(df.columns[0]):
        df = pd.read_csv(file_path, sep=";")
    return df


def show_time_hint(df: pd.DataFrame) -> None:
    time_cols = [
        c for c in df.columns
        if any(k in str(c).lower() for k in ["date", "time", "data", "ora", "timestamp"])
    ]
    for col in time_cols[:2]:
        parsed = pd.to_datetime(df[col], dayfirst=True, errors="coerce")
        valid = parsed.dropna()
        if not valid.empty:
            print(f"  Time hint [{col}]: {valid.min()}  -->  {valid.max()} (valid={len(valid)}/{len(df)})")


def preview_tabular_file(file_path: Path, n_rows: int = 3) -> None:
    suffix = file_path.suffix.lower()
    print(f"\n=== {file_path.relative_to(DATA_RAW_DIR)} ===")
    try:
        if suffix == ".csv":
            df = load_csv_smart(file_path)
            print(f"Shape: {df.shape} | Columns: {list(df.columns)}")
            show_time_hint(df)
            print(df.head(n_rows))
        elif suffix in {".xlsx", ".xls"}:
            excel = pd.ExcelFile(file_path, engine="openpyxl")
            print(f"Sheets: {excel.sheet_names}")
            for sheet in excel.sheet_names:
                df = pd.read_excel(excel, sheet_name=sheet)
                print(f"  -- Sheet '{sheet}' | Shape: {df.shape} | Columns: {list(df.columns)}")
                show_time_hint(df)
                print(df.head(n_rows))
        else:
            print(f"Non-tabular file ({suffix}), size={file_path.stat().st_size} bytes")
    except Exception as exc:
        print(f"Error reading {file_path.name}: {exc}")


if __name__ == "__main__":
    files = list_raw_files(DATA_RAW_DIR)
    print(f"Total files found in data/raw: {len(files)}")
    for f in files:
        preview_tabular_file(f)