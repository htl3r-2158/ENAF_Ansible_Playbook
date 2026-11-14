#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# =============================================================================
# ENAF Ziel-H2 - GNS3-Projekt (.gns3 oder .gns3project) -> Topologie-YAML
#
# Aufruf (auf jedem PC mit Python 3 + PyYAML, z.B. auf dem Ansible-Server):
#   python3 tools/gns3_to_yaml.py PLF_Vorbereitung_NovaTech.gns3 --klasse 1 \
#           -o topologies/klasse1/plf_vorbereitung_novatech.yml
#
# Uebernimmt: Geraete (Typ, Position, Symbol, Beschriftung), Verbindungen (Interface-Namen,
# Linienstil) und alle Texte/Rechtecke/Ellipsen/Linien. Bilder (z.B. eingefuegte Grafiken)
# sind nur in einem .gns3project enthalten (GNS3: File > Export portable project).
# Jede Zeichnung wird zur Kontrolle zurueckuebersetzt und mit dem Original verglichen;
# was sich nicht 1:1 als Kurzform darstellen laesst, bleibt als SVG erhalten.
# =============================================================================
import argparse
import struct
import importlib.util
import io
import json
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "gns3topo", os.path.join(HERE, "..", "roles", "gns3topo", "filter_plugins", "gns3topo.py"))
gns3topo = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gns3topo)

# Erkennung des Geraetetyps (Schluessel in gns3topo_templates). Reihenfolge zaehlt.
TYPE_RULES = [
    ("iosvl2", lambda n, p: "vios_l2" in str(p.get("hda_disk_image", "")).lower() or "iosv_l2" in str(n.get("symbol", ""))),
    ("iosv", lambda n, p: re.search(r"vios-|vios_", str(p.get("hda_disk_image", "")).lower()) is not None or "iosv_virl" in str(n.get("symbol", ""))),
    ("csr1000v", lambda n, p: "csr1000v" in str(p.get("hda_disk_image", "")).lower()),
]
BUILTIN_TYPES = {"vpcs": "vpcs", "ethernet_switch": "ethernet_switch", "ethernet_hub": "ethernet_hub",
                 "cloud": "cloud", "nat": "nat"}
DEFAULT_SWITCH_PORTS = [{"ethertype": "0x8100", "name": "Ethernet%d" % i, "port_number": i, "type": "access", "vlan": 1}
                        for i in range(8)]


def node_type(n, warnings):
    nt = n["node_type"]
    if nt in BUILTIN_TYPES:
        return BUILTIN_TYPES[nt]
    p = n.get("properties") or {}
    for t, rule in TYPE_RULES:
        if rule(n, p):
            return t
    t = "%s_%s" % (nt, (n.get("template_id") or "unbekannt")[:8])
    warnings.append("Typ von %s nicht erkannt -> '%s' (in gns3topo_templates eintragen oder type anpassen)" % (n["name"], t))
    return t


def port_names(n):
    """(adapter, port) -> Interface-Name, wie GNS3 2.2 sie vergibt (StandardPortFactory)."""
    nt = n["node_type"]
    p = n.get("properties") or {}
    if nt == "vpcs":
        return {(0, 0): "Ethernet0"}
    if nt in ("ethernet_switch", "ethernet_hub", "cloud", "nat"):
        return {(0, pm["port_number"]): pm["name"] for pm in p.get("ports_mapping") or []}
    fmt = n.get("port_name_format") or "Ethernet{0}"
    seg_size = n.get("port_segment_size") or 0
    first = n.get("first_port_name") or ""
    custom = {c["adapter_number"]: c for c in n.get("custom_adapters") or []}
    adapters = p.get("ethernet_adapters", p.get("adapters", 1))
    names, iface, seg = {}, 0, 0
    for a in range(int(adapters)):
        c = custom.get(a, {})
        if first and a == 0:
            names[(a, 0)] = c.get("port_name", first)
            continue
        name = fmt.format(iface, seg, adapter=a, port0=iface, port1=iface + 1, segment0=seg, segment1=seg + 1)
        names[(a, 0)] = c.get("port_name", name)
        iface += 1
        if seg_size and iface % seg_size == 0:
            seg += 1
            iface = 0
    return names


