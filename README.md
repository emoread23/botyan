# Botyan — Telegram-бот для генерации курсовой и учебных практик

Бот по теме курсовой и теме практики, заданным пользователем, генерирует комплект учебных артефактов и присылает их в Telegram готовыми файлами.

## Что делает

При `/start` бот спрашивает 3 поля:

1. **Тема курсовой работы** (по дисциплине «Технология разработки и защиты баз данных»)
2. **ФИО студента** (подставляется во все документы)
3. **Тема учебной/производственной практики** (придумывает пользователь)

После заполнения бот через Google Gemini генерирует контент под темы и присылает 2 ZIP-архива.

## Курсовая (ZIP)

- `diagrams/dfd.drawio.xml` — DFD-диаграмма (нотация Гейна-Сарсона), draw.io
- `diagrams/er_martin.drawio.xml` — ER-диаграмма (нотация Мартина)
- `diagrams/relational.drawio.xml` — реляционная модель (физическая)
- `db/schema.sql` — таблицы, ключи, индексы, ограничения целостности (MySQL)
- `db/data.sql` — тестовые данные
- `db/procedures.sql` — хранимые процедуры, триггеры, представления, функции
- `db/roles.sql` — роли и пользователи БД
- `app/main.py` — консольное Python-приложение (CRUD через хранимки)
- `app/db.py` — модуль подключения к БД
- `app/requirements.txt` — зависимости приложения
- `Документация_<ФИО>.docx` — документация (по шаблону СКП Сургут)
- `Презентация_<ФИО>.pptx` — презентация (15+ слайдов)

## Практика (ZIP)

- `Отчет_УП_ПМ01_<ФИО>.docx` — отчёт по учебной практике ПМ.01
- `Отчет_УП_ПМ02_<ФИО>.docx` — отчёт по учебной практике ПМ.02
- `prilozheniya/...` — приложения (исходники .py, ТЗ, схемы)

## Запуск локально

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # заполни TELEGRAM_BOT_TOKEN и GEMINI_API_KEY
python -m bot.main
```

## Деплой

Бот деплоится на Fly.io. См. `fly.toml` и `Dockerfile`.

## Архитектура

```
bot/
├── main.py               — entrypoint, polling
├── handlers.py           — /start, ConversationHandler
├── llm.py                — Gemini API клиент
├── prompts.py            — промпты для генерации
└── generators/
    ├── kursach.py        — курсовая (диаграммы, БД, код, .docx, .pptx)
    ├── praktika.py       — практика (УП ПМ01/02)
    ├── diagrams.py       — XML-диаграммы draw.io
    ├── docx_render.py    — рендер .docx по шаблону
    ├── pptx_render.py    — рендер .pptx
    ├── sql.py            — генератор SQL-скриптов
    └── console_app.py    — генератор консольного Python-клиента

templates/                — шаблоны документации (.docx, .pptx)
```

## Лимиты

Gemini 2.5 Flash на бесплатном тарифе — 250 запросов в день, 10 RPM. На один комплект уходит ~5 запросов (blueprint, prose, slides, pm01, pm02).
