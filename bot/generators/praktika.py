"""High-level orchestration of practice (УП ПМ.01, УП ПМ.02) artefact generation."""
from __future__ import annotations

import logging
import zipfile
from pathlib import Path
from typing import Any

from .. import llm
from ..prompts import PRAKTIKA_PM01_PROMPT, PRAKTIKA_PM02_PROMPT
from .docx_render import build_uppm1_docx, build_uppm2_docx

logger = logging.getLogger(__name__)


def _safe_filename(name: str) -> str:
    keep = "-_"
    return "".join(c if (c.isalnum() or c in keep) else "_" for c in name).strip("_") or "file"


def generate_pm01(topic: str, fio: str) -> dict[str, Any]:
    return llm.gen_json(
        PRAKTIKA_PM01_PROMPT.format(topic=topic, fio=fio),
        max_output_tokens=16384,
        temperature=0.6,
    )


def generate_pm02(topic: str, fio: str) -> dict[str, Any]:
    return llm.gen_json(
        PRAKTIKA_PM02_PROMPT.format(topic=topic, fio=fio),
        max_output_tokens=16384,
        temperature=0.6,
    )


def build_praktika_zip(
    *,
    topic: str,
    fio: str,
    work_dir: Path,
    pm01_data: dict[str, Any] | None = None,
    pm02_data: dict[str, Any] | None = None,
) -> Path:
    work_dir.mkdir(parents=True, exist_ok=True)

    logger.info("Praktika: generating ПМ.01 content...")
    if pm01_data is None:
        pm01_data = generate_pm01(topic, fio)
    logger.info("Praktika: generating ПМ.02 content...")
    if pm02_data is None:
        pm02_data = generate_pm02(topic, fio)

    out_root = work_dir / "praktika"
    pril = out_root / "prilozheniya"
    pril.mkdir(parents=True, exist_ok=True)

    fio_safe = _safe_filename(fio)
    pm01_docx = out_root / f"Отчет_УП_ПМ01_{fio_safe}.docx"
    pm02_docx = out_root / f"Отчет_УП_ПМ02_{fio_safe}.docx"

    build_uppm1_docx(pm01_docx, fio=fio, topic=topic, pm01_data=pm01_data)
    build_uppm2_docx(pm02_docx, fio=fio, topic=topic, pm02_data=pm02_data)

    # Application code from PM01 and PM02
    pm01_filename = pm01_data.get("app_code_filename") or "app_pm01.py"
    pm02_filename = pm02_data.get("app_code_filename") or "integration_pm02.py"
    (pril / pm01_filename).write_text(pm01_data.get("app_code", ""), encoding="utf-8")
    (pril / pm02_filename).write_text(pm02_data.get("app_code", ""), encoding="utf-8")

    # Tech specification (text appendix)
    if pm01_data.get("tech_specification_text"):
        (pril / "ТЗ_приложения.txt").write_text(
            pm01_data["tech_specification_text"], encoding="utf-8"
        )
    if pm02_data.get("api_description"):
        (pril / "API_описание.txt").write_text(
            pm02_data["api_description"], encoding="utf-8"
        )

    zip_path = work_dir / f"praktika_{fio_safe}.zip"
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in out_root.rglob("*"):
            if path.is_file():
                zf.write(path, arcname=path.relative_to(out_root))

    return zip_path
