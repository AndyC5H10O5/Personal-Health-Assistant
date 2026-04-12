from __future__ import annotations

import json
import threading
from pathlib import Path

from config.api_key import ModelConfig

_memory_write_lock = threading.Lock()

from .chat_client import post_chat_completion
from .events import ConsultContentEvent
from .io import read_health_memory, write_health_memory
from .paths import memory_worker_log_path


def _log_worker_line(project_root: Path, line: str) -> None:
    path = memory_worker_log_path(project_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("a", encoding="utf-8") as f:
            f.write(line.rstrip() + "\n")
    except OSError:
        pass


def _format_turns_for_prompt(turns: tuple[dict[str, str], ...]) -> str:
    lines: list[str] = []
    for i, t in enumerate(turns, start=1):
        q = (t.get("question") or "").strip()
        a = (t.get("answer") or "").strip()
        lines.append(f"{i}. 问：{q}\n   答：{a}")
    return "\n".join(lines)


_MERGE_SYSTEM = """你是「长期健康状况记忆」整理助手。将【已有记忆 Markdown】与【本轮结构化问诊（主题线 + 问答）】合并为**一篇**新的 Markdown 文档，用于用户本地保存（健康教育取向，非诊断）。

要求：
- 简体中文；结构清晰（可用小标题、列表）；保留时间敏感信息时可标注「最近更新」。
- 合并去重：与旧记忆矛盾时以**本轮新信息为准**，并可在括号内简短说明。
- 不要编造用户未提供的内容；不确定处标注「待确认」。
- 文末保留简短免责：非医疗诊断，重要事项以执业医师为准。"""


def _merge_user_content(existing_md: str, event: ConsultContentEvent) -> str:
    consult_json = json.dumps(event.to_payload_dict(), ensure_ascii=False, indent=2)
    return (
        f"【已有记忆 Markdown】\n（若为空表示尚无记录）\n\n{existing_md or '（空）'}\n\n"
        f"【本轮问诊主题线 symptom_course】\n{event.symptom_course}\n\n"
        f"【本轮问答 turns】\n{_format_turns_for_prompt(event.turns)}\n\n"
        f"【结构化 JSON 副本（供对齐）】\n{consult_json}\n"
    )


_COMPRESS_SYSTEM = """你是文本压缩助手。下面是一篇「个人健康状况」Markdown 全文。请在**不编造新事实**的前提下，将全文压缩到约目标长度内：删除重复、合并同类、去掉空话，保留对用户后续问诊最有用的要点与禁忌/目标。

输出仍为 Markdown 一篇，简体中文。"""


def run_memory_consolidation(project_root: Path, config: ModelConfig, event: ConsultContentEvent) -> None:
    with _memory_write_lock:
        _run_memory_consolidation_locked(project_root, config, event)


def _run_memory_consolidation_locked(project_root: Path, config: ModelConfig, event: ConsultContentEvent) -> None:
    existing = read_health_memory(project_root)
    try:
        merged = post_chat_completion(
            url=config.memory_chat_completions_url,
            api_key=config.memory_api_key,
            model=config.memory_model_id,
            messages=[
                {"role": "system", "content": _MERGE_SYSTEM},
                {"role": "user", "content": _merge_user_content(existing, event)},
            ],
        )
        if not merged:
            _log_worker_line(project_root, "merge returned empty content")
            return

        out = merged
        if len(out) > config.memory_max_chars:
            target = max(config.memory_min_chars, int(0.1 * len(out)))
            compress_user = (
                f"目标：压缩后总长度大约不超过 {target} 个字符（当前约 {len(out)} 字符）。\n\n"
                f"【全文】\n{out}"
            )
            compressed = post_chat_completion(
                url=config.memory_chat_completions_url,
                api_key=config.memory_api_key,
                model=config.memory_model_id,
                messages=[
                    {"role": "system", "content": _COMPRESS_SYSTEM},
                    {"role": "user", "content": compress_user},
                ],
                max_tokens=8192,
            )
            if compressed:
                out = compressed

        write_health_memory(project_root, out)
    except Exception as exc:
        _log_worker_line(project_root, f"error: {exc!r}")


def make_memory_consumer(project_root: Path, config: ModelConfig):
    def _handler(event: ConsultContentEvent) -> None:
        run_memory_consolidation(project_root, config, event)

    return _handler
