"""The Comision para el Mercado Financiero (CMF) monthly bank files, fetched and read for the Chilean satellites of C18.

The CMF publishes one zip per month, "Balance y Estado de Situacion Bancos" (December 2001 to the latest month), on
https://www.cmfchile.cl/portal/estadisticas/626/w4-propertyvalue-30250.html. Each zip holds the system total (institution code ``999``) and
every bank, in text files that are tab separated and Latin-1. The CMF authorises "la reproduccion total o parcial de la informacion contenida
en este Website, siempre y cuando se mencione la fuente" (https://www.cmfchile.cl/portal/principal/623/w4-article-1833.html): the source is
named wherever a figure of these files is shown. No account is needed, so the fetch needs no credentials.

Three account charts, found by opening the files (``docs/design/features/c18/design.md``, section Chilean satellites):

* ``old-2001``: December 2001 to December 2007. Files ``B`` (balance), ``R`` (income statement), ``S`` and ``T``; 10-digit account codes;
  decimal comma; amounts in pesos.
* ``mid-2008``: January 2008 to December 2021. Files ``b1``, ``r1``, ``c1``, ``c2``; 7-digit codes; amounts in millions of pesos, decimal comma.
* ``ifrs9-2022``: January 2022 onward. Files ``b1``, ``r1``, ``c1``, ``c2``; 9-digit codes; integer pesos, 15 digits zero padded.

``fetch`` writes the zips to ``<data root>/raw/cmf-balance/`` with a ``provenance.json`` (URL, size, SHA-256, retrieval date), and
``load_provenance`` verifies every file against it on every read; a zip that differs from its record is refused.

    python -m pipeline.io.cmf fetch --data-root <root> [--last 2026-09]     run from data-pipeline/
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

FOLDER = "cmf-balance"
PROVENANCE = "provenance.json"
PAGE = "https://www.cmfchile.cl/portal/estadisticas/626/w4-propertyvalue-30250.html"
BASE = "https://www.cmfchile.cl/portal/estadisticas/626/"
TERMS = "https://www.cmfchile.cl/portal/principal/623/w4-article-1833.html"
USER_AGENT = "Mozilla/5.0 (Contraste data fetch; contact: Contraste maintainers)"
TIMEOUT = 300.0
FIRST = "2001-12"
SYSTEM = "999"

MONTHS_ES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8, "septiembre": 9, "octubre": 10, "noviembre": 11,
             "diciembre": 12}
_LINK = re.compile(r'href="([^"]*recurso_1\.zip[^"]*)"[^>]*aria-label="Descargar ([^"(]*?) \(zip')


def month_key(year: int, month: int) -> str:
    return f"{year:04d}-{month:02d}"


def file_name(key: str) -> str:
    """``2026-09`` -> ``balance-2026-09.zip``."""
    return f"balance-{key}.zip"


def _previous(key: str) -> str:
    y, m = int(key[:4]), int(key[5:7])
    return month_key(y - 1, 12) if m == 1 else month_key(y, m - 1)


def parse_listing(html: str) -> tuple[dict[str, str], dict[str, str]]:
    """``({YYYY-MM: absolute URL}, {URL: the label the page printed})`` of the monthly zips the CMF page lists, newest first.

    The page orders the months without a gap, so a label that repeats an earlier month while its two neighbours name the months on either side of
    the one that is missing (the page prints ``Marzo 2020`` for March 2019) is read as the missing month, and the printed label is returned for
    the provenance. Any other repeat or gap is refused. A label that is not a month and a year is refused."""
    rows: list[tuple[str, str, str]] = []
    for href, label in _LINK.findall(html):
        month, _, year = label.strip().partition(" ")
        if month.lower() not in MONTHS_ES or not year.strip().isdigit():
            raise ValueError(f"the CMF listing has a link labelled {label!r}, not a month and a year")
        rows.append((month_key(int(year), MONTHS_ES[month.lower()]), BASE + href if not href.startswith("http") else href, label.strip()))
    out: dict[str, str] = {}
    corrected: dict[str, str] = {}
    for i, (key, url, label) in enumerate(rows):
        if i > 0:
            expected = _previous(rows[i - 1][0] if rows[i - 1][1] not in corrected else _key_of(out, rows[i - 1][1]))
            if key != expected:
                after = rows[i + 1][0] if i + 1 < len(rows) else None
                if key in out and after == _previous(expected):
                    corrected[url] = label
                    key = expected
                else:
                    raise ValueError(f"the CMF listing goes from {_key_of(out, rows[i - 1][1])} to {key} ({label!r}): a gap or a repeat the neighbours do not explain")
        if key in out:
            raise ValueError(f"the CMF listing names {key} twice")
        out[key] = url
    return out, corrected


def _key_of(listing: dict[str, str], url: str) -> str:
    return next(k for k, v in listing.items() if v == url)


def months(first: str, last: str) -> list[str]:
    """Every ``YYYY-MM`` from ``first`` to ``last``, inclusive."""
    y, m = int(first[:4]), int(first[5:7])
    out = []
    while month_key(y, m) <= last:
        out.append(month_key(y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def sha256_of(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 (https, public source)
        return resp.read()


def fetch(data_root: str | Path, last: str, first: str = FIRST, today: str | None = None, download: Callable[[str], bytes] = _get,
          present: bool = True) -> list[dict[str, Any]]:
    """Write the zips of ``first`` to ``last`` into ``<root>/raw/cmf-balance/`` and their provenance record; return the records.

    A month the listing does not carry stops the fetch (a gap is never skipped). With ``present`` a zip already on disk and in the record is kept
    as it is (the bytes of a past month do not change; a changed file is a finding, so it is not downloaded again over the record)."""
    folder = Path(data_root) / "raw" / FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    when = today or dt.date.today().isoformat()
    listing, printed = parse_listing(download(PAGE).decode("utf-8", errors="replace"))
    wanted = months(first, last)
    missing = [k for k in wanted if k not in listing]
    if missing:
        raise ValueError(f"the CMF listing lacks the months {missing[:6]}: a gap in the monthly files is never skipped")
    old = {r["name"]: r for r in json.loads((folder / PROVENANCE).read_text(encoding="utf-8"))} if (folder / PROVENANCE).exists() else {}
    rows = []
    for key in wanted:
        name = file_name(key)
        path = folder / name
        if present and name in old and path.exists() and sha256_of(path) == old[name]["sha256"]:
            rows.append(old[name])
            continue
        path.write_bytes(download(listing[key]))
        row = {"name": name, "url": listing[key], "bytes": path.stat().st_size, "sha256": sha256_of(path), "retrieved": when}
        if listing[key] in printed:
            row["page_label"] = printed[listing[key]]
        rows.append(row)
    (folder / PROVENANCE).write_text(json.dumps(rows, indent=1), encoding="utf-8", newline="\n")
    return rows


def load_provenance(data_root: str | Path) -> list[dict[str, Any]]:
    """The provenance record with every file's size and hash recomputed: a file that differs from its record, or is absent, is refused."""
    folder = Path(data_root) / "raw" / FOLDER
    side = folder / PROVENANCE
    if not side.exists():
        raise FileNotFoundError(f"{side}: not fetched; run `python -m pipeline.io.cmf fetch --data-root {data_root}` from data-pipeline/")
    rows = json.loads(side.read_text(encoding="utf-8"))
    for r in rows:
        path = folder / r["name"]
        if not path.exists():
            raise FileNotFoundError(f"{path}: not in the data root; fetch it from {r['url']}")
        if path.stat().st_size != r["bytes"] or sha256_of(path) != r["sha256"]:
            raise ValueError(f"{path}: differs from its provenance record (sha256 {sha256_of(path)})")
    return rows


