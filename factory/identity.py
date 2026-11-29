"""Identity generation. Tolerant of both names.json shapes."""
from __future__ import annotations

import json
import random
import string
from datetime import date, timedelta
from pathlib import Path

NAMES_PATH = Path(__file__).resolve().parent.parent / "config" / "names.json"

# used only when a names.json entry supplies no surname
SURNAMES = [
    "Whitaker", "Okafor", "Ferrara", "Novak", "Brennan", "Popescu", "Demir",
    "Petrov", "Calloway", "Moreno", "Mensah", "Raman", "Voss", "Nair",
    "Bennett", "Ricci", "Kowalska", "Sokolova", "Haddad", "Larsen", "Benali",
    "Duarte", "Yilmaz", "Adeyemi", "Halvorsen", "Marchetti", "Dvorak",
    "Kaur", "Silva", "Baptiste", "Kovac", "Toure", "Ivanova", "Salazar",
    "Fischer", "Oduya", "Lindqvist", "Rahman", "Costa", "Andersen",
]

_PW_CHARS = string.ascii_letters + string.digits + "!@#$%"
_DIGITS = string.digits


def _load_names(path: Path) -> dict[str, list[tuple[str, str | None]]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    out: dict[str, list[tuple[str, str | None]]] = {"male": [], "female": []}
    for gender in out:
        for entry in raw.get(gender, []):
            if isinstance(entry, (list, tuple)) and len(entry) >= 2:
                out[gender].append((str(entry[0]).strip(), str(entry[1]).strip()))
            elif isinstance(entry, str) and entry.strip():
                out[gender].append((entry.strip(), None))
    if not out["male"] or not out["female"]:
        raise ValueError(f"{path} must define non-empty 'male' and 'female' lists")
    return out


_NAMES = _load_names(NAMES_PATH)


def _password(length: int = 14) -> str:
    core = "".join(random.choice(_PW_CHARS) for _ in range(length - 2))
    return core + random.choice(_DIGITS) + random.choice("!@#$%")


def generate() -> dict:
    gender = random.choice(("male", "female"))
    first, last = random.choice(_NAMES[gender])
    if not last:
        last = random.choice(SURNAMES)
    sep = random.choice(("", ".", "_"))
    username = (
        f"{first}{sep}{last}{random.randint(1000, 9999)}"
        .lower()
        .replace("'", "")
        .replace(" ", "")
        .replace("-", "")
    )
    age_days = random.randint(24 * 365, 46 * 365)
    birthday = (date.today() - timedelta(days=age_days)).isoformat()
    return {
        "first_name": first,
        "last_name": last,
        "gender": gender,
        "username": username,
        "email": f"{username}@gmail.com",
        "password": _password(),
        "birthday": birthday,
    }
