"""Generate XML diagrams in draw.io format: DFD, ER (Martin), Relational."""
from __future__ import annotations

import html
from typing import Any


def _escape(text: str) -> str:
    return html.escape(str(text), quote=True)


def _mxfile_wrap(content: str, page_name: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<mxfile host="app.diagrams.net" modified="2026-05-06T00:00:00.000Z" agent="botyan" version="22.0.0">\n'
        f'  <diagram id="diag1" name="{_escape(page_name)}">\n'
        f'    <mxGraphModel dx="1422" dy="757" grid="1" gridSize="10" guides="1" '
        f'tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" '
        f'pageWidth="1169" pageHeight="826" math="0" shadow="0">\n'
        f'      <root>\n'
        f'        <mxCell id="0"/>\n'
        f'        <mxCell id="1" parent="0"/>\n'
        f'{content}'
        f'      </root>\n'
        f'    </mxGraphModel>\n'
        f'  </diagram>\n'
        f'</mxfile>\n'
    )


def _vertex(
    cell_id: str,
    value: str,
    x: int,
    y: int,
    w: int,
    h: int,
    style: str,
) -> str:
    return (
        f'        <mxCell id="{_escape(cell_id)}" value="{_escape(value)}" style="{style}" '
        f'vertex="1" parent="1">\n'
        f'          <mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/>\n'
        f'        </mxCell>\n'
    )


def _edge(
    cell_id: str,
    source: str,
    target: str,
    label: str = "",
    style: str = "endArrow=classic;html=1;rounded=0;",
) -> str:
    return (
        f'        <mxCell id="{_escape(cell_id)}" value="{_escape(label)}" style="{style}" '
        f'edge="1" parent="1" source="{_escape(source)}" target="{_escape(target)}">\n'
        f'          <mxGeometry relative="1" as="geometry"/>\n'
        f'        </mxCell>\n'
    )