# ---------------------------------------------------------------------------------------------------------------- reading

#: the portfolios the satellites read, in the CMF's own names
PORTFOLIOS = ("commercial", "housing", "consumer")
#: the account of each item and portfolio in each span of months: (first month, last month or None, {item: {portfolio: account}}).
#: ``loans`` and ``stock`` come from the balance file (``b1``), ``expense`` from the income statement (``r1``, cumulative within the year),
#: ``writeoffs`` from the complementary information (``c1``, cumulative within the year). The stock of provisions changes account in 2011-01 and
#: the loans, the stock, the expense and the write-offs again in 2022-01 (the IFRS 9 chart); the by-portfolio expense exists from 2012-01 only.
ACCOUNTS: tuple[tuple[str, str | None, dict[str, dict[str, str]]], ...] = (
    ("2008-01", "2010-12", {
        "loans": {"commercial": "1302000", "housing": "1304000", "consumer": "1305000"},
        "stock": {"commercial": "1309001", "housing": "1309002", "consumer": "1309003"},
        "writeoffs": {"commercial": "8133000", "housing": "8134000", "consumer": "8135000"}}),
    ("2011-01", "2011-12", {
        "loans": {"commercial": "1302000", "housing": "1304000", "consumer": "1305000"},
        "stock": {"commercial": "1309100", "housing": "1309200", "consumer": "1309300"},
        "writeoffs": {"commercial": "8133000", "housing": "8134000", "consumer": "8135000"}}),
    ("2012-01", "2021-12", {
        "loans": {"commercial": "1302000", "housing": "1304000", "consumer": "1305000"},
        "stock": {"commercial": "1309100", "housing": "1309200", "consumer": "1309300"},
        "expense": {"commercial": "4500101", "housing": "4500111", "consumer": "4500112"},
        "writeoffs": {"commercial": "8133000", "housing": "8134000", "consumer": "8135000"}}),
    ("2022-01", None, {
        "loans": {"commercial": "145000000", "housing": "146000000", "consumer": "148000000"},
        "stock": {"commercial": "149500100", "housing": "149600100", "consumer": "149700100"},
        "expense": {"commercial": "471200100", "housing": "471300100", "consumer": "471400100"},
        "writeoffs": {"commercial": "813200000", "housing": "813300000", "consumer": "813400000"}}),
)
#: the file of each item (the prefix of ``<prefix><YYYYMM><institution>.txt``)
FILES = {"loans": "b1", "stock": "b1", "expense": "r1", "writeoffs": "c1"}
#: the words the plan of accounts must carry in the name of an account, by portfolio (checked against the zip's own plan, where it has one)
NAME_WORDS = {"commercial": "comercial", "housing": "vivienda", "consumer": "consumo"}
#: the unit of an amount in each chart, as a divisor to CLP millions: the 2008 chart is in millions, the 2022 chart in pesos
UNIT_DIVISOR = {"mid-2008": 1.0, "ifrs9-2022": 1.0e6}
_FILE = re.compile(r"(?:^|/)(?P<kind>[bBcCrR][12])(?P<ym>\d{6})(?P<inst>\d{3})\.txt$", re.IGNORECASE)


