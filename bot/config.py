import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = ROOT_DIR / "templates"

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")

COLLEGE_FULL_NAME = (
    "ЧАСТНОЕ ПРОФЕССИОНАЛЬНОЕ ОБРАЗОВАТЕЛЬНОЕ УЧРЕЖДЕНИЕ "
    "«СУРГУТСКИЙ КОЛЛЕДЖ ПРЕДПРИНИМАТЕЛЬСТВА» (ЧПОУ «СКП»)"
)
SPECIALTY = "09.02.07 «Информационные системы и программирование»"
GROUP = "ИСиП 23/1"
KURSACH_TEACHER = "Гирявый Владимир Владимирович"
PRAKTIKA_TEACHER = "Кузнецов Алексей Николаевич"
CITY = "Сургут"
YEAR = "2026"
