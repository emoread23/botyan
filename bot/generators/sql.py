"""Generate SQL scripts (MySQL 8) from blueprint: schema, data, procedures, roles."""
from __future__ import annotations

from typing import Any


def _quote(value: Any) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, (int, float)):
        return str(value)
    s = str(value).replace("\\", "\\\\").replace("'", "\\'")
    return f"'{s}'"


def build_schema_sql(blueprint: dict[str, Any]) -> str:
    db = blueprint.get("database", {})
    db_name = "ais_db"
    lines: list[str] = []
    lines.append("-- Схема базы данных")
    lines.append(f"-- АИС: {blueprint.get('ais_name', '')}")
    lines.append("")
    lines.append("SET FOREIGN_KEY_CHECKS = 0;")
    lines.append(f"DROP DATABASE IF EXISTS {db_name};")
    lines.append(
        f"CREATE DATABASE {db_name} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
    )
    lines.append(f"USE {db_name};")
    lines.append("")
    lines.append("SET FOREIGN_KEY_CHECKS = 1;")
    lines.append("")

    tables = db.get("tables", []) or []
    fks = db.get("foreign_keys", []) or []

    for t in tables:
        tname = t.get("name", "")
        comment = t.get("comment", "")
        lines.append(f"-- Таблица: {comment or tname}")
        lines.append(f"DROP TABLE IF EXISTS {tname};")
        col_defs: list[str] = []
        pk_cols: list[str] = []
        for c in t.get("columns", []) or []:
            parts = [c.get("name", ""), c.get("type", "VARCHAR(255)")]
            if c.get("not_null"):
                parts.append("NOT NULL")
            if c.get("auto_increment"):
                parts.append("AUTO_INCREMENT")
            if c.get("default") is not None:
                parts.append(f"DEFAULT {c['default']}")
            if c.get("unique"):
                parts.append("UNIQUE")
            if c.get("comment"):
                parts.append(f"COMMENT {_quote(c['comment'])}")
            if c.get("pk"):
                pk_cols.append(c.get("name", ""))
            col_defs.append("    " + " ".join(p for p in parts if p))
        if pk_cols:
            col_defs.append("    PRIMARY KEY (" + ", ".join(pk_cols) + ")")

        # Inline foreign keys for this table
        for fk in fks:
            if fk.get("table") == tname:
                col_defs.append(
                    f"    FOREIGN KEY ({fk.get('column','')}) REFERENCES "
                    f"{fk.get('ref_table','')} ({fk.get('ref_column','id')}) "
                    f"ON DELETE {fk.get('on_delete','RESTRICT')} "
                    f"ON UPDATE {fk.get('on_update','CASCADE')}"
                )

        lines.append(f"CREATE TABLE {tname} (")
        lines.append(",\n".join(col_defs))
        lines.append(f") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT={_quote(comment)};")
        lines.append("")

    return "\n".join(lines) + "\n"


def build_data_sql(blueprint: dict[str, Any]) -> str:
    db = blueprint.get("database", {})
    sample = db.get("sample_data", {}) or {}
    lines = ["-- Тестовые данные", "USE ais_db;", ""]
    for table_name, rows in sample.items():
        if not rows:
            continue
        cols = list(rows[0].keys())
        lines.append(f"-- Данные таблицы {table_name}")
        for row in rows:
            values = [_quote(row.get(c)) for c in cols]
            lines.append(
                f"INSERT INTO {table_name} ({', '.join(cols)}) VALUES ({', '.join(values)});"
            )
        lines.append("")
    return "\n".join(lines) + "\n"