def parse_style(style):
    out = {}
    for part in (style or "").split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            out[k.strip()] = v.strip()
    return out


def _num(v):
    f = float(v)
    return int(f) if f.is_integer() and "." not in v else f


def svg_to_short(svg):
    """SVG einer GNS3-Zeichnung -> Kurzform (dict) oder None, wenn nicht 1:1 moeglich."""
    try:
        root = ET.fromstring(svg)
    except ET.ParseError:
        return None
    if root.tag != "svg" or len(root) != 1 or set(root.attrib) - {"height", "width"}:
        return None
    el = root[0]
    a = dict(el.attrib)
    w, h = _num(root.get("width", "0")), _num(root.get("height", "0"))
    if el.tag == "text":
        if len(el):
            return None
        font = {}
        font["family"] = a.pop("font-family", "TypeWriter")
        font["size"] = _num(a.pop("font-size", "10.0"))
        if a.pop("font-weight", "") == "bold":
            font["bold"] = True
        if a.pop("font-style", "") == "italic":
            font["italic"] = True
        deco = a.pop("text-decoration", "")
        if "underline" in deco:
            font["underline"] = True
        if "line-through" in deco:
            font["strikeout"] = True
        col = a.pop("fill", "#000000")
        if col != "#000000":
            font["color"] = col
        op = a.pop("fill-opacity", "1.0")
        if float(op) != 1.0:
            font["opacity"] = _num(op)
        if a:
            return None
        return {"text": el.text or "", "font": font, "w": w, "h": h}
    if el.tag in ("rect", "ellipse", "line") and not len(el) and not (el.text or "").strip():
        spec = {"w": w, "h": h}
        if el.tag == "rect":
            if a.pop("width", None) != root.get("width") or a.pop("height", None) != root.get("height"):
                return None
        if el.tag == "ellipse":
            for k in ("cx", "cy", "rx", "ry"):
                spec[k] = _num(a.pop(k))
        if el.tag == "line":
            for k in ("x1", "y1", "x2", "y2"):
                spec[k] = _num(a.pop(k))
        if "fill" in a:
            spec["fill"] = a.pop("fill")
            op = a.pop("fill-opacity", "1.0")
            if float(op) != 1.0:
                spec["fill_opacity"] = _num(op)
        for k, v in a.items():
            try:
                spec[k.replace("-", "_")] = _num(v)
            except ValueError:
                spec[k.replace("-", "_")] = v
        return {el.tag: spec}
    return None


def same_svg(a, b):
    try:
        ra, rb = ET.fromstring(a), ET.fromstring(b)
    except ET.ParseError:
        return a == b

    def canon(e):
        attrs = {}
        for k, v in e.attrib.items():
            try:
                attrs[k] = float(v)
            except ValueError:
                attrs[k] = v
        return (e.tag, attrs, (e.text or ""), [canon(c) for c in e])
    return canon(ra) == canon(rb)


