"""Profile CSV files and SQLite databases: column types, nulls, distinct values,
min/max, top values, sample rows and simple data patterns.

Standard library only. CSV files are streamed row by row and never loaded in
full. SQLite databases are opened read-only; statistics use the first
``STATS_SAMPLE_ROWS`` rows of each table.

Limits (for bounded memory and time):
- distinct counting keeps at most ``DISTINCT_CAP`` distinct values per column;
- correlations use at most the first ``CORR_MAX_COLUMNS`` columns and the first
  ``CORR_MAX_ROWS`` rows.
"""

from __future__ import annotations

import csv
import datetime as _dt
import math
import re
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

DISTINCT_CAP = 100_000
STATS_SAMPLE_ROWS = 1000
CORR_MAX_COLUMNS = 30
CORR_MAX_ROWS = 50_000
CORR_THRESHOLD = 0.9
NULL_RATIO_THRESHOLD = 0.5
TOP_N = 3
SNIFF_BYTES = 4096

NULL_TOKENS = frozenset({"", "null", "none", "na", "n/a", "nan"})
BOOL_TOKENS = frozenset({"true", "false", "yes", "no"})
_INT_RE = re.compile(r"[+-]?\d+")
_FLOAT_RE = re.compile(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?")
_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?)?")


@dataclass
class ColumnProfile:
    name: str
    inferred_type: str  # integer, float, date, boolean or text
    non_null_count: int
    null_count: int
    distinct_count: int
    distinct_capped: bool = False
    min_value: str | None = None
    max_value: str | None = None
    top_values: list[tuple[str, int]] = field(default_factory=list)
    monotonic: bool = False  # strictly increasing (numeric or date only)


@dataclass
class Correlation:
    column_a: str
    column_b: str
    r: float
    n: int


@dataclass
class TableProfile:
    name: str
    row_count: int
    stats_rows: int
    columns: list[ColumnProfile]
    sample_rows: list[list[str | None]]
    correlations: list[Correlation] = field(default_factory=list)


@dataclass
class DataProfile:
    source: str
    kind: str  # "csv" or "sqlite"
    tables: list[TableProfile]


def _parse_date(value: str) -> _dt.datetime | None:
    if _DATE_RE.fullmatch(value) is None:
        return None
    try:
        return _dt.datetime.fromisoformat(value)
    except ValueError:
        return None


def _fmt_number(value: float, integer: bool) -> str:
    return str(int(value)) if integer else f"{value:g}"