def chart_of(key: str) -> str:
    """The account chart of a month: ``old-2001`` (before 2008-01, no by-portfolio provisions or write-offs), ``mid-2008`` or ``ifrs9-2022``."""
    return "old-2001" if key < "2008-01" else "mid-2008" if key < "2022-01" else "ifrs9-2022"


def accounts_of(key: str) -> dict[str, dict[str, str]]:
    """The accounts by item and portfolio of a month; refused before 2008-01, where the files do not hold them."""
    for first, last, accounts in ACCOUNTS:
        if key >= first and (last is None or key <= last):
            return accounts
    raise ValueError(f"{key}: the CMF files before 2008-01 hold the stock of provisions, the expense and the write-offs for the whole book only, not by portfolio")


def _amounts(line: str) -> list[float]:
    """The amounts of a row after its account code: ``0000053081338,00`` (decimal comma) or ``000053126250710497`` (integer pesos)."""
    return [float(x.strip().replace(",", ".")) for x in line.split("\t")[1:] if x.strip()]


def institutions(names: list[str], key: str) -> list[str]:
    """The institution codes that have a consolidated balance file in the month's zip, system total included, in code order."""
    ym = key.replace("-", "")
    out = set()
    for n in names:
        m = _FILE.search(n)
        if m and m["kind"].lower() == "b1" and m["ym"] == ym:
            out.add(m["inst"])
    return sorted(out)


