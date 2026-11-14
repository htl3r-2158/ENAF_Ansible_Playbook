# -*- coding: utf-8 -*-
# =============================================================================
# ENAF Ziel-H2 - Filter "gns3topo_plan"
#
# Macht aus einer Topologie-Datei (topologies/<klasse>/<name>.yml) einen fertigen
# Bauplan fuer die GNS3-API und prueft ihn vorher:
#   - jeder Geraetename nur einmal, jeder Typ hat ein GNS3-Template
#   - jede Verbindung zeigt auf vorhandene Geraete, kein Port ist doppelt belegt
#   - Rechtecke/Ellipsen/Linien/Texte werden in das SVG uebersetzt, das GNS3 speichert
# Laeuft auf dem Ansible-Server (Semaphore), braucht nur die Python-Standardbibliothek.
# Dasselbe Modul nutzt tools/gns3_to_yaml.py, damit Hin- und Rueckweg identisch sind.
# =============================================================================
from __future__ import annotations

import base64
import os
import re
from xml.sax.saxutils import escape, quoteattr

LINE_TYPES = {"solid": 1, "dash": 2, "dot": 3, "dashdot": 4, "dashdotdot": 5}
LINE_TYPES_REV = {v: k for k, v in LINE_TYPES.items()}
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._()-]{0,79}$")
ADAPTER_PORT_RE = re.compile(r"^@(\d+)/(\d+)$")   # "@1/0" = Adapter 1, Port 0 (statt Interface-Name)


def _num(v):
    """15.0 -> '15.0', 2 -> '2' (so wie GNS3 die Werte schreibt)."""
    if isinstance(v, bool):
        return str(v).lower()
    return str(v)


def normalize_port(name):
    """'GigabitEthernet0/1' / 'gi 0/1' / 'Gi0/1' -> 'gi0/1', 'Ethernet0' -> 'e0'."""
    n = str(name).lower().replace(" ", "")
    for long, short in (("gigabitethernet", "gi"), ("fastethernet", "fa"), ("tengigabitethernet", "te"),
                        ("ethernet", "e"), ("serial", "s")):
        if n.startswith(long):
            n = short + n[len(long):]
            break
    return n


# ---------------------------------------------------------------------------
# Zeichnungen (Texte und Formen)
# ---------------------------------------------------------------------------
# Kurzform -> SVG-Attribut. Was nicht hier steht, wird unveraendert als Attribut uebernommen
# (Unterstrich wird zu Bindestrich, z.B. stroke_dasharray -> stroke-dasharray).
def _attr_name(key):
    return key.replace("_", "-")