def load_project(path):
    """liefert (projekt-dict, {bilddatei: svg-inhalt})"""
    if zipfile.is_zipfile(path):
        z = zipfile.ZipFile(path)
        gns3 = [n for n in z.namelist() if n.endswith(".gns3") and "/" not in n.strip("/")]
        if not gns3:
            sys.exit("Im Archiv ist keine .gns3-Datei: %s" % path)
        proj = json.loads(z.read(gns3[0]).decode("utf-8"))
        images = {}
        for n in z.namelist():
            if "/images/" in n and n.endswith(".svg"):
                images[os.path.basename(n)] = z.read(n).decode("utf-8", "replace")
            elif "/images/" in n and os.path.splitext(n)[1].lower() in gns3topo.IMAGE_TYPES:
                images[os.path.basename(n)] = z.read(n)          # Bild (jpg/png/gif) als Bytes
        return proj, images
    with io.open(path, encoding="utf-8") as f:
        proj = json.load(f)
    # .gns3 im Projektordner: eingefuegte Bilder liegen daneben unter project-files/images
    images = {}
    img_dir = os.path.join(os.path.dirname(os.path.abspath(path)), "project-files", "images")
    if os.path.isdir(img_dir):
        for n in os.listdir(img_dir):
            ext = os.path.splitext(n)[1].lower()
            if ext == ".svg":
                with io.open(os.path.join(img_dir, n), encoding="utf-8", errors="replace") as f:
                    images[n] = f.read()
            elif ext in gns3topo.IMAGE_TYPES:
                with open(os.path.join(img_dir, n), "rb") as f:
                    images[n] = f.read()
    return proj, images


