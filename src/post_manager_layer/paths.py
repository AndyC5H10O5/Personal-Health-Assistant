from __future__ import annotations

from pathlib import Path


def health_memory_relative() -> str:
    return "memory/personal_health.md"


def consult_log_relative() -> str:
    return "logs/consult_content.jsonl"


def memory_worker_log_relative() -> str:
    return "logs/memory_worker.log"


def health_memory_path(project_root: Path) -> Path:
    return project_root / health_memory_relative()


def consult_log_path(project_root: Path) -> Path:
    return project_root / consult_log_relative()


def memory_worker_log_path(project_root: Path) -> Path:
    return project_root / memory_worker_log_relative()