def read_month(path: str | Path, key: str, institution: str | None = None) -> dict[str, dict[str, dict[str, float | None]]]:
    """``{institution: {item: {portfolio: CLP millions}}}`` of one month's zip for the accounts of ``accounts_of(key)``.

    The balance and income-statement amounts are the sum of the four currency columns; the stock of provisions is returned as a positive magnitude
    (the file holds it negative) and the expense as a positive cost (the file holds it negative). An account the file does not list is ``None``,
    never zero. A zip that holds no file of the month is refused."""
    import zipfile

    accounts = accounts_of(key)
    div = UNIT_DIVISOR[chart_of(key)]
    ym = key.replace("-", "")
    out: dict[str, dict[str, dict[str, float | None]]] = {}
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        files: dict[tuple[str, str], str] = {}
        for n in names:
            m = _FILE.search(n)
            if m and m["ym"] == ym:
                files[(m["kind"].lower(), m["inst"])] = n
        insts = [i for (k, i) in files if k == "b1"] if institution is None else [institution]
        if not insts:
            raise ValueError(f"{path}: no consolidated balance file of {key}")
        for inst in sorted(set(insts)):
            row: dict[str, dict[str, float | None]] = {}
            for item, by_port in accounts.items():
                f = files.get((FILES[item], inst))
                table: dict[str, list[float]] = {}
                if f is not None:
                    for line in z.read(f).decode("latin-1").splitlines()[1:]:
                        code = line.split("\t", 1)[0].strip()
                        if code:
                            table[code] = _amounts(line)
                row[item] = {}
                for port, code in by_port.items():
                    vals = table.get(code)
                    if vals is None:
                        row[item][port] = None
                        continue
                    total = sum(vals) / div
                    row[item][port] = -total if item in ("stock", "expense") else total
            out[inst] = row
    return out


def plan_names(path: str | Path, key: str) -> dict[str, str]:
    """The name of each account of the month's plan of accounts, where the zip has one (``PLAN-CTAS.TXT`` from 2011 on); empty otherwise."""
    import zipfile

    with zipfile.ZipFile(path) as z:
        plan = [n for n in z.namelist() if n.upper().endswith("PLAN-CTAS.TXT")]
        if not plan:
            return {}
        out = {}
        for line in z.read(plan[0]).decode("latin-1").splitlines():
            p = line.split("\t")
            if len(p) >= 4:
                out[p[2].strip()] = p[3].strip()
        return out


def check_names(path: str | Path, key: str) -> list[str]:
    """The accounts of the month whose name in the zip's plan does not carry the portfolio's word (an empty list when the plan agrees or there is none)."""
    names = plan_names(path, key)
    if not names:
        return []
    bad = []
    for item, by_port in accounts_of(key).items():
        for port, code in by_port.items():
            name = names.get(code, "")
            if NAME_WORDS[port] not in name.lower():
                bad.append(f"{key} {item} {port} {code}: {name!r}")
    return bad


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="pipeline.io.cmf", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)
    f = sub.add_parser("fetch", help="fetch the monthly zips")
    f.add_argument("--data-root", required=True)
    f.add_argument("--first", default=FIRST)
    f.add_argument("--last", required=True, help="last month, YYYY-MM")
    args = ap.parse_args(argv)
    rows = fetch(args.data_root, args.last, args.first)
    print(f"{len(rows)} zips, {sum(r['bytes'] for r in rows):,} bytes in {FOLDER}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
