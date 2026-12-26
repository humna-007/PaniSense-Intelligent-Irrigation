"""Restore the public v2 data used by the accompanying reference archives."""
from hashlib import md5
from shutil import copyfileobj
from urllib.request import Request, urlopen
from zipfile import ZipFile

from build_dataset import DATI_DIR, main as build
from config import BASE_DIR, DATA_PROCESSED_DIR

URL = "https://zenodo.org/records/20665025/files/data.zip?download=1"
CHECKSUM = "aca79c2afdaa23de91202fb6216e1c75"
ARCHIVE = BASE_DIR / "data.zip"
FILES = [
    "SoilWaterContent.xlsx", "Porta1Completa.xlsx",
    "Gallipoli_P_5 min - T_15_min - VV_VD_15_min.xlsx",
    "TREND_Portata_Uliveto_date_convertito.xlsx",
]


def download():
    offset = ARCHIVE.stat().st_size if ARCHIVE.exists() else 0
    if offset and md5(ARCHIVE.read_bytes()).hexdigest() == CHECKSUM:
        return
    print("Downloading the Gallipoli data archive from Zenodo…")
    request = Request(URL, headers={"Range": f"bytes={offset}-"} if offset else {})
    with urlopen(request, timeout=120) as response:
        if offset and response.status != 206:
            raise RuntimeError("Cannot resume. Move the incomplete data.zip and retry.")
        with ARCHIVE.open("ab" if offset else "xb") as f:
            copyfileobj(response, f)
    if md5(ARCHIVE.read_bytes()).hexdigest() != CHECKSUM:
        raise RuntimeError("Incomplete or incorrect data.zip. Check the download and retry.")


def main():
    if (DATA_PROCESSED_DIR / "master_15min.csv").exists():
        print("Using existing master_15min.csv.")
        return
    if not all((DATI_DIR / name).exists() for name in FILES):
        download()
        DATI_DIR.mkdir(parents=True, exist_ok=True)
        with ZipFile(ARCHIVE) as archive:
            for name in FILES:
                target = DATI_DIR / name
                if not target.exists():
                    print("Restoring", name)
                    with archive.open("dati/" + name) as source, target.open("xb") as output:
                        copyfileobj(source, output)
    build()


if __name__ == "__main__":
    main()