def _shape_svg(kind, spec):
    spec = dict(spec)
    w = spec.pop("w")
    h = spec.pop("h")
    attrs = {}
    fill = spec.pop("fill", None)
    if fill is not None:
        attrs["fill"] = fill
        attrs["fill-opacity"] = _num(spec.pop("fill_opacity", 1.0))
    if kind == "rect":
        attrs["height"] = _num(h)
        attrs["width"] = _num(w)
    elif kind == "ellipse":
        attrs["cx"] = _num(spec.pop("cx", int(w) // 2))
        attrs["cy"] = _num(spec.pop("cy", int(h) // 2))
        attrs["rx"] = _num(spec.pop("rx", int(w) // 2))
        attrs["ry"] = _num(spec.pop("ry", int(h) // 2))
    elif kind == "line":
        attrs["x1"] = _num(spec.pop("x1", 0))
        attrs["y1"] = _num(spec.pop("y1", 0))
        attrs["x2"] = _num(spec.pop("x2", w))
        attrs["y2"] = _num(spec.pop("y2", h))
    for k, v in spec.items():
        attrs[_attr_name(k)] = _num(v)
    inner = " ".join("%s=%s" % (k, quoteattr(attrs[k])) for k in sorted(attrs))
    return '<svg height="%s" width="%s"><%s %s /></svg>' % (_num(h), _num(w), kind, inner)


def _text_svg(d):
    font = dict(d.get("font") or {})
    attrs = {
        "fill": font.pop("color", "#000000"),
        "fill-opacity": _num(font.pop("opacity", 1.0)),
        "font-family": font.pop("family", "TypeWriter"),
        "font-size": _num(float(font.pop("size", 10.0))),
    }
    if font.pop("bold", False):
        attrs["font-weight"] = "bold"
    if font.pop("italic", False):
        attrs["font-style"] = "italic"
    deco = []
    if font.pop("underline", False):
        deco.append("underline")
    if font.pop("strikeout", False):
        deco.append("line-through")
    if deco:
        attrs["text-decoration"] = " ".join(deco)
    for k, v in font.items():
        attrs[_attr_name(k)] = _num(v)
    text = str(d["text"])
    lines = text.split("\n")
    w = d.get("w", max(len(l) for l in lines) * 8 + 10)
    h = d.get("h", len(lines) * 17 + 5)
    inner = " ".join("%s=%s" % (k, quoteattr(attrs[k])) for k in sorted(attrs))
    return '<svg height="%s" width="%s"><text %s>%s</text></svg>' % (_num(h), _num(w), inner, escape(text))


IMAGE_TYPES = {".jpg": "jpeg", ".jpeg": "jpeg", ".png": "png", ".gif": "gif"}


def _image_svg(d, image_dir):
    """Bild (z. B. Hintergrund) als SVG mit eingebettetem base64. GNS3 speichert es beim Anlegen selbst
    als Datei unter project-files/images (wie ein in der GUI eingefuegtes Bild)."""
    rel = str(d["image"])
    if rel.startswith(("/", "\\")) or ".." in rel.replace("\\", "/").split("/"):
        raise ValueError("Bildpfad %r: nur relativ zur Topologie-Datei, ohne '..'" % rel)
    ext = os.path.splitext(rel)[1].lower()
    if ext not in IMAGE_TYPES:
        raise ValueError("Bild %r: nur .jpg, .png oder .gif" % rel)
    if image_dir is None:                      # nur Pruefung ohne Dateizugriff (z. B. Konverter-Kontrolle)
        data = b""
    else:
        path = os.path.join(str(image_dir), rel)
        if not os.path.isfile(path):
            raise ValueError("Bild %r fehlt (%s)" % (rel, path))
        with open(path, "rb") as f:
            data = f.read()
    w, h = _num(d.get("w", 100)), _num(d.get("h", 100))
    return ('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" height="%s" width="%s">'
            '<image height="%s" width="%s" xlink:href="data:image/%s;base64,%s" /></svg>'
            % (h, w, h, w, IMAGE_TYPES[ext], base64.b64encode(data).decode("ascii")))


def drawing_svg(d, image_dir=None):
    """Topologie-Eintrag unter 'drawings' -> SVG-String fuer die GNS3-API."""
    if "svg" in d:
        return str(d["svg"])
    if "image" in d:
        return _image_svg(d, image_dir)
    if "text" in d:
        return _text_svg(d)
    for kind in ("rect", "ellipse", "line"):
        if kind in d:
            return _shape_svg(kind, d[kind])
    raise ValueError("unbekannte Zeichnung (erwartet text, rect, ellipse, line, image oder svg)")


# ---------------------------------------------------------------------------
# Bauplan
# ---------------------------------------------------------------------------
def _endpoint(raw):
    """[R1, Gi0/1] oder 'R1 Gi0/1' -> (node, port)"""
    if isinstance(raw, (list, tuple)) and len(raw) == 2:
        return str(raw[0]), str(raw[1])
    if isinstance(raw, str) and " " in raw.strip():
        node, port = raw.strip().rsplit(" ", 1)
        return node, port
    raise ValueError("Endpunkt muss [Geraet, Port] sein, ist %r" % (raw,))


def gns3topo_plan(topo, templates=None, design=True, default_compute="vm", image_dir=None):
    templates = dict(templates or {})
    errors, warnings = [], []
    if not isinstance(topo, dict):
        return {"errors": ["Topologie-Datei ist kein YAML-Dictionary"], "warnings": []}

    name = str(topo.get("name", "")).strip()
    if not NAME_RE.match(name):
        errors.append("name fehlt oder enthaelt ungueltige Zeichen: %r" % name)

    project = {"name": name}
    for k, v in (topo.get("project") or {}).items():
        if k in ("scene_width", "scene_height", "grid_size", "drawing_grid_size", "zoom",
                 "show_grid", "show_interface_labels", "show_layers", "snap_to_grid"):
            project[k] = v
        else:
            warnings.append("project.%s wird ignoriert" % k)

    label_style = topo.get("node_label_style")
    compute = str(topo.get("compute", default_compute))

    nodes, seen = [], {}
    for i, n in enumerate(topo.get("nodes") or []):
        where = "nodes[%d]" % i
        if not isinstance(n, dict) or "name" not in n:
            errors.append("%s: name fehlt" % where)
            continue
        nname = str(n["name"])
        where = "Geraet %s" % nname
        if not NAME_RE.match(nname):
            errors.append("%s: ungueltiger Name" % where)
        if nname.lower() in seen:
            errors.append("%s: Name doppelt vergeben" % where)
        seen[nname.lower()] = nname
        template = n.get("template")
        ntype = n.get("type")
        if not template:
            if ntype is None:
                errors.append("%s: weder type noch template angegeben" % where)
            elif ntype not in templates or not templates[ntype]:
                errors.append("%s: fuer type '%s' ist kein Template in gns3topo_templates eingetragen" % (where, ntype))
            else:
                template = templates[ntype]
        try:
            x, y = int(n.get("x")), int(n.get("y"))
        except (TypeError, ValueError):
            errors.append("%s: x/y fehlen oder sind keine Zahlen" % where)
            x = y = 0
        node = {"name": nname, "type": ntype, "template": template, "x": x, "y": y,
                "compute_id": str(n.get("compute", compute)), "update": {"name": nname}}
        if n.get("properties"):
            node["update"]["properties"] = dict(n["properties"])
        if design:
            if "z" in n:
                node["update"]["z"] = int(n["z"])
            if n.get("symbol"):
                node["update"]["symbol"] = n["symbol"]
            lbl = n.get("label")
            if lbl or label_style:
                lbl = dict(lbl or {})
                node["update"]["label"] = {
                    "text": nname,
                    "style": lbl.get("style", label_style or
                                     "font-family: TypeWriter;font-size: 10.0;font-weight: bold;fill: #000000;fill-opacity: 1.0;"),
                    "x": lbl.get("x"), "y": lbl.get("y"), "rotation": lbl.get("rotation", 0)}
                if lbl.get("x") is None or lbl.get("y") is None:
                    # ohne Position berechnet GNS3 sie selbst
                    del node["update"]["label"]["x"], node["update"]["label"]["y"]
        nodes.append(node)

    links, used = [], {}
    for i, l in enumerate(topo.get("links") or []):
        where = "links[%d]" % i
        try:
            ends = [_endpoint(l["a"]), _endpoint(l["b"])]
        except (KeyError, TypeError, ValueError) as e:
            errors.append("%s: %s" % (where, e))
            continue
        where = "Verbindung %s %s <-> %s %s" % (ends[0][0], ends[0][1], ends[1][0], ends[1][1])
        ok = True
        for node, port in ends:
            if node.lower() not in seen:
                errors.append("%s: Geraet '%s' gibt es nicht" % (where, node))
                ok = False
                continue
            key = (node.lower(), normalize_port(port))
            if key in used:
                errors.append("%s: Port %s %s ist schon belegt (%s)" % (where, node, port, used[key]))
                ok = False
            used[key] = where
        if not ok:
            continue
        link = {"a": {"node": seen[ends[0][0].lower()], "port": ends[0][1]},
                "b": {"node": seen[ends[1][0].lower()], "port": ends[1][1]}}
        style = l.get("style")
        if design and style:
            t = style.get("type", "solid")
            link["link_style"] = {"color": style.get("color", "#000000"),
                                  "width": int(style.get("width", 2)),
                                  "type": LINE_TYPES.get(t, t) if isinstance(t, str) else int(t)}
        links.append(link)

    drawings = []
    if design:
        for i, d in enumerate(topo.get("drawings") or []):
            try:
                drawings.append({"svg": drawing_svg(d, image_dir), "x": int(d.get("x", 0)), "y": int(d.get("y", 0)),
                                 "z": int(d.get("z", 1)), "rotation": int(d.get("rotation", 0)),
                                 "locked": bool(d.get("locked", False))})
            except (KeyError, TypeError, ValueError) as e:
                errors.append("drawings[%d]: %s" % (i, e))

    if not nodes:
        errors.append("keine Geraete (nodes) in der Topologie")

    return {
        "project": project,
        "nodes": nodes,
        "links": links,
        "drawings": drawings,
        "templates": sorted({n["template"] for n in nodes if n["template"]}),
        "computes": sorted({n["compute_id"] for n in nodes}),
        "errors": errors,
        "warnings": warnings,
        "summary": "%s: %d Geraete, %d Verbindungen, %d Zeichnungen" % (name, len(nodes), len(links), len(drawings)),
    }


class FilterModule(object):
    def filters(self):
        return {"gns3topo_plan": gns3topo_plan}
