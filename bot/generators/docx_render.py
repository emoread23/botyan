"""DOCX rendering helpers and full coursework + practice document builders."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from docx import Document
from docx.document import Document as _Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from docx.text.paragraph import Paragraph

from ..config import (
    CITY,
    GROUP,
    KURSACH_TEACHER,
    PRAKTIKA_TEACHER,
    SPECIALTY,
    TEMPLATES_DIR,
    YEAR,
)

logger = logging.getLogger(__name__)


def _delete_paragraph(paragraph: Paragraph) -> None:
    p = paragraph._element
    parent = p.getparent()
    if parent is not None:
        parent.remove(p)


def _replace_in_paragraph(paragraph: Paragraph, mapping: dict[str, str]) -> None:
    """Replace text in a paragraph while trying to preserve runs.

    For runs that don't contain a placeholder we leave them unchanged.
    Pass mapping {old: new}. Multi-run placeholders are joined to the first run.
    """
    full_text = "".join(run.text for run in paragraph.runs)
    if not any(k in full_text for k in mapping):
        return

    new_text = full_text
    for k, v in mapping.items():
        new_text = new_text.replace(k, v)

    # Replace by clearing all runs and putting new text into the first run
    if paragraph.runs:
        first = paragraph.runs[0]
        first.text = new_text
        for r in paragraph.runs[1:]:
            r.text = ""
    else:
        paragraph.add_run(new_text)


def _set_default_paragraph_format(paragraph: Paragraph) -> None:
    pf = paragraph.paragraph_format
    pf.first_line_indent = Cm(1.25)
    pf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    for run in paragraph.runs:
        run.font.name = "Times New Roman"
        run.font.size = Pt(14)
        rPr = run._element.get_or_add_rPr()
        rFonts = rPr.find(qn("w:rFonts"))
        if rFonts is None:
            from docx.oxml import OxmlElement

            rFonts = OxmlElement("w:rFonts")
            rPr.append(rFonts)
        rFonts.set(qn("w:ascii"), "Times New Roman")
        rFonts.set(qn("w:hAnsi"), "Times New Roman")
        rFonts.set(qn("w:cs"), "Times New Roman")


def _add_heading(doc: _Document, text: str, level: int = 1) -> Paragraph:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER if level == 1 else WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.first_line_indent = Cm(0)
    pf.space_before = Pt(12)
    pf.space_after = Pt(6)
    pf.keep_with_next = True
    run = p.add_run(text.upper() if level == 1 else text)
    run.bold = True
    run.font.name = "Times New Roman"
    run.font.size = Pt(14 if level <= 2 else 12)
    return p


def _add_paragraph(doc: _Document, text: str) -> Paragraph:
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.font.name = "Times New Roman"
    run.font.size = Pt(14)
    _set_default_paragraph_format(p)
    return p


def _add_bullet(doc: _Document, text: str) -> Paragraph:
    p = doc.add_paragraph()
    run = p.add_run("\u2022 " + text)
    run.font.name = "Times New Roman"
    run.font.size = Pt(14)
    pf = p.paragraph_format
    pf.first_line_indent = Cm(0)
    pf.left_indent = Cm(1.0)
    pf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    return p


# ---------------------------------------------------------------------------
# Coursework documentation
# ---------------------------------------------------------------------------


def build_kursach_docx(
    out_path: Path,
    *,
    fio: str,
    topic: str,
    blueprint: dict[str, Any],
    prose: dict[str, Any],
) -> None:
    template_path = TEMPLATES_DIR / "Shablon_documentacia.docx"
    doc = Document(str(template_path))

    # ----- Title page replacements -----
    fio_short = _short_fio(fio)
    sample_topic_phrases = [
        "Разработка базы данных для АИС «Подбор и аренда недвижимости».",
    ]
    new_topic = f"Разработка базы данных для {blueprint.get('ais_name', topic)}."
    sample_fio_long = "Дюженко Дмитрий Александрович"
    sample_fio_short = "Дюженко Д.А"

    # Replace topic in title page paragraph (paragraph 12) and on review page (52)
    for para in doc.paragraphs:
        for sample in sample_topic_phrases:
            if sample in para.text:
                _replace_in_paragraph(para, {sample: new_topic})
        if sample_fio_long in para.text:
            _replace_in_paragraph(para, {sample_fio_long: fio})
        if sample_fio_short in para.text:
            _replace_in_paragraph(para, {sample_fio_short: fio_short})

    # ----- Find and remove everything from "СОДЕРЖАНИЕ" onwards -----
    paragraphs = list(doc.paragraphs)
    cut_index = None
    for i, p in enumerate(paragraphs):
        if "СОДЕРЖАНИЕ" in p.text:
            cut_index = i
            break

    if cut_index is None:
        # fallback: remove last 80% of paragraphs after title pages
        cut_index = max(60, len(paragraphs) // 3)

    # Remove all paragraphs at or after cut_index
    for p in paragraphs[cut_index:]:
        _delete_paragraph(p)

    # ----- Append new structured content -----
    _add_heading(doc, "Содержание", level=1)
    toc_items = [
        "Введение",
        "1. Анализ предметной области",
        "2. Концептуальное (инфологическое) проектирование БД",
        "3. Даталогическое и физическое проектирование БД",
        "4. Реализация БД в MySQL",
        "5. SQL-запросы и хранимые процедуры",
        "6. Защита БД: роли и пользователи",
        "7. Клиентское консольное приложение",
        "Заключение",
        "Список использованных источников",
        "Приложения",
    ]
    for it in toc_items:
        _add_paragraph(doc, it)

    _add_heading(doc, "Введение", level=1)
    _add_paragraph(doc, "Актуальность темы. " + prose.get("actuality", ""))
    if prose.get("research_state"):
        _add_paragraph(doc, "Степень разработанности проблемы. " + prose["research_state"])

    objs = prose.get("objectives", [])
    if objs:
        for o in objs:
            _add_paragraph(doc, o)

    if prose.get("methods"):
        _add_paragraph(doc, "Методы и средства разработки. " + prose["methods"])

    _add_heading(doc, "1. Анализ предметной области", level=1)
    _add_paragraph(doc, prose.get("domain_section", ""))
    _add_paragraph(doc, prose.get("dfd_section", ""))

    domain = blueprint.get("domain", {})
    if domain.get("users"):
        _add_paragraph(doc, "Основные пользователи системы:")
        for u in domain["users"]:
            _add_bullet(doc, u)
    if domain.get("main_functions"):
        _add_paragraph(doc, "Основные функции системы:")
        for f in domain["main_functions"]:
            _add_bullet(doc, f)

    _add_heading(doc, "2. Концептуальное (инфологическое) проектирование БД", level=1)
    _add_paragraph(doc, prose.get("er_section", ""))

    _add_heading(doc, "3. Даталогическое и физическое проектирование БД", level=1)
    _add_paragraph(doc, prose.get("physical_section", ""))

    _add_heading(doc, "4. Реализация БД в MySQL", level=1)
    _add_paragraph(
        doc,
        "На основе физической модели был разработан SQL-скрипт, реализующий "
        "структуру базы данных для СУБД MySQL 8. Ниже приведён перечень таблиц.",
    )
    db = blueprint.get("database", {})
    for t in db.get("tables", []) or []:
        _add_bullet(
            doc,
            f"{t.get('comment', t.get('name',''))} ({t.get('name','')}): "
            + ", ".join(c.get("name", "") for c in t.get("columns", []) or []),
        )

    _add_heading(doc, "5. SQL-запросы и хранимые процедуры", level=1)
    _add_paragraph(doc, prose.get("queries_section", ""))
    if db.get("queries"):
        _add_paragraph(doc, "Перечень разработанных SQL-запросов:")
        for q in db["queries"]:
            _add_bullet(doc, f"{q.get('name','')} — {q.get('purpose','')}")
    _add_paragraph(doc, prose.get("procedures_section", ""))
    if db.get("procedures"):
        _add_paragraph(doc, "Хранимые процедуры:")
        for p in db["procedures"]:
            _add_bullet(doc, f"{p.get('name','')} — {p.get('purpose','')}")
    if db.get("triggers"):
        _add_paragraph(doc, "Триггеры:")
        for t in db["triggers"]:
            _add_bullet(doc, f"{t.get('name','')} — {t.get('purpose','')}")
    if db.get("views"):
        _add_paragraph(doc, "Представления:")
        for v in db["views"]:
            _add_bullet(doc, f"{v.get('name','')} — {v.get('purpose','')}")

    _add_heading(doc, "6. Защита БД: роли и пользователи", level=1)
    _add_paragraph(doc, prose.get("security_section", ""))
    if db.get("roles"):
        _add_paragraph(doc, "Созданные роли:")
        for r in db["roles"]:
            _add_bullet(doc, f"{r.get('name','')} — {r.get('description','')}")

    _add_heading(doc, "7. Клиентское консольное приложение", level=1)
    _add_paragraph(doc, prose.get("client_app_section", ""))

    _add_heading(doc, "Заключение", level=1)
    _add_paragraph(doc, prose.get("conclusion", ""))

    _add_heading(doc, "Список использованных источников", level=1)
    refs = prose.get("references", []) or []
    for r in refs:
        _add_paragraph(doc, r)

    _add_heading(doc, "Приложения", level=1)
    _add_paragraph(
        doc,
        "Приложение А — DFD-диаграммы (концептуальная и детализированная).",
    )
    _add_paragraph(doc, "Приложение Б — ER-диаграмма (нотация Мартина).")
    _add_paragraph(doc, "Приложение В — Реляционная (физическая) модель БД.")
    _add_paragraph(doc, "Приложение Г — SQL-скрипты создания БД и тестовых данных.")
    _add_paragraph(
        doc,
        "Приложение Д — SQL-скрипты хранимых процедур, триггеров и представлений.",
    )
    _add_paragraph(doc, "Приложение Е — SQL-скрипт создания ролей и пользователей.")
    _add_paragraph(doc, "Приложение Ж — Исходный код консольного приложения.")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    logger.info("Saved kursach docx to %s", out_path)


# ---------------------------------------------------------------------------
# Practice (УП ПМ 01)
# ---------------------------------------------------------------------------


def _short_fio(fio: str) -> str:
    parts = fio.strip().split()
    if len(parts) >= 3:
        return f"{parts[0]} {parts[1][0]}.{parts[2][0]}."
    if len(parts) == 2:
        return f"{parts[0]} {parts[1][0]}."
    return fio


def _replace_placeholder_block(
    doc: _Document, placeholder_substring: str, replacement_text: str
) -> bool:
    """Find a paragraph containing placeholder_substring and replace its text."""
    for para in doc.paragraphs:
        if placeholder_substring in para.text:
            new_text = para.text.replace(placeholder_substring, replacement_text)
            # Check if there's `[Заполнить...]` - replace just that bracketed part
            if para.runs:
                first = para.runs[0]
                first.text = new_text
                for r in para.runs[1:]:
                    r.text = ""
            return True
    return False


def _replace_text_global(doc: _Document, mapping: dict[str, str]) -> None:
    for para in doc.paragraphs:
        _replace_in_paragraph(para, mapping)


def build_uppm1_docx(
    out_path: Path,
    *,
    fio: str,
    topic: str,
    pm01_data: dict[str, Any],
) -> None:
    template_path = TEMPLATES_DIR / "shablonUPPM1.docx"
    doc = Document(str(template_path))

    fio_upper = fio.upper()
    org = pm01_data.get("organization", "ООО «Учебная организация»")

    # Title page replacements
    _replace_text_global(
        doc,
        {
            "ФАМИЛИЯ ИМЯ ОТЧЕСТВО": fio_upper,
            "ВАША ОРГАНИЗАЦИЯ_______________________________________________": org,
            "ВАША ОРГАНИЗАЦИЯ": org,
        },
    )

    # Replace [Заполнить самостоятельно: ...] placeholders with generated content
    placeholder_to_content = {
        "Результат: [Заполнить самостоятельно: привести описание предметной области, цели проекта, пользователей, функций и ограничений.]": (
            "Результат: " + pm01_data.get("task1_subject_area", "")
        ),
        "Результат: [Заполнить самостоятельно: кратко изложить содержание технического задания и указать его основные разделы.]": (
            "Результат: " + pm01_data.get("task2_technical_specification", "")
        ),
        "Результат: [Заполнить самостоятельно: описать модули приложения, логику их взаимодействия и приложить макеты интерфейса.]": (
            "Результат: " + pm01_data.get("task3_architecture_ui", "")
        ),
        "Результат: [Заполнить самостоятельно: перечислить разработанные UML-модели, кратко описать их содержание и назначение.]": (
            "Результат: " + pm01_data.get("task4_uml_models", "")
        ),
        "Результат: [Заполнить самостоятельно: описать структуру данных, сущности, связи и основной алгоритм работы приложения.]": (
            "Результат: " + pm01_data.get("task5_data_structure", "")
        ),
        "Результат: [Заполнить самостоятельно: привести тестовые сценарии, ожидаемые результаты, выводы и предложения по развитию проекта.]": (
            "Результат: " + pm01_data.get("task6_testing", "")
        ),
    }

    for placeholder_text, replacement in placeholder_to_content.items():
        for para in doc.paragraphs:
            if placeholder_text in para.text:
                if para.runs:
                    para.runs[0].text = replacement
                    for r in para.runs[1:]:
                        r.text = ""
                else:
                    para.add_run(replacement)
                break

    # Append additional materials at the end
    _add_heading(doc, "Дополнительные материалы по теме практики", level=1)
    _add_paragraph(doc, f"Тема практики: {topic}")
    if pm01_data.get("tech_specification_text"):
        _add_heading(doc, "Техническое задание (фрагмент)", level=2)
        _add_paragraph(doc, pm01_data["tech_specification_text"])
    test_scenarios = pm01_data.get("test_scenarios", []) or []
    if test_scenarios:
        _add_heading(doc, "Тестовые сценарии", level=2)
        for ts in test_scenarios:
            _add_paragraph(
                doc,
                f"{ts.get('id','')}. {ts.get('name','')}",
            )
            for step in ts.get("steps", []) or []:
                _add_bullet(doc, step)
            _add_paragraph(doc, f"Ожидаемый результат: {ts.get('expected','')}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    logger.info("Saved UP PM01 docx to %s", out_path)


def build_uppm2_docx(
    out_path: Path,
    *,
    fio: str,
    topic: str,
    pm02_data: dict[str, Any],
) -> None:
    template_path = TEMPLATES_DIR / "shablonUPPM2.docx"
    doc = Document(str(template_path))

    fio_upper = fio.upper()
    org = pm02_data.get("organization", "ООО «Учебная организация»")

    _replace_text_global(
        doc,
        {
            "Фамилия ИМЯ ОТчество": fio_upper,
            "ФАМИЛИЯ ИМЯ ОТЧЕСТВО": fio_upper,
            "ВАША ОРГАНИЗАЦИЯ_______________________________________________": org,
            "ВАША ОРГАНИЗАЦИЯ": org,
        },
    )

    # Append generated content sections at the end
    _add_heading(doc, "Содержание выполненных работ по теме практики", level=1)
    _add_paragraph(doc, f"Тема практики: {topic}")

    sections = [
        ("1. Анализ модулей программного продукта", "task1_modules_analysis"),
        ("2. Проектирование интеграции модулей", "task2_integration_design"),
        ("3. Реализация интеграции модулей", "task3_implementation"),
        ("4. Тестирование интеграции", "task4_testing_integration"),
        ("5. Документирование результатов", "task5_documentation"),
        ("6. Результаты и выводы", "task6_results"),
    ]
    for title, key in sections:
        _add_heading(doc, title, level=2)
        _add_paragraph(doc, pm02_data.get(key, ""))

    if pm02_data.get("api_description"):
        _add_heading(doc, "Описание API/интерфейсов взаимодействия", level=2)
        _add_paragraph(doc, pm02_data["api_description"])

    test_scenarios = pm02_data.get("integration_test_scenarios", []) or []
    if test_scenarios:
        _add_heading(doc, "Сценарии интеграционного тестирования", level=2)
        for ts in test_scenarios:
            modules = ts.get("modules", [])
            mods = ", ".join(modules) if modules else ""
            _add_paragraph(
                doc, f"{ts.get('id','')}. {ts.get('name','')} ({mods})"
            )
            for step in ts.get("steps", []) or []:
                _add_bullet(doc, step)
            _add_paragraph(doc, f"Ожидаемый результат: {ts.get('expected','')}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    logger.info("Saved UP PM02 docx to %s", out_path)
