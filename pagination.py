"""Deterministic pagination and allowlisted sorting helpers."""

from __future__ import annotations

from typing import Any, Iterable, Sequence

DEFAULT_LIMIT = 20
MAX_LIMIT = 100


def paginate_and_sort(
    items: Sequence[dict[str, Any]],
    *,
    limit: int = DEFAULT_LIMIT,
    cursor: int = 0,
    sort_by: str | None = None,
    sort_dir: str = "asc",
    allowed_sort_fields: Iterable[str] = (),
    max_limit: int = MAX_LIMIT,
) -> dict[str, Any]:
    """Sort and paginate a list of dict records with strict bounds and allowlisting."""
    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        raise ValueError("limit must be a positive integer")
    limit = min(limit, max_limit)

    if not isinstance(cursor, int) or isinstance(cursor, bool) or cursor < 0:
        raise ValueError("cursor must be a non-negative integer")

    direction = sort_dir.lower()
    if direction not in ("asc", "desc"):
        raise ValueError("sort_dir must be 'asc' or 'desc'")

    records = list(items)
    if sort_by is not None:
        allowed = set(allowed_sort_fields)
        if sort_by not in allowed:
            raise ValueError(f"Unsupported sort field: {sort_by}")
        records.sort(key=lambda r: (r.get(sort_by) is None, r.get(sort_by)), reverse=(direction == "desc"))

    total = len(records)
    page = records[cursor : cursor + limit]
    next_index = cursor + len(page)
    has_more = next_index < total

    return {
        "items": page,
        "meta": {
            "total": total,
            "limit": limit,
            "cursor": cursor,
            "next_cursor": next_index if has_more else None,
            "has_more": has_more,
        },
    }
