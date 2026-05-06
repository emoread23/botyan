"""Generate a console Python client application based on the project blueprint.

We build the code programmatically from the blueprint instead of asking the LLM to
return Python source embedded in JSON — that combination is fragile (escape issues)
and the data-driven approach produces correct, working code for any topic.
"""
from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


def _python_str(value: str) -> str:
    return repr(str(value))


def _params_signature(params: list[dict[str, Any]]) -> str:
    in_params = [p for p in params or [] if (p.get("direction") or "IN").upper() == "IN"]
    return ", ".join(p.get("name", f"p{i}") for i, p in enumerate(in_params))


def _proc_function(proc: dict[str, Any]) -> str:
    name = proc.get("name", "Proc")
    purpose = proc.get("purpose", "")
    params = proc.get("params", []) or []
    in_params = [p for p in params if (p.get("direction") or "IN").upper() == "IN"]

    fn_name = f"call_{name}"
    body_lines: list[str] = []
    body_lines.append(f"def {fn_name}(conn):")
    body_lines.append(f'    """{purpose}"""')
    body_lines.append(f'    print(\"--- {purpose or name} ---\")')

    arg_names: list[str] = []
    used: set[str] = set()
    for p in in_params:
        raw_name = p.get("name", "arg")
        if raw_name.startswith("p_"):
            pname = raw_name[2:]
        elif raw_name.startswith("_"):
            pname = raw_name.lstrip("_")
        else:
            pname = raw_name
        # ensure it's a valid identifier and unique
        pname = pname or "arg"
        if not pname.isidentifier():
            pname = "arg"
        base = pname
        i = 1
        while pname in used or pname in {"conn", "cur", "raw", "result", "rows"}:
            pname = f"{base}_{i}"
            i += 1
        used.add(pname)
        ptype = p.get("type", "VARCHAR(255)").upper()
        prompt_text = f"{pname}: "
        body_lines.append(f"    raw = input({_python_str(prompt_text)}).strip()")
        if "INT" in ptype or "DECIMAL" in ptype or "NUMERIC" in ptype or "FLOAT" in ptype or "DOUBLE" in ptype:
            body_lines.append("    if raw == '':")
            body_lines.append(f"        {pname} = None")
            body_lines.append("    else:")
            body_lines.append("        try:")
            if "INT" in ptype:
                body_lines.append(f"            {pname} = int(raw)")
            else:
                body_lines.append(f"            {pname} = float(raw)")
            body_lines.append("        except ValueError:")
            body_lines.append(f"            print('Неверный формат числа'); return")
        elif "DATE" in ptype or "TIME" in ptype:
            body_lines.append(f"    {pname} = raw or None")
        else:
            body_lines.append(f"    {pname} = raw")
        arg_names.append(pname)

    body_lines.append("    cur = conn.cursor()")
    body_lines.append("    try:")
    args_tuple = ", ".join(arg_names) + ("," if arg_names else "")
    body_lines.append(f"        cur.callproc({_python_str(name)}, ({args_tuple}))")
    body_lines.append("        try:")
    body_lines.append("            rows = cur.fetchall()")
    body_lines.append("            if rows:")
    body_lines.append("                for r in rows:")
    body_lines.append("                    print(r)")
    body_lines.append("        except Exception:")
    body_lines.append("            pass")
    body_lines.append("        conn.commit()")
    body_lines.append("        print('Готово.')")
    body_lines.append("    except Exception as exc:")
    body_lines.append("        conn.rollback()")
    body_lines.append("        print(f'Ошибка: {exc}')")
    body_lines.append("    finally:")
    body_lines.append("        cur.close()")
    body_lines.append("")
    return "\n".join(body_lines)


def _view_function(view: dict[str, Any]) -> str:
    name = view.get("name", "View")
    purpose = view.get("purpose", "")
    fn_name = f"show_{name}"
    return (
        f"def {fn_name}(conn):\n"
        f'    """{purpose}"""\n'
        f"    print({_python_str('--- ' + (purpose or name) + ' ---')})\n"
        "    cur = conn.cursor()\n"
        "    try:\n"
        f"        cur.execute({_python_str(f'SELECT * FROM {name}')})\n"
        "        rows = cur.fetchall()\n"
        "        if not rows:\n"
        "            print('Нет данных.')\n"
        "            return\n"
        "        cols = [d[0] for d in cur.description]\n"
        "        print(' | '.join(cols))\n"
        "        for r in rows:\n"
        "            print(' | '.join(str(v) if v is not None else '' for v in r))\n"
        "    finally:\n"
        "        cur.close()\n"
        "\n"
    )


def _menu_table_function() -> str:
    return (
        "def show_table(conn, table_name):\n"
        "    cur = conn.cursor()\n"
        "    try:\n"
        "        cur.execute(f'SELECT * FROM {table_name} LIMIT 50')\n"
        "        rows = cur.fetchall()\n"
        "        if not rows:\n"
        "            print('Таблица пуста.')\n"
        "            return\n"
        "        cols = [d[0] for d in cur.description]\n"
        "        print(' | '.join(cols))\n"
        "        for r in rows:\n"
        "            print(' | '.join(str(v) if v is not None else '' for v in r))\n"
        "    finally:\n"
        "        cur.close()\n"
        "\n"
    )


