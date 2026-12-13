"""Reader for Primavera P6 XER exports (tab-delimited %T / %F / %R records).

Values are kept as the original strings; typed conversion happens in ``p6.model``
so that the source data is never altered or "cleaned" silently.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

MAX_BYTES = 60_000_000
MAX_RECORDS = 1_500_000


class XerError(ValueError):
    """Raised when the file is not a readable P6 XER export."""


@dataclass
class XerFile:
    tables: dict[str, pd.DataFrame]
    meta: dict[str, str] = field(default_factory=dict)

    def table(self, name: str) -> pd.DataFrame:
        return self.tables.get(name, pd.DataFrame())


def _decode(raw: bytes) -> str:
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def read_xer(raw: bytes) -> XerFile:
    if not raw:
        raise XerError("The file is empty.")
    if len(raw) > MAX_BYTES:
        raise XerError(f"File is larger than {MAX_BYTES // 1_000_000} MB; export a smaller project.")
    text = _decode(raw)
    if "%T\t" not in text:
        raise XerError("This does not look like a Primavera P6 XER file (no %T table markers).")

    rows: dict[str, list[list[str]]] = {}
    cols: dict[str, list[str]] = {}
    meta: dict[str, str] = {}
    current: str | None = None
    count = 0
    for line in text.splitlines():
        if not line:
            continue
        parts = line.split("\t")
        tag = parts[0]
        if tag == "%R" and current and cols.get(current):
            count += 1
            if count > MAX_RECORDS:
                raise XerError("Too many records in the XER file; export a smaller project.")
            width = len(cols[current])
            vals = parts[1 : 1 + width]
            if len(vals) < width:
                vals += [""] * (width - len(vals))
            rows[current].append(vals)
        elif tag == "%T":
            current = parts[1].strip().upper() if len(parts) > 1 else None
            if current:
                rows.setdefault(current, [])
                cols[current] = []
        elif tag == "%F" and current:
            cols[current] = [c.strip() for c in parts[1:]]
        elif tag == "%E":
            break
        elif tag == "ERMHDR":
            meta = {
                "version": parts[1] if len(parts) > 1 else "",
                "export_date": parts[2] if len(parts) > 2 else "",
                "export_type": parts[3] if len(parts) > 3 else "",
            }

    tables = {
        name: pd.DataFrame(data, columns=cols[name], dtype=object)
        for name, data in rows.items()
        if cols.get(name)
    }
    if "TASK" not in tables or tables["TASK"].empty:
        raise XerError("No activities (TASK table) were found in this XER file.")
    return XerFile(tables=tables, meta=meta)
