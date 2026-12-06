"""The Chicago Fed National Financial Conditions Index, read from the weekly file of the publisher (source ``chicago-fed-nfci``, derived-only).

The file ``nfci-data-series-csv.csv`` holds one row per week, dated by the Friday that ends it (``Friday_of_Week``, month/day/year), from
1971-01-08, with the index and its adjusted twin and the contributions. The growth-at-risk rung of C18 reads the index (column ``NFCI``)
at the quarterly frequency of the case, aggregated as Adrian, Boyarchenko and Giannone (2019) aggregate it (footnote 4 of Federal Reserve
Bank of New York Staff Report 794): the mean of the weekly observations within each quarter, a week that starts in one quarter and ends in
the next one fully assigned to the latter, which is the Friday that ends the week. A week is therefore never read before it ends, and the
mean of a quarter never reads a week after the quarter's end.

A quarter is complete when the file holds every Friday of it (12 to 14 weeks); the quarters at the two ends of the file that it does not
cover are listed in :attr:`Quarterly.dropped` with the reason and never averaged over the weeks that are there. A week missing from the
inside of the file, a date that is not a Friday, an empty or non-numeric value and a changed layout stop the read and name what is wrong.
The index is revised (its history changes from week to week by small amounts), so the series is a current-vintage one: the file's SHA-256
and the retrieval date are what pin it, and the weekly rows stay in the data root (the class allows the quarterly averages and the results
derived from them, with the attribution, in the repository).
"""
from __future__ import annotations

import datetime as dt
import hashlib
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from . import sba

SOURCE_ID = "chicago-fed-nfci"
FOLDER = SOURCE_ID
NAME = "nfci-data-series-csv.csv"
URL = "https://www.chicagofed.org/-/media/publications/nfci/nfci-data-series-csv.csv"
PAGE = "https://www.chicagofed.org/research/data/nfci/current-data"
COLUMNS = ("Friday_of_Week", "NFCI")
_QUARTER_END = {1: (3, 31), 2: (6, 30), 3: (9, 30), 4: (12, 31)}


class NfciError(ValueError):
    """The weekly file does not hold what the reader needs."""


@dataclass(frozen=True)
class Quarterly:
    """The complete quarters (``quarter_end`` ISO date, ``value`` the mean of the weeks, ``weeks`` how many) and the quarters left out with the reason."""

    table: pd.DataFrame
    dropped: tuple[dict[str, str], ...]
    sha256: str = ""
    bytes: int = 0


def quarter_end_of(day: dt.date) -> dt.date:
    month, d = _QUARTER_END[(day.month - 1) // 3 + 1]
    return dt.date(day.year, month, d)


def _quarter_start(end: dt.date) -> dt.date:
    return dt.date(end.year, end.month - 2, 1)


def read_weekly(path: str | Path) -> pd.DataFrame:
    """The weekly index as a frame of ``friday`` (ISO date) and ``nfci``; every week from the first to the last must be present."""
    path = Path(path)
    df = pd.read_csv(path, dtype=str)
    missing = [c for c in COLUMNS if c not in df.columns]
    if missing:
        raise NfciError(f"{path.name}: the layout changed, missing columns {missing} (the file has {list(df.columns)[:8]})")
    fridays: list[dt.date] = []
    values: list[float] = []
    for raw_day, raw_val in zip(df["Friday_of_Week"], df["NFCI"], strict=True):
        try:
            day = dt.datetime.strptime(str(raw_day).strip(), "%m/%d/%Y").date()
        except ValueError as exc:
            raise NfciError(f"{path.name}: the date {raw_day!r} is not month/day/year") from exc
        if day.weekday() != 4:
            raise NfciError(f"{path.name}: {day.isoformat()} is not a Friday (the weeks end on a Friday)")
        try:
            v = float(raw_val)
        except (TypeError, ValueError) as exc:
            raise NfciError(f"{path.name}: the index of the week ending {day.isoformat()} is empty or not a number ({raw_val!r})") from exc
        if v != v or v in (float("inf"), float("-inf")):
            raise NfciError(f"{path.name}: the index of the week ending {day.isoformat()} is not finite")
        if fridays and day != fridays[-1] + dt.timedelta(days=7):
            raise NfciError(f"{path.name}: the week ending {(fridays[-1] + dt.timedelta(days=7)).isoformat()} is missing (after {fridays[-1].isoformat()} the next row is {day.isoformat()}); a week is never filled")
        fridays.append(day)
        values.append(v)
    if len(fridays) < 13:
        raise NfciError(f"{path.name}: {len(fridays)} weeks, fewer than one quarter")
    return pd.DataFrame({"friday": [d.isoformat() for d in fridays], "nfci": values})


def _fridays_in(start: dt.date, end: dt.date) -> int:
    first = start + dt.timedelta(days=(4 - start.weekday()) % 7)
    return 0 if first > end else (end - first).days // 7 + 1


def quarterly(weekly: pd.DataFrame) -> Quarterly:
    """The mean of the weeks of each complete quarter, each week in the quarter of the Friday that ends it."""
    days = [dt.date.fromisoformat(s) for s in weekly["friday"]]
    sums: dict[dt.date, list[float]] = {}
    for d, v in zip(days, weekly["nfci"], strict=True):
        sums.setdefault(quarter_end_of(d), []).append(float(v))
    first_day, last_day = days[0], days[-1]
    rows, dropped = [], []
    for end in sorted(sums):
        start = _quarter_start(end)
        want = _fridays_in(start, end)
        got = len(sums[end])
        # the file is gapless, so the quarter is complete exactly when it reaches back to the first Friday and forward to the last Friday of the quarter
        if got != want or first_day > start + dt.timedelta(days=(4 - start.weekday()) % 7) or last_day < end - dt.timedelta(days=(end.weekday() - 4) % 7):
            dropped.append({"quarter_end": end.isoformat(), "reason": f"incomplete: the file holds {got} of the {want} weeks of the quarter"})
            continue
        rows.append({"quarter_end": end.isoformat(), "value": float(sum(sums[end]) / got), "weeks": got})
    return Quarterly(pd.DataFrame(rows, columns=["quarter_end", "value", "weeks"]), tuple(dropped))


def file_path(data_root: str | Path) -> Path:
    return Path(data_root) / "raw" / FOLDER / NAME


def read(data_root: str | Path) -> Quarterly:
    """The quarterly index from the data root, with the file's hash; a file that is not there names its path and the URL it is fetched from."""
    path = file_path(data_root)
    if not path.exists():
        raise sba.SourceUnavailable(f"{NAME} is not in {path.parent}; fetch it from {URL} (python data-pipeline/fetch.py {SOURCE_ID})")
    data = path.read_bytes()
    q = quarterly(read_weekly(path))
    return Quarterly(q.table, q.dropped, hashlib.sha256(data).hexdigest(), len(data))
