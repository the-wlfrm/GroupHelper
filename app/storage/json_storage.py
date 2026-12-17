import json
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)


def _read(filename: str, default):
    path = DATA_DIR / filename
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _write(filename: str, data) -> None:
    path = DATA_DIR / filename
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    tmp.replace(path)


def load_helpers_list() -> list[dict]:
    return _read("helpers.json", [])


def load_state() -> dict:
    return _read(
        "state.json",
        {
            "paused": False,
            "order": load_helpers_list(),
            "history": [],
            "last_schedule_date": None,
        },
    )


def save_state(state: dict) -> None:
    _write("state.json", state)


def load_absenses_list() -> dict:
    return _read("absenses.json", {})


def save_absenses(absenses: dict) -> None:
    _write("absenses.json", absenses)