def _build_main_py(blueprint: dict[str, Any]) -> str:
    db = blueprint.get("database", {})
    procs = db.get("procedures", []) or []
    views = db.get("views", []) or []
    tables = db.get("tables", []) or []
    ais_name = blueprint.get("ais_name", "АИС")

    parts: list[str] = []
    parts.append('"""Консольное клиентское приложение АИС.\n\nВзаимодействие с БД через хранимые процедуры и представления.\n"""')
    parts.append("from db import get_connection")
    parts.append("")
    parts.append(_menu_table_function())

    for p in procs:
        parts.append(_proc_function(p))

    for v in views:
        parts.append(_view_function(v))

    # Build the main loop with menu
    parts.append("def main():")
    parts.append(f'    print("=== {ais_name} — консольный клиент ===")')
    parts.append("    conn = get_connection()")
    parts.append("    try:")
    parts.append("        while True:")
    parts.append("            print()")
    parts.append('            print("Меню:")')
    idx = 1
    actions = []
    for p in procs:
        purpose = p.get("purpose", p.get("name", ""))
        parts.append(f'            print({_python_str(f" {idx}. {purpose}")})')
        actions.append((str(idx), f"call_{p.get('name','proc')}", "proc"))
        idx += 1
    for v in views:
        purpose = v.get("purpose", v.get("name", ""))
        parts.append(f'            print({_python_str(f" {idx}. {purpose}")})')
        actions.append((str(idx), f"show_{v.get('name','view')}", "view"))
        idx += 1
    for t in tables[:5]:
        tname = t.get("name", "")
        comment = t.get("comment", tname)
        parts.append(f'            print({_python_str(f" {idx}. Просмотреть таблицу: {comment}")})')
        actions.append((str(idx), tname, "table"))
        idx += 1
    parts.append('            print(" 0. Выход")')
    parts.append("            choice = input('Выбор: ').strip()")
    parts.append("            if choice == '0':")
    parts.append("                break")
    for choice_str, target, kind in actions:
        parts.append(f"            elif choice == {_python_str(choice_str)}:")
        if kind == "table":
            parts.append(f"                show_table(conn, {_python_str(target)})")
        else:
            parts.append(f"                {target}(conn)")
    parts.append("            else:")
    parts.append("                print('Неверный пункт меню')")
    parts.append("    finally:")
    parts.append("        conn.close()")
    parts.append("")
    parts.append("if __name__ == '__main__':")
    parts.append("    main()")
    parts.append("")

    return "\n".join(parts)


def _build_db_py() -> str:
    return (
        '"""Подключение к MySQL через PyMySQL."""\n'
        "import configparser\n"
        "import os\n"
        "from pathlib import Path\n"
        "\n"
        "import pymysql\n"
        "\n"
        "\n"
        "def get_connection():\n"
        "    cfg_path = Path(__file__).resolve().parent / 'config.ini'\n"
        "    cfg = configparser.ConfigParser()\n"
        "    if cfg_path.exists():\n"
        "        cfg.read(cfg_path, encoding='utf-8')\n"
        "        section = cfg['mysql']\n"
        "        host = section.get('host', 'localhost')\n"
        "        port = section.getint('port', 3306)\n"
        "        user = section.get('user', 'manager_user')\n"
        "        password = section.get('password', '')\n"
        "        database = section.get('database', 'ais_db')\n"
        "    else:\n"
        "        host = os.environ.get('DB_HOST', 'localhost')\n"
        "        port = int(os.environ.get('DB_PORT', '3306'))\n"
        "        user = os.environ.get('DB_USER', 'manager_user')\n"
        "        password = os.environ.get('DB_PASSWORD', '')\n"
        "        database = os.environ.get('DB_NAME', 'ais_db')\n"
        "    return pymysql.connect(\n"
        "        host=host,\n"
        "        port=port,\n"
        "        user=user,\n"
        "        password=password,\n"
        "        database=database,\n"
        "        charset='utf8mb4',\n"
        "    )\n"
    )


def _build_config_ini() -> str:
    return (
        "[mysql]\n"
        "host = localhost\n"
        "port = 3306\n"
        "user = manager_user\n"
        "password = Manager#2026\n"
        "database = ais_db\n"
    )


def _build_readme(ais_name: str) -> str:
    return (
        f"# {ais_name} — клиентское приложение\n\n"
        "## Запуск\n\n"
        "1. Установить MySQL 8.\n"
        "2. Выполнить скрипты в папке `db/` в порядке: `schema.sql`, `data.sql`,\n"
        "   `procedures.sql`, `roles.sql`.\n"
        "3. Установить зависимости: `pip install -r requirements.txt`\n"
        "4. Отредактировать `config.ini` (логин/пароль).\n"
        "5. Запустить: `python main.py`.\n"
    )


def generate_console_app(*, topic: str, blueprint: dict[str, Any]) -> dict[str, str]:
    """Build a Python console client deterministically from the blueprint."""
    main_py = _build_main_py(blueprint)
    db_py = _build_db_py()
    config_ini = _build_config_ini()
    readme = _build_readme(blueprint.get("ais_name", topic))

    # Sanity-check: make sure main.py is at least syntactically parseable.
    try:
        compile(main_py, "main.py", "exec")
    except SyntaxError as exc:
        logger.warning("Generated main.py has SyntaxError: %s", exc)
        main_py = (
            '"""Консольное клиентское приложение АИС."""\n'
            "from db import get_connection\n\n"
            "def main():\n"
            f'    print("=== {blueprint.get("ais_name","АИС")} ===")\n'
            "    conn = get_connection()\n"
            "    print('Подключение установлено. Реализуйте свою логику здесь.')\n"
            "    conn.close()\n\n"
            "if __name__ == '__main__':\n"
            "    main()\n"
        )

    return {
        "main_py": main_py,
        "db_py": db_py,
        "config_ini": config_ini,
        "readme": readme,
    }
