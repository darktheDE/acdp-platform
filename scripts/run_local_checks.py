"""Local Developer & Task-Closure Runner aligned with DIR-026 Test Tiering."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

CI_MARKER_EXPR = "not docs and not local_experiment and not heavy_extras and not production"


def _run(cmd: list[str], *, cwd: Path = REPO_ROOT, env_overrides: dict[str, str] | None = None) -> int:
    import os

    env = os.environ.copy()
    if env_overrides:
        env.update(env_overrides)
    print(f"\n>> {' '.join(cmd)}")
    proc = subprocess.run(cmd, cwd=cwd, env=env, check=False)
    return proc.returncode


def run_quick(*, include_api: bool = False) -> int:
    """Run Ruff lint + fast offline CI pytest suite (exact simulation of GitHub Actions Job 1)."""
    rc = _run(["uv", "run", "ruff", "check", "src", "tests"])
    if rc != 0:
        return rc
    cmd = ["uv", "run", "pytest"]
    if not include_api:
        cmd.append("--ignore=tests/api")
    cmd.extend(["-m", CI_MARKER_EXPR, "-q"])
    return _run(cmd)


def run_task_closure(task_id: str | None = None) -> int:
    """Run local post-task documentation drift audit, pytest -m docs, and optional DIR-024 delivery gate."""
    rc = _run(
        [
            "uv",
            "run",
            "python",
            ".agents/skills/doc-decision-sync/scripts/audit_doc_drift.py",
            "--strict",
        ]
    )
    if rc != 0:
        return rc
    rc = _run(["uv", "run", "pytest", "-m", "docs", "-q"])
    if rc != 0:
        return rc
    if task_id:
        rc = _run(
            [
                "uv",
                "run",
                "python",
                ".agents/skills/standard-delivery-gate/scripts/check_delivery_package.py",
                "--task-id",
                task_id,
                "--repo-root",
                str(REPO_ROOT),
            ]
        )
    return rc


def run_heavy() -> int:
    """Run local heavy_extras (Prefect, Crawl4AI, Ragas, LangChain) and local_experiment suites."""
    return _run(["uv", "run", "pytest", "-m", "heavy_extras or local_experiment", "-q"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ACDP Local Check & Task-Closure Runner (DIR-026)")
    parser.add_argument(
        "--mode",
        choices=("quick", "task-closure", "heavy", "full"),
        default="quick",
        help="Check tier to run locally.",
    )
    parser.add_argument("--include-api", action="store_true", help="Include tests/api/ in quick/full mode (requires Postgres).")
    parser.add_argument("--task-id", type=str, default=None, help="Optional TASK-XXX for DIR-024 check_delivery_package.py.")
    args = parser.parse_args(argv)

    if args.mode == "quick":
        return run_quick(include_api=args.include_api)
    if args.mode == "task-closure":
        return run_task_closure(task_id=args.task_id)
    if args.mode == "heavy":
        return run_heavy()

    for step_fn in (
        lambda: run_quick(include_api=args.include_api),
        lambda: _run(["uv", "run", "python", "-m", "acdp.v2.ci_data_gate", "--run-all"]),
        run_heavy,
        lambda: run_task_closure(task_id=args.task_id),
    ):
        rc = step_fn()
        if rc != 0:
            return rc
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
