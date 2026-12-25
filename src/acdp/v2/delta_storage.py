"""Lean Silver Delta Lake storage with ACID MERGE, Schema Enforcement, and Time Travel (TASK-FIN-01 / DIR-027).

Runs pure Python/Rust ``delta-rs`` (``deltalake``) over Cloudflare R2 or local paths
without Spark or JVM dependencies. Imports ``deltalake`` lazily so base CI without
optional ``pipeline`` extras remains unaffected (DIR-026).
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import UTC, datetime
from typing import Any

import pyarrow as pa

from acdp.config import settings
from acdp.v2.schemas import (
    Competition,
    compute_competition_key,
    normalize_canonical_url,
)

SILVER_DELTA_SCHEMA = pa.schema(
    [
        pa.field("competition_key", pa.string(), nullable=False),
        pa.field("name", pa.string(), nullable=False),
        pa.field("canonical_url", pa.string(), nullable=False),
        pa.field("source_url", pa.string(), nullable=True),
        pa.field("registration_status", pa.string(), nullable=False),
        pa.field("registration_deadline", pa.string(), nullable=True),
        pa.field("season_year", pa.int32(), nullable=True),
        pa.field("business_hash", pa.string(), nullable=False),
        pa.field("payload_json", pa.string(), nullable=False),
        pa.field("updated_at", pa.string(), nullable=False),
    ]
)

_REQUIRED_NON_EMPTY_FIELDS = ("competition_key", "name", "canonical_url", "registration_status", "business_hash", "payload_json", "updated_at")
_VOLATILE_PAYLOAD_KEYS = frozenset({"extracted_at", "bronze_key", "extractor_model", "schema_version"})


def _require_deltalake() -> tuple[Any, Any, Any]:
    """Import deltalake lazily to keep base runtime/CI free of heavy pipeline extras."""
    try:
        from deltalake import DeltaTable, write_deltalake
        from deltalake.exceptions import TableNotFoundError
    except ImportError as exc:
        raise RuntimeError(
            "deltalake is not installed. Run `uv sync --extra pipeline` to use Silver Delta Lake."
        ) from exc
    return DeltaTable, write_deltalake, TableNotFoundError


def default_silver_delta_uri() -> str:
    """Return default Cloudflare R2 Delta table URI for Silver competitions."""
    bucket = (settings.bucket_name or "acdp-lakehouse").strip().strip("/")
    return f"s3://{bucket}/silver/delta/competitions"


def build_r2_storage_options() -> dict[str, str]:
    """Build S3/R2 storage options for delta-rs using conditional writes (no unsafe rename)."""
    endpoint = (settings.aws_endpoint_url or "").strip().rstrip("/")
    if endpoint and "://" not in endpoint:
        endpoint = f"https://{endpoint}"
    return {
        "AWS_ACCESS_KEY_ID": settings.aws_access_key_id,
        "AWS_SECRET_ACCESS_KEY": settings.aws_secret_access_key,
        "AWS_ENDPOINT_URL": endpoint,
        "AWS_REGION": "auto",
        "AWS_S3_ALLOW_UNSAFE_RENAME": "false",
        "AWS_CONDITIONAL_PUT": "etag",
    }


def _resolve_storage_options(table_uri: str, storage_options: dict[str, str] | None) -> dict[str, str] | None:
    if storage_options is not None:
        return storage_options
    if table_uri.startswith("s3://"):
        return build_r2_storage_options()
    return None


def compute_business_hash(comp: Competition) -> str:
    """Compute deterministic SHA-256 over canonical business fields (excluding volatile ingestion metadata)."""
    payload = comp.model_dump(mode="json")
    for volatile_key in _VOLATILE_PAYLOAD_KEYS:
        payload.pop(volatile_key, None)
    canonical_json = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()


def _competition_to_delta_row(comp: Competition, now_iso: str) -> dict[str, Any]:
    canonical_url = normalize_canonical_url(comp.url, comp.name)
    comp_key = comp.competition_key or compute_competition_key(canonical_url, season_year=comp.season_year)
    enriched = comp.model_copy(
        update={
            "competition_key": comp_key,
            "url": canonical_url,
            "source_url": comp.source_url or canonical_url,
        }
    )
    return {
        "competition_key": comp_key,
        "name": enriched.name.strip(),
        "canonical_url": canonical_url,
        "source_url": enriched.source_url,
        "registration_status": enriched.registration_status,
        "registration_deadline": enriched.registration_deadline,
        "season_year": enriched.season_year,
        "business_hash": compute_business_hash(enriched),
        "payload_json": enriched.model_dump_json(),
        "updated_at": now_iso,
    }


def enforce_delta_schema(rows: list[dict[str, Any]]) -> pa.Table:
    """Validate rows against SILVER_DELTA_SCHEMA and reject missing/extra fields or null violations."""
    expected_cols = set(SILVER_DELTA_SCHEMA.names)
    for idx, row in enumerate(rows):
        extra = set(row.keys()) - expected_cols
        if extra:
            raise ValueError(f"Row {idx} contains unapproved Delta columns: {sorted(extra)}")
        for req_col in _REQUIRED_NON_EMPTY_FIELDS:
            val = row.get(req_col)
            if not isinstance(val, str) or not val.strip():
                raise ValueError(f"Row {idx} violates non-null/non-empty contract for '{req_col}'.")
        season_year = row.get("season_year")
        if season_year is not None and not isinstance(season_year, int):
            raise ValueError(f"Row {idx} 'season_year' must be int or None, got {type(season_year).__name__}.")
    return pa.Table.from_pylist(rows, schema=SILVER_DELTA_SCHEMA)


def write_or_merge_competitions(
    table_uri: str,
    competitions: list[Competition],
    storage_options: dict[str, str] | None = None,
    *,
    replace_all: bool = False,
) -> dict[str, Any]:
    """Create, overwrite (clean rebuild), or ACID-MERGE validated Competition records into a Silver Delta table."""
    if not competitions:
        raise ValueError("Cannot commit an empty competitions batch to Silver Delta table.")

    DeltaTable, write_deltalake, TableNotFoundError = _require_deltalake()
    opts = _resolve_storage_options(table_uri, storage_options)
    now_iso = datetime.now(UTC).isoformat()

    dedup_rows: dict[str, dict[str, Any]] = {}
    for comp in competitions:
        row = _competition_to_delta_row(comp, now_iso)
        ckey = row["competition_key"]
        existing = dedup_rows.get(ckey)
        if existing is not None:
            if existing["business_hash"] != row["business_hash"]:
                raise ValueError(f"Conflicting duplicate competition_key '{ckey}' within same batch.")
            continue
        dedup_rows[ckey] = row

    source_rows = list(dedup_rows.values())
    source_table = enforce_delta_schema(source_rows)

    if replace_all:
        write_deltalake(
            table_uri,
            source_table,
            mode="overwrite",
            schema_mode="overwrite",
            storage_options=opts,
        )
        dt_replaced = DeltaTable(table_uri, storage_options=opts)
        return {
            "table_uri": table_uri,
            "version": int(dt_replaced.version()),
            "inserted": len(source_rows),
            "updated": 0,
            "unchanged": 0,
            "total_rows": len(source_rows),
            "committed": True,
            "mode": "overwrite",
        }

    try:
        dt = DeltaTable(table_uri, storage_options=opts)
    except TableNotFoundError:
        write_deltalake(table_uri, source_table, mode="error", storage_options=opts)
        dt_created = DeltaTable(table_uri, storage_options=opts)
        return {
            "table_uri": table_uri,
            "version": int(dt_created.version()),
            "inserted": len(source_rows),
            "updated": 0,
            "unchanged": 0,
            "total_rows": len(source_rows),
            "committed": True,
        }

    existing_rows = dt.to_pyarrow_table(columns=["competition_key", "business_hash"]).to_pylist()
    existing_hashes = {r["competition_key"]: r["business_hash"] for r in existing_rows}

    inserted = 0
    updated = 0
    unchanged = 0
    for row in source_rows:
        prev_hash = existing_hashes.get(row["competition_key"])
        if prev_hash is None:
            inserted += 1
        elif prev_hash != row["business_hash"]:
            updated += 1
        else:
            unchanged += 1

    if inserted == 0 and updated == 0:
        return {
            "table_uri": table_uri,
            "version": int(dt.version()),
            "inserted": 0,
            "updated": 0,
            "unchanged": unchanged,
            "total_rows": len(existing_hashes),
            "committed": False,
        }

    (
        dt.merge(
            source=source_table,
            predicate="t.competition_key = s.competition_key",
            source_alias="s",
            target_alias="t",
            merge_schema=False,
        )
        .when_matched_update_all(predicate="s.business_hash <> t.business_hash")
        .when_not_matched_insert_all()
        .execute()
    )
    dt_after = DeltaTable(table_uri, storage_options=opts)
    total_rows = int(dt_after.to_pyarrow_table(columns=["competition_key"]).num_rows)
    return {
        "table_uri": table_uri,
        "version": int(dt_after.version()),
        "inserted": inserted,
        "updated": updated,
        "unchanged": unchanged,
        "total_rows": total_rows,
        "committed": True,
    }


def read_competitions_from_delta(
    table_uri: str,
    version: int | None = None,
    storage_options: dict[str, str] | None = None,
) -> list[Competition]:
    """Read Competition models from the latest or a historical Silver Delta snapshot (Time Travel)."""
    DeltaTable, _, _ = _require_deltalake()
    opts = _resolve_storage_options(table_uri, storage_options)
    dt = DeltaTable(table_uri, version=version, storage_options=opts)
    arrow_tbl = dt.to_pyarrow_table(columns=["competition_key", "payload_json"])
    records = arrow_tbl.to_pylist()
    records.sort(key=lambda r: str(r.get("competition_key") or ""))
    return [Competition.model_validate_json(r["payload_json"]) for r in records]


def get_delta_history(
    table_uri: str,
    limit: int = 10,
    storage_options: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Return commit history entries (version, timestamp, operation, metrics) for a Silver Delta table."""
    DeltaTable, _, _ = _require_deltalake()
    opts = _resolve_storage_options(table_uri, storage_options)
    dt = DeltaTable(table_uri, storage_options=opts)
    return list(dt.history(limit=limit))


