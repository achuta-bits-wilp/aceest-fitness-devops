"""Gym program factors and SQLite access shared by the Flask routes."""

import math
import sqlite3
from pathlib import Path

PROGRAM_FACTORS = {
    "Fat Loss (FL)": 22,
    "Muscle Gain (MG)": 35,
    "Beginner (BG)": 26,
}
SQLITE_INT_MAX = 2**63 - 1


def calculate_calories(weight, program):
    message = "Weight must be a finite non-negative number within range"
    if type(weight) not in (int, float) or weight < 0:
        raise ValueError(message)
    calories = weight * PROGRAM_FACTORS.get(program, 25)
    if calories > SQLITE_INT_MAX or not math.isfinite(calories):
        raise ValueError(message)
    return int(calories)


def connect_db(database, read_only=False):
    if read_only:
        return sqlite3.connect(Path(database).resolve().as_uri() + "?mode=ro", uri=True)
    return sqlite3.connect(database)