class _ColumnState:
    """Streaming accumulator for one column."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.nulls = 0
        self.nonnull = 0
        self.counts: dict[str, int] = {}
        self.capped = False
        self.can_bool = True
        self.can_int = True
        self.can_float = True
        self.can_date = True
        self.fmin: float | None = None
        self.fmax: float | None = None
        self.dmin: _dt.datetime | None = None
        self.dmax: _dt.datetime | None = None
        self.prev_f: float | None = None
        self.prev_d: _dt.datetime | None = None
        self.inc_f = True
        self.inc_d = True

    def add(self, value: str | None) -> float | None:
        """Feed one value. Returns its float value if it is numeric, else None."""
        if value is None:
            self.nulls += 1
            return None
        v = value.strip()
        self.nonnull += 1
        if v in self.counts:
            self.counts[v] += 1
        elif len(self.counts) < DISTINCT_CAP:
            self.counts[v] = 1
        else:
            self.capped = True

        if v.lower() not in BOOL_TOKENS:
            self.can_bool = False
        is_int = _INT_RE.fullmatch(v) is not None
        is_float = is_int or _FLOAT_RE.fullmatch(v) is not None
        if not is_int:
            self.can_int = False
        if not is_float:
            self.can_float = False
        date_val = _parse_date(v)
        if date_val is None:
            self.can_date = False

        x: float | None = None
        if is_float:
            x = float(v)
            self.fmin = x if self.fmin is None or x < self.fmin else self.fmin
            self.fmax = x if self.fmax is None or x > self.fmax else self.fmax
            if self.prev_f is not None and x <= self.prev_f:
                self.inc_f = False
            self.prev_f = x
        if date_val is not None:
            self.dmin = date_val if self.dmin is None or date_val < self.dmin else self.dmin
            self.dmax = date_val if self.dmax is None or date_val > self.dmax else self.dmax
            if self.prev_d is not None and date_val <= self.prev_d:
                self.inc_d = False
            self.prev_d = date_val
        return x

    def finish(self) -> ColumnProfile:
        if self.nonnull == 0:
            kind = "text"
        elif self.can_bool:
            kind = "boolean"
        elif self.can_int:
            kind = "integer"
        elif self.can_float:
            kind = "float"
        elif self.can_date:
            kind = "date"
        else:
            kind = "text"

        min_value = max_value = None
        monotonic = False
        if kind in ("integer", "float") and self.fmin is not None:
            integer = kind == "integer"
            min_value = _fmt_number(self.fmin, integer)
            max_value = _fmt_number(self.fmax, integer)
            monotonic = self.inc_f and self.nonnull >= 3
        elif kind == "date" and self.dmin is not None:
            min_value = self.dmin.isoformat(sep=" ")
            max_value = self.dmax.isoformat(sep=" ")
            monotonic = self.inc_d and self.nonnull >= 3

        top = sorted(self.counts.items(), key=lambda kv: (-kv[1], kv[0]))[:TOP_N]
        return ColumnProfile(
            name=self.name,
            inferred_type=kind,
            non_null_count=self.nonnull,
            null_count=self.nulls,
            distinct_count=len(self.counts),
            distinct_capped=self.capped,
            min_value=min_value,
            max_value=max_value,
            top_values=top,
            monotonic=monotonic,
        )


def _pearson(n: int, sx: float, sy: float, sxx: float, syy: float, sxy: float) -> float | None:
    if n < 3:
        return None
    vx = n * sxx - sx * sx
    vy = n * syy - sy * sy
    if vx <= 1e-9 * max(1.0, n * sxx) or vy <= 1e-9 * max(1.0, n * syy):
        return None  # constant column: correlation undefined
    r = (n * sxy - sx * sy) / math.sqrt(vx * vy)
    return max(-1.0, min(1.0, r))


class _TableAccumulator:
    """Streaming accumulator for one table (a list of columns plus pair sums)."""

    def __init__(self, headers: list[str], sample_rows: int) -> None:
        self.columns = [_ColumnState(h) for h in headers]
        self.sample_limit = sample_rows
        self.samples: list[list[str | None]] = []
        self.stats_rows = 0
        # (i, j) -> [n, sum_x, sum_y, sum_xx, sum_yy, sum_xy]
        self.pair_sums: dict[tuple[int, int], list[float]] = {}

    def add_row(self, values: list[str | None]) -> None:
        width = len(self.columns)
        values = (list(values) + [None] * width)[:width]
        self.stats_rows += 1
        if len(self.samples) < self.sample_limit:
            self.samples.append(values)

        floats = [col.add(v) for col, v in zip(self.columns, values)]
        if self.stats_rows > CORR_MAX_ROWS:
            return
        nums = [
            (i, floats[i])
            for i in range(min(width, CORR_MAX_COLUMNS))
            if floats[i] is not None and self.columns[i].can_float
        ]
        for a in range(len(nums)):
            i, x = nums[a]
            for b in range(a + 1, len(nums)):
                j, y = nums[b]
                s = self.pair_sums.get((i, j))
                if s is None:
                    s = self.pair_sums[(i, j)] = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
                s[0] += 1
                s[1] += x
                s[2] += y
                s[3] += x * x
                s[4] += y * y
                s[5] += x * y

    def finish(self, name: str, row_count: int) -> TableProfile:
        cols = [c.finish() for c in self.columns]
        correlations: list[Correlation] = []
        numeric = {i for i, c in enumerate(cols) if c.inferred_type in ("integer", "float")}
        for (i, j), (n, sx, sy, sxx, syy, sxy) in sorted(self.pair_sums.items()):
            if i not in numeric or j not in numeric:
                continue
            r = _pearson(int(n), sx, sy, sxx, syy, sxy)
            if r is not None:
                correlations.append(Correlation(cols[i].name, cols[j].name, r, int(n)))
        return TableProfile(
            name=name,
            row_count=row_count,
            stats_rows=self.stats_rows,
            columns=cols,
            sample_rows=self.samples,
            correlations=correlations,
        )


def _csv_value(raw: str | None) -> str | None:
    if raw is None:
        return None
    s = raw.strip()
    return None if s.lower() in NULL_TOKENS else s


def _sniff_delimiter(head: str) -> str:
    try:
        return csv.Sniffer().sniff(head, delimiters=",;\t|").delimiter
    except csv.Error:
        return ","


def _profile_csv_file(path: Path, encoding: str, sample_rows: int) -> TableProfile:
    with open(path, newline="", encoding=encoding) as fh:
        delimiter = _sniff_delimiter(fh.read(SNIFF_BYTES))
    with open(path, newline="", encoding=encoding) as fh:
        reader = csv.reader(fh, delimiter=delimiter)
        header_row = next(reader, None)
        if header_row is None:
            acc = _TableAccumulator([], sample_rows)
            return acc.finish(path.stem, 0)
        headers = [h.strip() or f"column_{i + 1}" for i, h in enumerate(header_row)]
        acc = _TableAccumulator(headers, sample_rows)
        for row in reader:
            if not row:
                continue
            acc.add_row([_csv_value(v) for v in row[: len(headers)]])
    return acc.finish(path.stem, acc.stats_rows)


def profile_csv(path: str | Path, sample_rows: int = 5) -> DataProfile:
    """Profile a CSV file. The delimiter is sniffed; UTF-8 (with BOM) is tried
    first, then cp1252. The file is streamed, never loaded in full."""
    p = Path(path)
    try:
        table = _profile_csv_file(p, "utf-8-sig", sample_rows)
    except UnicodeDecodeError:
        table = _profile_csv_file(p, "cp1252", sample_rows)
    return DataProfile(source=str(p), kind="csv", tables=[table])


def _quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _sqlite_value(v: object) -> str | None:
    if v is None:
        return None
    if isinstance(v, (bytes, bytearray, memoryview)):
        return f"<blob {len(bytes(v))} bytes>"
    return str(v)


def profile_sqlite(path: str | Path, sample_rows: int = 5) -> DataProfile:
    """Profile every user table of a SQLite database, opened read-only.
    Statistics use the first ``STATS_SAMPLE_ROWS`` rows of each table."""
    p = Path(path).resolve()
    conn = sqlite3.connect(p.as_uri() + "?mode=ro", uri=True)
    try:
        names = [
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' "
                "AND substr(name, 1, 7) <> 'sqlite_' ORDER BY name"
            )
        ]
        tables: list[TableProfile] = []
        for name in names:
            q = _quote_ident(name)
            row_count = conn.execute(f"SELECT COUNT(*) FROM {q}").fetchone()[0]
            cur = conn.execute(f"SELECT * FROM {q} LIMIT ?", (STATS_SAMPLE_ROWS,))
            headers = [d[0] for d in (cur.description or [])]
            acc = _TableAccumulator(headers, sample_rows)
            for row in cur:
                acc.add_row([_sqlite_value(v) for v in row])
            tables.append(acc.finish(name, row_count))
    finally:
        conn.close()
    return DataProfile(source=str(p), kind="sqlite", tables=tables)


def detect_patterns(profile: DataProfile) -> list[str]:
    """Return short human-readable findings (Portuguese)."""
    findings: list[str] = []
    multi = len(profile.tables) > 1
    for table in profile.tables:
        prefix = f"[{table.name}] " if multi else ""
        for col in table.columns:
            if col.distinct_count == 1 and col.non_null_count > 0 and not col.distinct_capped:
                value = col.top_values[0][0] if col.top_values else ""
                findings.append(f"{prefix}Coluna '{col.name}' é constante (valor '{value}').")
            total = table.stats_rows
            if total and col.null_count / total > NULL_RATIO_THRESHOLD:
                pct = 100 * col.null_count / total
                findings.append(f"{prefix}Coluna '{col.name}' tem {pct:.0f}% de valores nulos.")
            if col.monotonic:
                findings.append(f"{prefix}Coluna '{col.name}' é estritamente crescente.")
        for corr in table.correlations:
            if abs(corr.r) >= CORR_THRESHOLD:
                findings.append(
                    f"{prefix}Colunas '{corr.column_a}' e '{corr.column_b}' são fortemente "
                    f"correlacionadas (r = {corr.r:.2f}, {corr.n} linhas)."
                )
    return findings


def _md_cell(value: object, limit: int = 80) -> str:
    text = "" if value is None else str(value)
    text = text.replace("\r", " ").replace("\n", " ").replace("|", "\\|")
    return text if len(text) <= limit else text[: limit - 1] + "…"


def profile_to_markdown(profile: DataProfile) -> str:
    """Render a profile as a Markdown document titled PATTERNS (suitable for PATTERNS.md)."""
    lines = [
        "# PATTERNS",
        "",
        f"Fonte: `{_md_cell(profile.source, 200)}` ({profile.kind})",
        "",
        "## Padrões",
        "",
    ]
    findings = detect_patterns(profile)
    if findings:
        lines += [f"- {f}" for f in findings]
    else:
        lines.append("- Nenhum padrão relevante encontrado.")
    lines.append("")

    for table in profile.tables:
        lines += [
            f"## Tabela: {_md_cell(table.name)}",
            "",
            f"- Linhas: {table.row_count}",
            f"- Linhas usadas nas estatísticas: {table.stats_rows}",
            "",
        ]
        for col in table.columns:
            distinct = f"{col.distinct_count}" + (" (limite atingido)" if col.distinct_capped else "")
            top = ", ".join(f"{_md_cell(v)} ({n})" for v, n in col.top_values)
            rows = [
                ("Tipo", col.inferred_type),
                ("Não nulos", col.non_null_count),
                ("Nulos", col.null_count),
                ("Distintos", distinct),
                ("Mínimo", col.min_value or ""),
                ("Máximo", col.max_value or ""),
                ("Mais frequentes", top),
                ("Estritamente crescente", "sim" if col.monotonic else "não"),
            ]
            lines += [
                f"### Coluna: {_md_cell(col.name)}",
                "",
                "| Propriedade | Valor |",
                "| --- | --- |",
            ]
            lines += [f"| {k} | {_md_cell(v)} |" for k, v in rows]
            lines.append("")

        if table.columns and table.sample_rows:
            lines += [
                "### Amostra de linhas",
                "",
                "| " + " | ".join(_md_cell(c.name) for c in table.columns) + " |",
                "| " + " | ".join("---" for _ in table.columns) + " |",
            ]
            for row in table.sample_rows:
                lines.append("| " + " | ".join(_md_cell(v) for v in row) + " |")
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"
