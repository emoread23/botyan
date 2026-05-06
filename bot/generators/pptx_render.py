"""Build a coursework presentation (.pptx)."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from pptx import Presentation
from pptx.util import Inches, Pt

from ..config import GROUP, KURSACH_TEACHER, SPECIALTY, TEMPLATES_DIR

logger = logging.getLogger(__name__)


def _layout_by_name_or_index(prs, name: str, fallback_idx: int = 1):
    for layout in prs.slide_layouts:
        if layout.name.lower() == name.lower():
            return layout
    if fallback_idx < len(prs.slide_layouts):
        return prs.slide_layouts[fallback_idx]
    return prs.slide_layouts[0]


def _add_title_slide(slide, *, title: str, subtitle_lines: list[str]) -> None:
    # Title via slide.shapes.title if available, else manual textbox
    if slide.shapes.title is not None:
        slide.shapes.title.text = title
        for para in slide.shapes.title.text_frame.paragraphs:
            for run in para.runs:
                run.font.size = Pt(34)
                run.font.bold = True
    else:
        tx = slide.shapes.add_textbox(Inches(0.5), Inches(0.5), Inches(9), Inches(1.5))
        tx.text_frame.text = title
        for run in tx.text_frame.paragraphs[0].runs:
            run.font.size = Pt(34)
            run.font.bold = True

    # Subtitle/info area
    body_ph = None
    for ph in slide.placeholders:
        if ph.placeholder_format.idx != 0 and ph.has_text_frame:
            body_ph = ph
            break

    if body_ph is None:
        body_ph = slide.shapes.add_textbox(Inches(1), Inches(2.5), Inches(8), Inches(4))

    tf = body_ph.text_frame
    tf.clear()
    tf.word_wrap = True
    for j, line in enumerate(subtitle_lines):
        if j == 0:
            p = tf.paragraphs[0]
        else:
            p = tf.add_paragraph()
        run = p.add_run()
        run.text = line
        run.font.size = Pt(20 if j == 0 else 18)


def _add_content_slide(slide, *, title: str, bullets: list[str]) -> None:
    if slide.shapes.title is not None:
        slide.shapes.title.text = title
        for para in slide.shapes.title.text_frame.paragraphs:
            for run in para.runs:
                run.font.size = Pt(28)
                run.font.bold = True
    else:
        tx = slide.shapes.add_textbox(Inches(0.5), Inches(0.3), Inches(9), Inches(1))
        tx.text_frame.text = title
        for run in tx.text_frame.paragraphs[0].runs:
            run.font.size = Pt(28)
            run.font.bold = True

    body_ph = None
    for ph in slide.placeholders:
        if ph.placeholder_format.idx != 0 and ph.has_text_frame:
            body_ph = ph
            break

    if body_ph is None:
        body_ph = slide.shapes.add_textbox(Inches(0.5), Inches(1.5), Inches(9), Inches(5.5))

    tf = body_ph.text_frame
    tf.clear()
    tf.word_wrap = True
    for j, b in enumerate(bullets):
        if j == 0:
            p = tf.paragraphs[0]
        else:
            p = tf.add_paragraph()
        run = p.add_run()
        run.text = "• " + b
        run.font.size = Pt(18)


def build_kursach_pptx(
    out_path: Path,
    *,
    fio: str,
    topic: str,
    blueprint: dict[str, Any],
    slides_data: list[dict[str, Any]],
) -> None:
    """Build the presentation by creating a fresh deck from default template.

    Loading the user-supplied template caused duplicate-slide-part conflicts because
    the template's 15 blank slides cannot be removed cleanly via python-pptx public
    API. We instead create a clean .pptx and fill it with the generated slides.
    """
    prs = Presentation()
    prs.slide_width = Inches(13.33)
    prs.slide_height = Inches(7.5)

    title_layout = _layout_by_name_or_index(prs, "Title Slide", 0)
    content_layout = _layout_by_name_or_index(prs, "Title and Content", 1)

    if not slides_data:
        slides_data = [{"title": "Курсовая работа", "bullets": []}]

    for i, sd in enumerate(slides_data):
        layout = title_layout if i == 0 else content_layout
        slide = prs.slides.add_slide(layout)

        title = sd.get("title", f"Слайд {i+1}")

        if i == 0:
            ais_name = blueprint.get("ais_name", topic)
            subtitle_lines = [
                f"Тема: «{ais_name}»",
                f"Выполнил: {fio}",
                f"Специальность: {SPECIALTY}",
                f"Группа: {GROUP}",
                f"Преподаватель: {KURSACH_TEACHER}",
                "Сургут, 2026",
            ]
            _add_title_slide(slide, title=title, subtitle_lines=subtitle_lines)
        else:
            bullets = sd.get("bullets", []) or []
            _add_content_slide(slide, title=title, bullets=bullets)

        if sd.get("notes"):
            slide.notes_slide.notes_text_frame.text = sd["notes"]

    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_path))
    logger.info("Saved kursach pptx to %s", out_path)
