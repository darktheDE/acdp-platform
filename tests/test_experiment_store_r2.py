"""Offline unit & git-policy tests for Cloudflare R2 Experiment Store (src/acdp/v2/experiment_store.py)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from acdp.config import AppConfig
from acdp.v2.experiment_store import (
    REPO_ROOT,
    check_experiment_status,
    ensure_experiment_file,
    load_manifest,
    pull_experiment_data,
    push_experiment_data,
)


class _InMemoryR2Client:
    """Minimal boto3 S3/R2 stub storing objects in memory."""

    def __init__(self) -> None:
        self.objects: dict[tuple[str, str], bytes] = {}
        self.upload_calls: list[str] = []
        self.download_calls: list[str] = []

    def upload_file(self, filename: str, bucket: str, key: str, ExtraArgs=None) -> None:  # noqa: N803
        self.objects[(bucket, key)] = Path(filename).read_bytes()
        self.upload_calls.append(key)

    def download_file(self, bucket: str, key: str, filename: str) -> None:
        if (bucket, key) not in self.objects:
            raise FileNotFoundError(f"Missing mock R2 object: s3://{bucket}/{key}")
        self.download_calls.append(key)
        Path(filename).write_bytes(self.objects[(bucket, key)])


def _mock_r2_cfg() -> AppConfig:
    return AppConfig(
        _env_file=None,
        bucket_name="acdp-test-bucket",
        aws_endpoint_url="https://acc123.r2.cloudflarestorage.com",
        aws_access_key_id="test-key",
        aws_secret_access_key="test-secret",
    )


def test_push_creates_manifest_and_skips_unchanged_files(tmp_path: Path) -> None:
    """Verify push uploads .json/.jsonl files, writes SHA-256 manifest, and skips unchanged on second run."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "sample.json").write_text('{"ok": true}\n', encoding="utf-8")
    (data_dir / "queries.jsonl").write_text('{"id": "Q1"}\n', encoding="utf-8")
    (data_dir / "ignore.txt").write_text("not json", encoding="utf-8")
    manifest_path = tmp_path / "data-manifest.lock.json"

    r2 = _InMemoryR2Client()
    cfg = _mock_r2_cfg()

    res1 = push_experiment_data(
        data_dir=data_dir,
        manifest_path=manifest_path,
        cfg=cfg,
        r2_client=r2,
    )
    assert res1["uploaded"] == 2
    assert res1["skipped"] == 0
    assert res1["total_files"] == 2

    manifest = load_manifest(manifest_path)
    assert [f.name for f in manifest.files] == ["queries.jsonl", "sample.json"]
    assert all(len(f.sha256) == 64 for f in manifest.files)

    # Second push with no changes should skip both uploads
    res2 = push_experiment_data(
        data_dir=data_dir,
        manifest_path=manifest_path,
        cfg=cfg,
        r2_client=r2,
    )
    assert res2["uploaded"] == 0
    assert res2["skipped"] == 2
    assert len(r2.upload_calls) == 2


def test_pull_downloads_verifies_sha256_and_detects_corruption(tmp_path: Path) -> None:
    """Verify pull hydrates missing local files, skips matching files, and rejects corrupted downloads."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "golden.json").write_text('{"cases": [1, 2, 3]}\n', encoding="utf-8")
    manifest_path = tmp_path / "data-manifest.lock.json"

    r2 = _InMemoryR2Client()
    cfg = _mock_r2_cfg()
    push_experiment_data(data_dir=data_dir, manifest_path=manifest_path, cfg=cfg, r2_client=r2)

    # Remove local file to simulate clean CI runner
    (data_dir / "golden.json").unlink()
    status_before = check_experiment_status(data_dir=data_dir, manifest_path=manifest_path)
    assert status_before["healthy"] is False
    assert status_before["missing_local"] == ["golden.json"]

    pull_res = pull_experiment_data(
        data_dir=data_dir,
        manifest_path=manifest_path,
        verify=True,
        cfg=cfg,
        r2_client=r2,
    )
    assert pull_res["downloaded"] == 1
    assert (data_dir / "golden.json").read_text(encoding="utf-8") == '{"cases": [1, 2, 3]}\n'

    status_after = check_experiment_status(data_dir=data_dir, manifest_path=manifest_path)
    assert status_after["healthy"] is True

    # Tamper object on R2 and force pull -> must raise ValueError on SHA-256 mismatch
    r2.objects[("acdp-test-bucket", "experiments/data/golden.json")] = b'{"corrupted": true}'
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        pull_experiment_data(
            data_dir=data_dir,
            manifest_path=manifest_path,
            verify=True,
            force=True,
            cfg=cfg,
            r2_client=r2,
        )


def test_ensure_experiment_file_auto_hydrates_single_missing_file(tmp_path: Path) -> None:
    """Verify ensure_experiment_file fast-paths local files, hydrates missing tracked files, and fails cleanly otherwise."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    target = data_dir / "qa07-golden-qa-v1.jsonl"
    target.write_text('{"id": "QA-01"}\n', encoding="utf-8")
    manifest_path = tmp_path / "data-manifest.lock.json"

    r2 = _InMemoryR2Client()
    cfg = _mock_r2_cfg()
    push_experiment_data(data_dir=data_dir, manifest_path=manifest_path, cfg=cfg, r2_client=r2)

    # Delete local file, then auto-hydrate via ensure_experiment_file
    target.unlink()
    restored = ensure_experiment_file(target, manifest_path=manifest_path, cfg=cfg, r2_client=r2)
    assert restored.is_file()
    assert restored.read_text(encoding="utf-8") == '{"id": "QA-01"}\n'

    # Unregistered missing file without R2 -> FileNotFoundError with actionable pull hint
    unknown = data_dir / "unknown.json"
    with pytest.raises(FileNotFoundError, match="experiment_store pull"):
        ensure_experiment_file(unknown, manifest_path=manifest_path, cfg=AppConfig(_env_file=None))


def test_gitignore_blocks_experiments_data_but_tracks_lockfile() -> None:
    """Verify Git ignores docs/experiments/data/* while allowing docs/experiments/data-manifest.lock.json."""
    if not (REPO_ROOT / ".git").exists():
        pytest.skip("No .git directory in test workspace")

    proc_data = subprocess.run(
        ["git", "check-ignore", "-q", "docs/experiments/data/sample.json"],
        cwd=REPO_ROOT,
        check=False,
    )
    assert proc_data.returncode == 0, "docs/experiments/data/* must be git-ignored"

    proc_lock = subprocess.run(
        ["git", "check-ignore", "-q", "docs/experiments/data-manifest.lock.json"],
        cwd=REPO_ROOT,
        check=False,
    )
    assert proc_lock.returncode == 1, "docs/experiments/data-manifest.lock.json must NOT be git-ignored"
