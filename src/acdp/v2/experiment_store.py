"""Cloudflare R2 Experiment Data Store (Zero Data Files in Git).

Synchronizes `docs/experiments/data/` (`.json` and `.jsonl`) with Cloudflare R2
(`s3://<bucket>/experiments/data/`) tracked in Git solely via a lightweight SHA-256
lockfile (`docs/experiments/data-manifest.lock.json`).

Usage:
    uv run python -m acdp.v2.experiment_store push
    uv run python -m acdp.v2.experiment_store pull --verify
    uv run python -m acdp.v2.experiment_store status --strict
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from acdp.config import AppConfig, settings

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if sys.stderr and hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATA_DIR = REPO_ROOT / "docs" / "experiments" / "data"
DEFAULT_MANIFEST_PATH = REPO_ROOT / "docs" / "experiments" / "data-manifest.lock.json"
DEFAULT_R2_PREFIX = "experiments/data"
ALLOWED_SUFFIXES = frozenset({".json", ".jsonl"})


class ExperimentArtifactEntry(BaseModel):
    """Single experiment artifact entry tracked in the SHA-256 R2 lockfile."""

    name: str
    r2_key: str
    size_bytes: int
    sha256: str


class ExperimentManifest(BaseModel):
    """Deterministic SHA-256 lockfile mapping local experiment files to Cloudflare R2."""

    version: str = "1.0"
    bucket: str
    r2_prefix: str = DEFAULT_R2_PREFIX
    updated_at_utc: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    file_count: int
    total_bytes: int
    files: list[ExperimentArtifactEntry] = Field(default_factory=list)


def compute_file_sha256(path: Path) -> str:
    """Compute hex SHA-256 digest of a file on disk."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_manifest(manifest_path: Path = DEFAULT_MANIFEST_PATH) -> ExperimentManifest:
    """Load and validate an ExperimentManifest lockfile from disk."""
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Experiment manifest lockfile not found: {manifest_path}")
    raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    return ExperimentManifest.model_validate(raw)