def image_size(data):
    """(Breite, Hoehe) eines JPEG/PNG/GIF aus dem Dateikopf, sonst None"""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", data[16:24])
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return struct.unpack("<HH", data[6:10])
    if data[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker, size = data[i + 1], struct.unpack(">H", data[i + 2:i + 4])[0]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                h, w = struct.unpack(">HH", data[i + 5:i + 9])
                return w, h
            i += 2 + size
    return None


def convert(proj, images, klasse=None, beschreibung=None, source=None, image_files=None):
    """image_files: dict, in das eingefuegte Bilder als {relativer Pfad: Bytes} geschrieben werden (None = Bilder weglassen)"""
    warnings = []
    t = proj["topology"]
    by_id = {n["node_id"]: n for n in t["nodes"]}
    types = {n["node_id"]: node_type(n, warnings) for n in t["nodes"]}

    styles = [n.get("label", {}).get("style") for n in t["nodes"] if n.get("label", {}).get("style")]
    common_style = max(set(styles), key=styles.count) if styles else None

    nodes = []
    for n in sorted(t["nodes"], key=lambda n: (n["y"], n["x"])):
        e = {"name": n["name"], "type": types[n["node_id"]], "x": n["x"], "y": n["y"]}
        if n.get("compute_id") not in (None, "vm"):
            e["compute"] = n["compute_id"]
        if n.get("z", 1) != 1:
            e["z"] = n["z"]
        if n.get("symbol"):
            e["symbol"] = n["symbol"]
        lbl = n.get("label") or {}
        if lbl:
            le = {"x": lbl.get("x"), "y": lbl.get("y")}
            if lbl.get("rotation"):
                le["rotation"] = lbl["rotation"]
            if lbl.get("style") and lbl.get("style") != common_style:
                le["style"] = lbl["style"]
            if lbl.get("text") and lbl["text"] != n["name"]:
                warnings.append("Beschriftung von %s weicht vom Namen ab (%r) - es wird der Name verwendet" % (n["name"], lbl["text"]))
            e["label"] = le
        props = n.get("properties") or {}
        if n["node_type"] == "ethernet_switch" and props.get("ports_mapping") and props["ports_mapping"] != DEFAULT_SWITCH_PORTS:
            e["properties"] = {"ports_mapping": props["ports_mapping"]}
        nodes.append(e)

    ports = {nid: port_names(n) for nid, n in by_id.items()}
    links = []
    for l in t["links"]:
        ends = []
        for ep in l["nodes"]:
            n = by_id[ep["node_id"]]
            pname = ports[ep["node_id"]].get((ep["adapter_number"], ep["port_number"]))
            if pname is None:
                pname = "@%d/%d" % (ep["adapter_number"], ep["port_number"])
                warnings.append("Port-Name fuer %s Adapter %d/%d nicht bestimmbar -> %s" % (
                    n["name"], ep["adapter_number"], ep["port_number"], pname))
            ends.append([n["name"], pname])
        e = {"a": ends[0], "b": ends[1]}
        ls = l.get("link_style") or {}
        if ls:
            st = {}
            if ls.get("color", "#000000") != "#000000":
                st["color"] = ls["color"]
            st["width"] = ls.get("width", 2)
            st["type"] = gns3topo.LINE_TYPES_REV.get(ls.get("type", 1), ls.get("type", 1))
            e["style"] = st
        if l.get("suspend"):
            warnings.append("Verbindung %s <-> %s ist im Original unterbrochen (suspend) - wird normal angelegt" % (ends[0][0], ends[1][0]))
        links.append(e)

    drawings, raw = [], 0
    for d in t.get("drawings", []):
        base = {"x": d["x"], "y": d["y"]}
        if d.get("z", 1) != 1:
            base["z"] = d["z"]
        if d.get("rotation"):
            base["rotation"] = d["rotation"]
        if d.get("locked"):
            base["locked"] = True
        svg = d["svg"]
        if not svg.lstrip().startswith("<"):
            if isinstance(images.get(svg), bytes):        # eingefuegtes Bild (jpg/png/gif)
                if image_files is None:
                    warnings.append("Bild '%s' (x=%s, y=%s) uebersprungen (keine Ausgabedatei mit -o)" % (svg, d["x"], d["y"]))
                    continue
                rel = "images/" + svg
                image_files[rel] = images[svg]
                base["image"] = rel
                size = image_size(images[svg])
                if size:
                    base["w"], base["h"] = int(size[0]), int(size[1])
                drawings.append(base)
                continue
            if svg in images:
                svg = images[svg]
            else:
                warnings.append("Bild '%s' (x=%s, y=%s) ist nicht in der .gns3-Datei enthalten -> uebersprungen. "
                                "Fuer Bilder das Projekt als .gns3project exportieren." % (svg, d["x"], d["y"]))
                continue
        short = svg_to_short(svg)
        if short is not None and same_svg(gns3topo.drawing_svg(short), svg):
            base.update(short)
        else:
            base["svg"] = svg
            raw += 1
        drawings.append(base)

    topo = {"name": proj["name"]}
    if klasse is not None:
        topo["klasse"] = klasse
    if beschreibung:
        topo["beschreibung"] = beschreibung
    topo["quelle"] = "%s (GNS3 %s)" % (source or proj["name"], proj.get("version", "?"))
    topo["project"] = {k: proj[k] for k in ("scene_width", "scene_height", "grid_size", "drawing_grid_size",
                                             "zoom", "show_grid", "show_interface_labels", "show_layers",
                                             "snap_to_grid") if k in proj}
    computes = {n.get("compute_id") for n in t["nodes"]}
    topo["compute"] = "vm" if "vm" in computes or not computes else sorted(computes)[0]
    if common_style:
        topo["node_label_style"] = common_style
    topo["nodes"] = nodes
    topo["links"] = links
    topo["drawings"] = drawings
    return topo, warnings, raw


# ---------------------------------------------------------------------------
# YAML schreiben: Geraete/Verbindungen eine Zeile pro Eintrag, Texte als Block
# ---------------------------------------------------------------------------
class _Dumper(yaml.SafeDumper):
    pass


def _str_repr(dumper, s):
    if "\n" in s:
        return dumper.represent_scalar("tag:yaml.org,2002:str", s, style="|")
    return dumper.represent_scalar("tag:yaml.org,2002:str", s)


_Dumper.add_representer(str, _str_repr)


def _flow(obj):
    return yaml.dump(obj, Dumper=_Dumper, default_flow_style=True, width=10000, allow_unicode=True,
                     sort_keys=False).strip()


def _block(obj, indent):
    txt = yaml.dump(obj, Dumper=_Dumper, default_flow_style=False, width=10000, allow_unicode=True, sort_keys=False)
    pad = " " * indent
    return "".join(pad + line + "\n" for line in txt.splitlines())


def to_yaml(topo):
    out = ["# ENAF Ziel-H2 - Lerntopologie (erzeugt mit tools/gns3_to_yaml.py, darf von Hand bearbeitet werden)\n",
           "# type -> GNS3-Template: siehe gns3topo_templates in inventory/group_vars/gns3_hosts/gns3topo.yml\n",
           "# Ports: Interface-Name wie in GNS3 (Gi0/1, Ethernet0) oder '@Adapter/Port' (z.B. '@1/0')\n"]
    head = {k: v for k, v in topo.items() if k not in ("nodes", "links", "drawings")}
    out.append(_block(head, 0))
    out.append("\n# --- Geraete: Position (x/y) wie in GNS3; symbol/label/z sind Design ---\nnodes:\n")
    for n in topo["nodes"]:
        out.append("  - %s\n" % _flow(n))
    out.append("\n# --- Verbindungen: a/b = [Geraet, Port]; style ist Design (type: solid|dash|dot|dashdot) ---\nlinks:\n")
    for l in topo["links"]:
        out.append("  - %s\n" % _flow(l))
    out.append("\n# --- Texte und Formen (Design). text: Mehrzeilig mit |, rect/ellipse/line: Groesse w/h ---\ndrawings:\n")
    for d in topo["drawings"]:
        simple = {k: v for k, v in d.items() if not (isinstance(v, str) and "\n" in v) and k != "svg"}
        rest = {k: v for k, v in d.items() if k not in simple}
        if not rest:
            out.append("  - %s\n" % _flow(simple))
        else:
            first = True
            for k, v in list(simple.items()) + list(rest.items()):
                item = {k: v}
                txt = _flow(item)[1:-1] if not (isinstance(v, str) and ("\n" in v or k == "svg")) else None
                prefix = "  - " if first else "    "
                if txt is not None:
                    out.append("%s%s\n" % (prefix, txt))
                else:
                    block = _block(item, 4)
                    out.append(prefix + block[4:])
                first = False
    return "".join(out)


def main():
    ap = argparse.ArgumentParser(description="GNS3-Projekt -> ENAF-Topologie-YAML")
    ap.add_argument("projekt", help=".gns3 oder .gns3project")
    ap.add_argument("-o", "--out", help="Ziel-YAML (Standard: Ausgabe auf dem Bildschirm)")
    ap.add_argument("--klasse", type=int)
    ap.add_argument("--beschreibung")
    ap.add_argument("--name", help="Projektname in GNS3 (Standard: wie im Original)")
    args = ap.parse_args()

    proj, images = load_project(args.projekt)
    if args.name:
        proj["name"] = args.name
    image_files = {} if args.out else None
    topo, warnings, raw = convert(proj, images, args.klasse, args.beschreibung, os.path.basename(args.projekt),
                                  image_files)
    text = to_yaml(topo)

    # Kontrolle: YAML zurueck lesen, Bauplan erzeugen, gegen das Original pruefen
    back = yaml.safe_load(text)
    if back != topo:
        sys.exit("Interner Fehler: YAML ergibt beim Zuruecklesen nicht dieselben Daten")
    plan = gns3topo.gns3topo_plan(back, {t: t for t in {n["type"] for n in back["nodes"]}})
    if plan["errors"]:
        sys.exit("Fehler in der erzeugten Topologie:\n  " + "\n  ".join(plan["errors"]))

    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with io.open(args.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        for rel, data in sorted(image_files.items()):
            target = os.path.join(os.path.dirname(os.path.abspath(args.out)), rel)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "wb") as f:
                f.write(data)
            print("Bild gespeichert: %s (%d KB)" % (target, len(data) // 1024), file=sys.stderr)
    else:
        sys.stdout.write(text)
    types = sorted({n["type"] for n in topo["nodes"]})
    print("%s | Typen: %s | davon als SVG belassen: %d" % (plan["summary"], ", ".join(types), raw), file=sys.stderr)
    for w in warnings:
        print("WARNUNG: " + w, file=sys.stderr)


if __name__ == "__main__":
    main()
