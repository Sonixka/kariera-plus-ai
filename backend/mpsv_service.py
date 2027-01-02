import os
import time

import ijson
import requests


MPSV_URL = "https://data.mpsv.cz/od/soubory/volna-mista/volna-mista.json"

DATA_DIR = "backend/data"
DATA_FILE = os.path.join(DATA_DIR, "mpsv_jobs.json")
MAX_AGE_SECONDS = 24 * 60 * 60


def download_mpsv_data():
    os.makedirs(DATA_DIR, exist_ok=True)
    temp_file = DATA_FILE + ".tmp"

    print("Stahuji data z MPSV...")

    # stream=True: soubor se ukládá po kouscích, ne celý do paměti
    with requests.get(MPSV_URL, stream=True, timeout=120) as response:
        response.raise_for_status()
        with open(temp_file, "wb") as file:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                file.write(chunk)

    os.replace(temp_file, DATA_FILE)
    print("Data MPSV byla uložena.")

    return DATA_FILE


def iter_mpsv_jobs():
    """Vrací nabídky po jedné."""
    with open(DATA_FILE, "rb") as file:
        yield from ijson.items(file, "polozky.item", use_float=True)


def load_mpsv_data():
    too_old = (
        not os.path.exists(DATA_FILE)
        or time.time() - os.path.getmtime(DATA_FILE) > MAX_AGE_SECONDS
    )
    if too_old:
        download_mpsv_data()

    return {"polozky": iter_mpsv_jobs()}


if __name__ == "__main__":
    print("Soubor byl uložen zde:", download_mpsv_data())