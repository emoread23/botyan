"""High-level orchestration of coursework artefact generation."""
from __future__ import annotations

import logging
import zipfile
from pathlib import Path
from typing import Any

from .. import llm
from ..prompts import (
    KURSACH_BLUEPRINT_PROMPT,
    KURSACH_DOC_PROSE_PROMPT,
    KURSACH_PRESENTATION_PROMPT,
)
from . import diagrams as diag_mod
from . import sql as sql_mod
from .console_app import generate_console_app
from .docx_render import build_kursach_docx
from .pptx_render import build_kursach_pptx

logger = logging.getLogger(__name__)


def _safe_filename(name: str) -> str:
    keep = "-_"
    return "".join(c if (c.isalnum() or c in keep) else "_" for c in name).strip("_") or "file"


def generate_blueprint(topic: str) -> dict[str, Any]:
    return llm.gen_json(
        KURSACH_BLUEPRINT_PROMPT.format(topic=topic),
        max_output_tokens=32768,
        temperature=0.7,
    )


def generate_prose(topic: str, ais_name: str) -> dict[str, Any]:
    return llm.gen_json(
        KURSACH_DOC_PROSE_PROMPT.format(topic=topic, ais_name=ais_name),
        max_output_tokens=16384,
        temperature=0.6,
    )


def generate_slides(topic: str, ais_name: str, fio: str) -> list[dict[str, Any]]:
    raw = llm.gen_json(
        KURSACH_PRESENTATION_PROMPT.format(topic=topic, ais_name=ais_name, fio=fio),
        max_output_tokens=16384,
        temperature=0.6,
    )
    if isinstance(raw, dict) and "slides" in raw:
        return raw["slides"]
    if isinstance(raw, list):
        return raw
    return []


def build_kursach_zip(
    *,
    topic: str,
    fio: str,
    work_dir: Path,
    blueprint: dict[str, Any] | None = None,
    prose: dict[str, Any] | None = None,
    slides: list[dict[str, Any]] | None = None,
) -> Path:
    """Generate all coursework artefacts and return path to the produced ZIP."""
    work_dir.mkdir(parents=True, exist_ok=True)

    logger.info("Kursach: generating blueprint...")
    if blueprint is None:
        blueprint = generate_blueprint(topic)
    ais_name = blueprint.get("ais_name", topic)

    logger.info("Kursach: generating prose...")
    if prose is None:
        prose = generate_prose(topic, ais_name)

    logger.info("Kursach: generating slides...")
    if slides is None:
        slides = generate_slides(topic, ais_name, fio)

    logger.info("Kursach: generating console app...")
    console = generate_console_app(topic=topic, blueprint=blueprint)

    out_root = work_dir / "kursach"
    diagrams_dir = out_root / "diagrams"
    db_dir = out_root / "db"
    app_dir = out_root / "app"
    for d in (out_root, diagrams_dir, db_dir, app_dir):
        d.mkdir(parents=True, exist_ok=True)

    # Diagrams
    (diagrams_dir / "dfd.drawio.xml").write_text(
        diag_mod.build_dfd_xml(blueprint), encoding="utf-8"
    )
    (diagrams_dir / "er_martin.drawio.xml").write_text(
        diag_mod.build_er_martin_xml(blueprint), encoding="utf-8"
    )
    (diagrams_dir / "relational.drawio.xml").write_text(
        diag_mod.build_relational_xml(blueprint), encoding="utf-8"
    )

    # SQL
    (db_dir / "schema.sql").write_text(sql_mod.build_schema_sql(blueprint), encoding="utf-8")
    (db_dir / "data.sql").write_text(sql_mod.build_data_sql(blueprint), encoding="utf-8")
    (db_dir / "procedures.sql").write_text(sql_mod.build_procedures_sql(blueprint), encoding="utf-8")
    (db_dir / "roles.sql").write_text(sql_mod.build_roles_sql(blueprint), encoding="utf-8")

    # Console app
    (app_dir / "main.py").write_text(console.get("main_py", ""), encoding="utf-8")
    (app_dir / "db.py").write_text(console.get("db_py", ""), encoding="utf-8")
    (app_dir / "config.ini").write_text(
        console.get("config_ini", "[mysql]\nhost = localhost\nport = 3306\nuser = manager_user\npassword = Manager#2026\ndatabase = ais_db\n"),
        encoding="utf-8",
    )
    (app_dir / "requirements.txt").write_text("pymysql==1.1.1\n", encoding="utf-8")
    (app_dir / "README.md").write_text(
        f"# {ais_name} — клиентское приложение\n\n{console.get('readme','')}\n",
        encoding="utf-8",
    )

    # Docs
    fio_safe = _safe_filename(fio)
    docx_path = out_root / f"Документация_{fio_safe}.docx"
    pptx_path = out_root / f"Презентация_{fio_safe}.pptx"
    build_kursach_docx(
        docx_path,
        fio=fio,
        topic=topic,
        blueprint=blueprint,
        prose=prose,
    )
    build_kursach_pptx(
        pptx_path,
        fio=fio,
        topic=topic,
        blueprint=blueprint,
        slides_data=slides,
    )

    # ZIP
    zip_path = work_dir / f"kursach_{fio_safe}.zip"
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in out_root.rglob("*"):
            if path.is_file():
                zf.write(path, arcname=path.relative_to(out_root))

    return zip_path