def compare_delta_versions(
    table_uri: str,
    from_version: int,
    to_version: int,
    storage_options: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Diff two Silver Delta snapshots by competition_key and business_hash."""
    DeltaTable, _, _ = _require_deltalake()
    opts = _resolve_storage_options(table_uri, storage_options)

    dt_a = DeltaTable(table_uri, version=from_version, storage_options=opts)
    dt_b = DeltaTable(table_uri, version=to_version, storage_options=opts)

    map_a = {
        r["competition_key"]: r
        for r in dt_a.to_pyarrow_table(
            columns=["competition_key", "name", "registration_status", "registration_deadline", "business_hash"]
        ).to_pylist()
    }
    map_b = {
        r["competition_key"]: r
        for r in dt_b.to_pyarrow_table(
            columns=["competition_key", "name", "registration_status", "registration_deadline", "business_hash"]
        ).to_pylist()
    }

    added = sorted(set(map_b) - set(map_a))
    removed = sorted(set(map_a) - set(map_b))
    changed: list[dict[str, Any]] = []
    unchanged_count = 0

    for ckey in sorted(set(map_a) & set(map_b)):
        ra, rb = map_a[ckey], map_b[ckey]
        if ra["business_hash"] != rb["business_hash"]:
            changed.append(
                {
                    "competition_key": ckey,
                    "name": rb["name"],
                    "before_status": ra["registration_status"],
                    "after_status": rb["registration_status"],
                    "before_deadline": ra["registration_deadline"],
                    "after_deadline": rb["registration_deadline"],
                }
            )
        else:
            unchanged_count += 1

    return {
        "from_version": from_version,
        "to_version": to_version,
        "added_keys": added,
        "removed_keys": removed,
        "changed": changed,
        "unchanged_count": unchanged_count,
    }


def restore_delta_version(
    table_uri: str,
    version: int,
    storage_options: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Restore a Silver Delta table to a prior version by appending a new RESTORE commit."""
    DeltaTable, _, _ = _require_deltalake()
    opts = _resolve_storage_options(table_uri, storage_options)
    dt = DeltaTable(table_uri, storage_options=opts)
    metrics = dt.restore(target=version)
    dt_after = DeltaTable(table_uri, storage_options=opts)
    return {
        "table_uri": table_uri,
        "restored_to_version": version,
        "new_version": int(dt_after.version()),
        "metrics": metrics,
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="ACDP Silver Delta Lake Management CLI (DIR-027)")
    parser.add_argument("--table-uri", default=default_silver_delta_uri(), help="Delta table URI (local or s3://)")
    sub = parser.add_subparsers(dest="command", required=True)

    p_hist = sub.add_parser("history", help="Show Delta transaction log history")
    p_hist.add_argument("--limit", type=int, default=10)

    p_insp = sub.add_parser("inspect", help="Inspect snapshot records at a version")
    p_insp.add_argument("--version", type=int, default=None)

    p_cmp = sub.add_parser("compare", help="Compare two Delta versions")
    p_cmp.add_argument("--from-version", type=int, required=True)
    p_cmp.add_argument("--to-version", type=int, required=True)

    p_rest = sub.add_parser("restore", help="Restore Silver Delta table to target version")
    p_rest.add_argument("--version", type=int, required=True)
    p_rest.add_argument("--dry-run", action="store_true")

    args = parser.parse_args(argv)

    if args.command == "history":
        print(json.dumps(get_delta_history(args.table_uri, limit=args.limit), indent=2, ensure_ascii=False, default=str))
    elif args.command == "inspect":
        comps = read_competitions_from_delta(args.table_uri, version=args.version)
        print(
            json.dumps(
                [
                    {
                        "competition_key": c.competition_key,
                        "name": c.name,
                        "registration_status": c.registration_status,
                        "registration_deadline": c.registration_deadline,
                        "url": c.url,
                    }
                    for c in comps
                ],
                indent=2,
                ensure_ascii=False,
            )
        )
    elif args.command == "compare":
        diff = compare_delta_versions(args.table_uri, args.from_version, args.to_version)
        print(json.dumps(diff, indent=2, ensure_ascii=False))
    elif args.command == "restore":
        if args.dry_run:
            comps = read_competitions_from_delta(args.table_uri, version=args.version)
            print(json.dumps({"dry_run": True, "target_version": args.version, "rows": len(comps)}, indent=2))
        else:
            print(json.dumps(restore_delta_version(args.table_uri, version=args.version), indent=2, default=str))


if __name__ == "__main__":
    main()
