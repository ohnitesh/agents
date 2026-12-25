"""Check that the PostgreSQL monitoring queries in sql-optimization-patterns name real columns.

Nothing is executed. The column lists come from the PostgreSQL documentation
(pg_stat_statements, pg_stat_all_tables and pg_stat_all_indexes). Each holds part of
its view, without the columns that only newer versions have.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
_SKILL = _ROOT / "plugins/developer-essentials/skills/sql-optimization-patterns/SKILL.md"

_COLUMNS = {
    "pg_stat_statements": {
        "userid",
        "dbid",
        "queryid",
        "query",
        "calls",
        "rows",
        "total_exec_time",
        "min_exec_time",
        "max_exec_time",
        "mean_exec_time",
        "stddev_exec_time",
    },
    "pg_stat_user_tables": {
        "relid",
        "schemaname",
        "relname",
        "seq_scan",
        "seq_tup_read",
        "idx_scan",
        "idx_tup_fetch",
        "n_tup_ins",
        "n_tup_upd",
        "n_tup_del",
        "n_live_tup",
        "n_dead_tup",
    },
    "pg_stat_user_indexes": {
        "relid",
        "indexrelid",
        "schemaname",
        "relname",
        "indexrelname",
        "idx_scan",
        "idx_tup_read",
        "idx_tup_fetch",
    },
}
_FUNCTIONS = {"pg_relation_size"}


def _monitoring_queries() -> list[str]:
    match = re.search(
        r"^## Monitoring Queries\n\n```sql\n(.*?)\n```",
        _SKILL.read_text(encoding="utf-8"),
        re.MULTILINE | re.DOTALL,
    )
    assert match is not None, f"Missing SQL example under ## Monitoring Queries in {_SKILL}"
    body = re.sub(r"--.*$", "", match.group(1), flags=re.MULTILINE)
    return [query.strip() for query in body.split(";") if query.strip()]


def _view(query: str) -> str:
    match = re.search(r"\bFROM (\w+)", query)
    assert match is not None and match[1] in _COLUMNS, f"Unexpected view in: {query}"
    return match[1]


def _unknown_columns(query: str) -> set[str]:
    """The lowercase names in one query that its view does not have."""
    view = _view(query)
    names = set(re.findall(r"\b[a-z_][a-z0-9_]*\b", re.sub(r"\bAS \w+", "", query)))
    return names - _COLUMNS[view] - _FUNCTIONS - {view}


def test_monitoring_queries_cover_the_three_views() -> None:
    views = [_view(query) for query in _monitoring_queries()]
    assert views == ["pg_stat_statements", "pg_stat_user_tables", "pg_stat_user_indexes"]


def test_monitoring_queries_use_columns_the_views_have() -> None:
    unknown = {query: _unknown_columns(query) for query in _monitoring_queries()}
    assert not any(unknown.values()), unknown


@pytest.mark.parametrize(
    ("query", "unknown"),
    [
        ("SELECT query, total_time FROM pg_stat_statements ORDER BY mean_time DESC", 2),
        ("SELECT schemaname, tablename FROM pg_stat_user_tables WHERE seq_scan > 0", 1),
        ("SELECT tablename, indexname FROM pg_stat_user_indexes WHERE idx_scan = 0", 2),
        ("SELECT seq_tup_read / seq_scan AS avg_read FROM pg_stat_user_tables", 0),
        ("SELECT relname FROM pg_stat_user_indexes ORDER BY pg_relation_size(indexrelid)", 0),
    ],
)
def test_unknown_column_is_reported(query: str, unknown: int) -> None:
    assert len(_unknown_columns(query)) == unknown