def save_manifest(manifest: ExperimentManifest, manifest_path: Path = DEFAULT_MANIFEST_PATH) -> None:
    """Write deterministic formatted ExperimentManifest JSON to disk."""
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps(manifest.model_dump(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def has_r2_credentials(cfg: AppConfig = settings) -> bool:
    """Return True when Cloudflare R2 endpoint, bucket, and keys are configured."""
    return bool(
        cfg.bucket_name.strip()
        and cfg.aws_endpoint_url.strip()
        and cfg.aws_access_key_id.strip()
        and cfg.aws_secret_access_key.strip()
    )


def _has_r2_credentials(cfg: AppConfig) -> bool:
    return has_r2_credentials(cfg)


def _require_r2_client(cfg: AppConfig, r2_client: Any | None) -> tuple[Any, str]:
    bucket = cfg.bucket_name.strip().strip("/")
    if r2_client is not None:
        return r2_client, bucket or "acdp-lakehouse"
    missing = [
        name
        for name, val in (
            ("BUCKET_NAME", cfg.bucket_name),
            ("AWS_ENDPOINT_URL", cfg.aws_endpoint_url),
            ("AWS_ACCESS_KEY_ID", cfg.aws_access_key_id),
            ("AWS_SECRET_ACCESS_KEY", cfg.aws_secret_access_key),
        )
        if not val.strip()
    ]
    if missing:
        raise RuntimeError(
            "Missing Cloudflare R2 credentials for experiment_store: " + ", ".join(missing)
        )
    return cfg.create_r2_client(), bucket


def _iter_experiment_files(data_dir: Path, *, exclude_checkpoints: bool = False) -> list[Path]:
    if not data_dir.is_dir():
        return []
    files: list[Path] = []
    for path in sorted(data_dir.iterdir(), key=lambda p: p.name):
        if not path.is_file() or path.suffix.lower() not in ALLOWED_SUFFIXES:
            continue
        if exclude_checkpoints and path.name.endswith("-checkpoint.json"):
            continue
        files.append(path)
    return files


def _download_verified_entry(
    *,
    client: Any,
    bucket: str,
    entry: ExperimentArtifactEntry,
    dest_path: Path,
    verify: bool,
) -> None:
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        dir=dest_path.parent,
        prefix=f".{dest_path.name}.",
        suffix=".tmp",
        delete=False,
    ) as tmp:
        tmp_path = Path(tmp.name)

    try:
        client.download_file(bucket, entry.r2_key, str(tmp_path))
        if verify:
            actual_sha = compute_file_sha256(tmp_path)
            if actual_sha != entry.sha256:
                raise ValueError(
                    f"SHA-256 mismatch for {entry.name}: expected {entry.sha256}, got {actual_sha}"
                )
        tmp_path.replace(dest_path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def push_experiment_data(
    *,
    data_dir: Path = DEFAULT_DATA_DIR,
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
    r2_prefix: str = DEFAULT_R2_PREFIX,
    exclude_checkpoints: bool = False,
    force: bool = False,
    cfg: AppConfig = settings,
    r2_client: Any | None = None,
) -> dict[str, Any]:
    """Upload changed/new experiment datasets to Cloudflare R2 and update SHA-256 lockfile."""
    local_files = _iter_experiment_files(data_dir, exclude_checkpoints=exclude_checkpoints)
    if not local_files:
        raise FileNotFoundError(f"No .json/.jsonl experiment files found in {data_dir}")

    client, bucket = _require_r2_client(cfg, r2_client)
    clean_prefix = r2_prefix.strip().strip("/")

    existing_hashes: dict[str, str] = {}
    if manifest_path.is_file() and not force:
        try:
            prev = load_manifest(manifest_path)
            existing_hashes = {item.name: item.sha256 for item in prev.files}
        except Exception:
            existing_hashes = {}

    uploaded: list[str] = []
    skipped: list[str] = []
    entries: list[ExperimentArtifactEntry] = []
    total_bytes = 0

    for fpath in local_files:
        sha = compute_file_sha256(fpath)
        size = fpath.stat().st_size
        total_bytes += size
        r2_key = f"{clean_prefix}/{fpath.name}"
        entries.append(
            ExperimentArtifactEntry(
                name=fpath.name,
                r2_key=r2_key,
                size_bytes=size,
                sha256=sha,
            )
        )
        if not force and existing_hashes.get(fpath.name) == sha:
            skipped.append(fpath.name)
            continue
        client.upload_file(
            str(fpath),
            bucket,
            r2_key,
            ExtraArgs={"ContentType": "application/json"},
        )
        uploaded.append(fpath.name)

    manifest = ExperimentManifest(
        bucket=bucket,
        r2_prefix=clean_prefix,
        file_count=len(entries),
        total_bytes=total_bytes,
        files=entries,
    )
    save_manifest(manifest, manifest_path)

    return {
        "status": "ok",
        "bucket": bucket,
        "r2_prefix": clean_prefix,
        "uploaded": len(uploaded),
        "skipped": len(skipped),
        "total_files": len(entries),
        "total_bytes": total_bytes,
        "manifest_path": str(manifest_path),
        "uploaded_files": uploaded,
    }


def pull_experiment_data(
    *,
    data_dir: Path = DEFAULT_DATA_DIR,
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
    verify: bool = True,
    force: bool = False,
    cfg: AppConfig = settings,
    r2_client: Any | None = None,
) -> dict[str, Any]:
    """Hydrate missing/outdated experiment files from Cloudflare R2 using the SHA-256 lockfile."""
    manifest = load_manifest(manifest_path)
    data_dir.mkdir(parents=True, exist_ok=True)

    pending: list[ExperimentArtifactEntry] = []
    skipped: list[str] = []

    for entry in manifest.files:
        dest = data_dir / entry.name
        if not force and dest.is_file() and compute_file_sha256(dest) == entry.sha256:
            skipped.append(entry.name)
        else:
            pending.append(entry)

    downloaded: list[str] = []
    if pending:
        client, cfg_bucket = _require_r2_client(cfg, r2_client)
        bucket = cfg_bucket or manifest.bucket
        for entry in pending:
            _download_verified_entry(
                client=client,
                bucket=bucket,
                entry=entry,
                dest_path=data_dir / entry.name,
                verify=verify,
            )
            downloaded.append(entry.name)

    return {
        "status": "ok",
        "bucket": manifest.bucket,
        "r2_prefix": manifest.r2_prefix,
        "downloaded": len(downloaded),
        "skipped": len(skipped),
        "verified": verify,
        "total_files": manifest.file_count,
        "total_bytes": manifest.total_bytes,
        "downloaded_files": downloaded,
    }


def check_experiment_status(
    *,
    data_dir: Path = DEFAULT_DATA_DIR,
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
) -> dict[str, Any]:
    """Compare local experiment directory against the committed SHA-256 lockfile."""
    manifest = load_manifest(manifest_path)
    expected_by_name = {entry.name: entry for entry in manifest.files}
    local_files = {p.name: p for p in _iter_experiment_files(data_dir)}

    in_sync: list[str] = []
    missing_local: list[str] = []
    hash_mismatch: list[str] = []
    untracked_local: list[str] = []

    for name, entry in expected_by_name.items():
        local_path = local_files.get(name)
        if local_path is None:
            missing_local.append(name)
        elif compute_file_sha256(local_path) != entry.sha256:
            hash_mismatch.append(name)
        else:
            in_sync.append(name)

    for name in sorted(local_files):
        if name not in expected_by_name:
            untracked_local.append(name)

    healthy = not missing_local and not hash_mismatch and not untracked_local
    return {
        "status": "in_sync" if healthy else "drift",
        "healthy": healthy,
        "manifest_files": manifest.file_count,
        "in_sync": len(in_sync),
        "missing_local": missing_local,
        "hash_mismatch": hash_mismatch,
        "untracked_local": untracked_local,
    }


def ensure_experiment_file(
    path: Path,
    *,
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
    cfg: AppConfig = settings,
    r2_client: Any | None = None,
) -> Path:
    """Return local path if present; otherwise hydrate single tracked artifact from Cloudflare R2."""
    if path.is_file():
        return path

    if manifest_path.is_file():
        manifest = load_manifest(manifest_path)
        entry = next((item for item in manifest.files if item.name == path.name), None)
        if entry is not None and (r2_client is not None or _has_r2_credentials(cfg)):
            client, cfg_bucket = _require_r2_client(cfg, r2_client)
            bucket = cfg_bucket or manifest.bucket
            _download_verified_entry(
                client=client,
                bucket=bucket,
                entry=entry,
                dest_path=path,
                verify=True,
            )
            return path

    raise FileNotFoundError(
        f"Missing experiment dataset '{path}'. Hydrate from Cloudflare R2 via: "
        "uv run python -m acdp.v2.experiment_store pull --verify"
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m acdp.v2.experiment_store",
        description="Cloudflare R2 Experiment Data Store (push / pull / status)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_push = sub.add_parser("push", help="Upload experiment files to R2 and update lockfile")
    p_push.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    p_push.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST_PATH)
    p_push.add_argument("--r2-prefix", default=DEFAULT_R2_PREFIX)
    p_push.add_argument("--exclude-checkpoints", action="store_true")
    p_push.add_argument("--force", action="store_true")

    p_pull = sub.add_parser("pull", help="Hydrate experiment files from R2 using lockfile")
    p_pull.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    p_pull.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST_PATH)
    p_pull.add_argument("--verify", dest="verify", action="store_true", default=True)
    p_pull.add_argument("--no-verify", dest="verify", action="store_false")
    p_pull.add_argument("--force", action="store_true")

    p_status = sub.add_parser("status", help="Compare local files against lockfile")
    p_status.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    p_status.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST_PATH)
    p_status.add_argument("--strict", action="store_true", help="Exit 1 on missing, mismatch, or untracked files")

    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for experiment_store."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "push":
        res = push_experiment_data(
            data_dir=args.data_dir,
            manifest_path=args.manifest,
            r2_prefix=args.r2_prefix,
            exclude_checkpoints=args.exclude_checkpoints,
            force=args.force,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.command == "pull":
        res = pull_experiment_data(
            data_dir=args.data_dir,
            manifest_path=args.manifest,
            verify=args.verify,
            force=args.force,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    res = check_experiment_status(data_dir=args.data_dir, manifest_path=args.manifest)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    if args.strict and not res["healthy"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