def build_dfd_xml(blueprint: dict[str, Any]) -> str:
    """Combined DFD: level 0 (context) on top, level 1 below."""
    cells: list[str] = []
    dfd = blueprint.get("dfd", {})
    ais_name = blueprint.get("ais_name", "АИС")

    # ---------- Уровень 0 (контекстная) ----------
    title = (
        '        <mxCell id="title0" value="Диаграмма потоков данных. Уровень 0 (контекстная)" '
        'style="text;html=1;align=center;verticalAlign=middle;whiteSpace=wrap;fontSize=14;fontStyle=1" '
        'vertex="1" parent="1">\n'
        '          <mxGeometry x="40" y="20" width="500" height="30" as="geometry"/>\n'
        '        </mxCell>\n'
    )
    cells.append(title)

    process_style = (
        "rounded=1;whiteSpace=wrap;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;"
        "fontSize=12;arcSize=40;"
    )
    entity_style = (
        "rounded=0;whiteSpace=wrap;html=1;fillColor=#fff2cc;strokeColor=#d6b656;"
        "fontSize=12;"
    )

    # central process (AIS)
    cells.append(
        _vertex(
            "p0",
            f"0\n{ais_name}",
            x=420,
            y=180,
            w=240,
            h=100,
            style=process_style,
        )
    )

    entities = dfd.get("external_entities", []) or []
    n_ent = max(1, len(entities))
    # Place entities around center
    positions = [
        (80, 80),
        (80, 280),
        (80, 480),
        (820, 80),
        (820, 280),
        (820, 480),
        (440, 540),
    ]
    ent_id_map: dict[str, str] = {}
    for i, ent in enumerate(entities[: len(positions)]):
        cid = f"e0_{i}"
        ent_id_map[ent.get("name", f"E{i}")] = cid
        x, y = positions[i]
        cells.append(_vertex(cid, ent.get("name", f"Сущность {i+1}"), x, y, 180, 60, entity_style))

    flows = dfd.get("level0_flows", []) or []
    for i, flow in enumerate(flows):
        src_name = flow.get("from", "")
        dst_name = flow.get("to", "")
        src = ent_id_map.get(src_name) or ("p0" if src_name in (ais_name, "АИС") else None)
        dst = ent_id_map.get(dst_name) or ("p0" if dst_name in (ais_name, "АИС") else None)
        if src and dst:
            cells.append(_edge(f"f0_{i}", src, dst, flow.get("name", "")))

    # ---------- Уровень 1 (детализированная) ----------
    cells.append(
        '        <mxCell id="title1" value="Диаграмма потоков данных. Уровень 1 (детализированная)" '
        'style="text;html=1;align=center;verticalAlign=middle;whiteSpace=wrap;fontSize=14;fontStyle=1" '
        'vertex="1" parent="1">\n'
        '          <mxGeometry x="40" y="640" width="600" height="30" as="geometry"/>\n'
        '        </mxCell>\n'
    )

    store_style = (
        "shape=mxgraph.flowchart.data_storage;html=1;whiteSpace=wrap;fillColor=#d5e8d4;"
        "strokeColor=#82b366;fontSize=12;"
    )

    procs = dfd.get("level1_processes", []) or []
    proc_id_map: dict[str, str] = {}
    proc_y = 720
    proc_x_start = 200
    for i, p in enumerate(procs):
        x = proc_x_start + (i % 4) * 240
        y = proc_y + (i // 4) * 130
        cid = f"p1_{i}"
        pid_label = p.get("id", f"1.{i+1}")
        label = f"{pid_label}\n{p.get('name', '')}"
        proc_id_map[pid_label] = cid
        proc_id_map[p.get("name", "")] = cid
        cells.append(_vertex(cid, label, x, y, 200, 90, process_style))

    stores = dfd.get("data_stores", []) or []
    store_id_map: dict[str, str] = {}
    store_y = 720 + ((max(0, len(procs) - 1) // 4) + 1) * 130 + 30
    for i, s in enumerate(stores):
        x = 200 + i * 240
        cid = f"d1_{i}"
        store_id_map[s.get("name", f"D{i+1}")] = cid
        cells.append(_vertex(cid, s.get("name", f"D{i+1}"), x, store_y, 200, 60, store_style))

    # External entities for level 1 — reuse from level 0 layout area on left
    ent_l1_id_map: dict[str, str] = {}
    for i, ent in enumerate(entities[:6]):
        cid = f"el1_{i}"
        x, y = 20, 720 + i * 90
        ent_l1_id_map[ent.get("name", "")] = cid
        cells.append(_vertex(cid, ent.get("name", ""), x, y, 160, 60, entity_style))

    flows1 = dfd.get("level1_flows", []) or []
    for i, flow in enumerate(flows1):
        src_name = flow.get("from", "")
        dst_name = flow.get("to", "")
        src = (
            ent_l1_id_map.get(src_name)
            or proc_id_map.get(src_name)
            or store_id_map.get(src_name)
        )
        dst = (
            ent_l1_id_map.get(dst_name)
            or proc_id_map.get(dst_name)
            or store_id_map.get(dst_name)
        )
        if src and dst:
            cells.append(_edge(f"fl1_{i}", src, dst, flow.get("name", "")))

    return _mxfile_wrap("".join(cells), "DFD")


def _entity_box_value(name: str, columns: list[dict[str, Any]], physical: bool) -> str:
    """Return HTML-styled value for a draw.io vertex listing columns."""
    rows = [f"<b>{_escape(name)}</b>"]
    for col in columns:
        flags = []
        if col.get("pk"):
            flags.append("PK")
        if col.get("fk"):
            flags.append("FK")
        flag_str = f" [{', '.join(flags)}]" if flags else ""
        if physical:
            type_str = col.get("type", "")
            rows.append(f"{_escape(col.get('name',''))}: {_escape(type_str)}{flag_str}")
        else:
            rows.append(f"{_escape(col.get('name',''))}{flag_str}")
    return "<br/>".join(rows)


def build_er_martin_xml(blueprint: dict[str, Any]) -> str:
    """ER diagram in Martin (crow's foot) notation — entities with attributes, relationships."""
    cells: list[str] = []
    cells.append(
        '        <mxCell id="title" value="ER-диаграмма (нотация Мартина)" '
        'style="text;html=1;align=center;verticalAlign=middle;whiteSpace=wrap;fontSize=14;fontStyle=1" '
        'vertex="1" parent="1">\n'
        '          <mxGeometry x="40" y="20" width="500" height="30" as="geometry"/>\n'
        '        </mxCell>\n'
    )

    db = blueprint.get("database", {})
    tables = db.get("tables", []) or []
    fks = db.get("foreign_keys", []) or []
    fk_set: set[tuple[str, str]] = {(fk["table"], fk["column"]) for fk in fks if fk.get("column")}

    style = (
        "shape=rectangle;html=1;whiteSpace=wrap;fillColor=#fff2cc;strokeColor=#d6b656;"
        "fontSize=12;align=left;verticalAlign=top;spacingLeft=8;spacingTop=8;"
    )

    name_to_id: dict[str, str] = {}
    cols_per_row = 3
    cell_w = 230
    cell_h_base = 30
    line_h = 18
    spacing_x = 60
    spacing_y = 50
    start_x = 40
    start_y = 80

    for i, t in enumerate(tables):
        row = i // cols_per_row
        col = i % cols_per_row
        x = start_x + col * (cell_w + spacing_x)
        y = start_y + row * (cell_h_base + line_h * 8 + spacing_y)
        columns = [
            {**c, "fk": (t.get("name"), c.get("name")) in fk_set}
            for c in t.get("columns", []) or []
        ]
        h = cell_h_base + line_h * (len(columns) + 1)
        cid = f"er_{i}"
        name_to_id[t.get("name", f"T{i}")] = cid
        cells.append(_vertex(cid, _entity_box_value(t.get("comment") or t.get("name", ""), columns, physical=False), x, y, cell_w, h, style))

    edge_style = (
        "endArrow=ERmany;startArrow=ERone;html=1;rounded=0;exitX=1;exitY=0.5;"
        "exitDx=0;exitDy=0;entryX=0;entryY=0.5;entryDx=0;entryDy=0;"
    )
    for i, fk in enumerate(fks):
        src = name_to_id.get(fk.get("ref_table", ""))
        dst = name_to_id.get(fk.get("table", ""))
        if src and dst:
            cells.append(_edge(f"er_e{i}", src, dst, fk.get("column", ""), edge_style))

    return _mxfile_wrap("".join(cells), "ER-Мартин")


def build_relational_xml(blueprint: dict[str, Any]) -> str:
    """Physical/relational diagram with types."""
    cells: list[str] = []
    cells.append(
        '        <mxCell id="title" value="Реляционная (физическая) модель БД (MySQL)" '
        'style="text;html=1;align=center;verticalAlign=middle;whiteSpace=wrap;fontSize=14;fontStyle=1" '
        'vertex="1" parent="1">\n'
        '          <mxGeometry x="40" y="20" width="500" height="30" as="geometry"/>\n'
        '        </mxCell>\n'
    )

    db = blueprint.get("database", {})
    tables = db.get("tables", []) or []
    fks = db.get("foreign_keys", []) or []
    fk_set: set[tuple[str, str]] = {(fk["table"], fk["column"]) for fk in fks if fk.get("column")}

    style = (
        "shape=rectangle;html=1;whiteSpace=wrap;fillColor=#dae8fc;strokeColor=#6c8ebf;"
        "fontSize=11;align=left;verticalAlign=top;spacingLeft=8;spacingTop=8;"
    )

    name_to_id: dict[str, str] = {}
    cols_per_row = 3
    cell_w = 280
    cell_h_base = 30
    line_h = 20
    spacing_x = 50
    spacing_y = 60
    start_x = 40
    start_y = 80

    for i, t in enumerate(tables):
        row = i // cols_per_row
        col = i % cols_per_row
        x = start_x + col * (cell_w + spacing_x)
        y = start_y + row * (cell_h_base + line_h * 8 + spacing_y)
        columns = [
            {**c, "fk": (t.get("name"), c.get("name")) in fk_set}
            for c in t.get("columns", []) or []
        ]
        h = cell_h_base + line_h * (len(columns) + 1)
        cid = f"rel_{i}"
        name_to_id[t.get("name", f"T{i}")] = cid
        cells.append(_vertex(cid, _entity_box_value(t.get("name", ""), columns, physical=True), x, y, cell_w, h, style))

    edge_style = "endArrow=classic;html=1;rounded=0;"
    for i, fk in enumerate(fks):
        src = name_to_id.get(fk.get("table", ""))
        dst = name_to_id.get(fk.get("ref_table", ""))
        if src and dst:
            label = f"{fk.get('column','')} → {fk.get('ref_column','')}"
            cells.append(_edge(f"rel_e{i}", src, dst, label, edge_style))

    return _mxfile_wrap("".join(cells), "Реляционная")