def build_procedures_sql(blueprint: dict[str, Any]) -> str:
    db = blueprint.get("database", {})
    lines = ["-- Хранимые процедуры, функции, представления, триггеры", "USE ais_db;", ""]

    # Views
    for v in db.get("views", []) or []:
        lines.append(f"-- Представление: {v.get('purpose','')}")
        lines.append(f"DROP VIEW IF EXISTS {v.get('name','')};")
        lines.append(f"CREATE VIEW {v.get('name','')} AS")
        lines.append(v.get("body", "SELECT 1") + ";")
        lines.append("")

    # Procedures
    for p in db.get("procedures", []) or []:
        params = []
        for prm in p.get("params", []) or []:
            params.append(f"{prm.get('direction','IN')} {prm.get('name','')} {prm.get('type','VARCHAR(255)')}")
        param_str = ", ".join(params)
        lines.append(f"-- Процедура: {p.get('purpose','')}")
        lines.append(f"DROP PROCEDURE IF EXISTS {p.get('name','')};")
        lines.append("DELIMITER //")
        lines.append(f"CREATE PROCEDURE {p.get('name','')}({param_str})")
        lines.append("BEGIN")
        body = p.get("body", "").rstrip()
        if not body.endswith(";"):
            body = body + ";"
        for line in body.splitlines():
            lines.append("    " + line.strip())
        lines.append("END//")
        lines.append("DELIMITER ;")
        lines.append("")

    # Triggers
    for t in db.get("triggers", []) or []:
        lines.append(f"-- Триггер: {t.get('purpose','')}")
        lines.append(f"DROP TRIGGER IF EXISTS {t.get('name','')};")
        lines.append("DELIMITER //")
        lines.append(
            f"CREATE TRIGGER {t.get('name','')} {t.get('timing','AFTER')} {t.get('event','INSERT')} "
            f"ON {t.get('table','')}"
        )
        lines.append("FOR EACH ROW")
        lines.append("BEGIN")
        body = t.get("body", "").rstrip()
        if not body.endswith(";"):
            body = body + ";"
        for line in body.splitlines():
            lines.append("    " + line.strip())
        lines.append("END//")
        lines.append("DELIMITER ;")
        lines.append("")

    # Queries (as comments + SELECT)
    queries = db.get("queries", []) or []
    if queries:
        lines.append("-- Примеры SQL-запросов к БД:")
        for q in queries:
            lines.append(f"-- {q.get('name','')}: {q.get('purpose','')}")
            sql = q.get("sql", "").rstrip().rstrip(";")
            lines.append(sql + ";")
            lines.append("")

    return "\n".join(lines) + "\n"


def build_roles_sql(blueprint: dict[str, Any]) -> str:
    db = blueprint.get("database", {})
    lines = ["-- Роли и пользователи БД", "USE ais_db;", ""]
    roles = db.get("roles", []) or []
    users = db.get("users", []) or []

    for r in roles:
        lines.append(f"-- Роль: {r.get('description','')}")
        lines.append(f"DROP ROLE IF EXISTS {r.get('name','')};")
        lines.append(f"CREATE ROLE {r.get('name','')};")
        # Default grants by role pattern
        rname_lower = r.get("name", "").lower()
        if "admin" in rname_lower:
            lines.append(f"GRANT ALL PRIVILEGES ON ais_db.* TO {r.get('name','')};")
        else:
            for v in db.get("views", []) or []:
                lines.append(f"GRANT SELECT ON ais_db.{v.get('name','')} TO {r.get('name','')};")
            for p in db.get("procedures", []) or []:
                lines.append(f"GRANT EXECUTE ON PROCEDURE ais_db.{p.get('name','')} TO {r.get('name','')};")
        lines.append("")

    for u in users:
        lines.append(f"-- Пользователь: {u.get('name','')}")
        lines.append(f"DROP USER IF EXISTS '{u.get('name','')}'@'%';")
        lines.append(
            f"CREATE USER '{u.get('name','')}'@'%' IDENTIFIED BY '{u.get('password','')}';"
        )
        lines.append(f"GRANT {u.get('role','')} TO '{u.get('name','')}'@'%';")
        lines.append(f"SET DEFAULT ROLE {u.get('role','')} TO '{u.get('name','')}'@'%';")
        lines.append("")

    lines.append("FLUSH PRIVILEGES;")
    return "\n".join(lines) + "\n"
