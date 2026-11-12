# -*- coding: utf-8 -*-
"""Erzeugt die Konfigurationsdateien fuer den Durchlauf mit den Team-Skripten (NovaTech, Katalognummer x = 12).

Ablage im Format der H3-Sicherung, damit Mattias' H4 (playbooks/gns3_config_restore.yml) die Dateien unveraendert
einspielen kann:  <enaf_backup_root>/<pc>/<projekt>/<version>/<geraet>.cfg
  tests/durchlauf/win-client/ENAF_Durchlauf_NovaTech/musterloesung/   vollstaendige Loesung
  tests/durchlauf/win-client/ENAF_Durchlauf_NovaTech/unvollstaendig/  Schuelerstand bei Abgabe (unfertig)
Router/Switches: <geraet>.cfg (show running-config), Endgeraete: <geraet>.vpc (VPCS-Befehle, H4 kann kein VPCS).

  python3 tests/durchlauf/erzeuge_dateien.py
Uebungspasswort aller Geraete: cisco (nur Testumgebung).
"""
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('make_configs', os.path.join(HERE, '..', 'e2e', 'make_configs.py'))
mk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mk)

X = 12
PC = 'win-client'                      # Inventory-Name des PCs = Unterordner wie in der H3-Sicherung
PROJEKT = 'ENAF_Durchlauf_NovaTech'    # GNS3-Projekt (wird mit H2 aufgebaut)
BANNER = 'banner motd #%s#' % mk.BANNER   # mit #: H4 ueberspringt Banner im ^C-Format der Sicherung

VPCS = {
    'PC-Empfang': ['ip 10.11.{x}.1/26 10.11.{x}.62', 'ip dns 9.9.9.9'],
    'Laptop-Entwicklung': ['ip 10.12.{x}.129/25 10.12.{x}.254', 'ip dns 9.9.9.9'],
    'PC-Verwaltung': ['ip 10.13.{x}.225/27 10.13.{x}.254', 'ip dns 9.9.9.9'],
    'DNS-Server': ['ip 9.9.9.9/24 9.9.9.254'],
    'Webserver': ['ip 9.9.9.80/24 9.9.9.254'],
}

# Was im Schuelerstand fehlt - Zeilenanfaenge; bei Bloecken (interface/line) fallen die eingerueckten Zeilen mit weg.
# Geraete, die hier mit None stehen, wurden gar nicht bearbeitet (keine Datei -> H4 laesst sie unveraendert).
FEHLT = {
    'R-PROVIDER': [],
    'R-EMPFANG': [],
    'SW-EMPFANG': [],
    'R-ZENTRALE': ['ip route 10.12.{x}.128 ', 'ip route 10.13.{x}.224 ', 'line vty ', 'banner motd'],
    'R-ENTWICKLUNG': ['service password-encryption', 'no ip domain lookup', 'banner motd', 'line con ', 'line vty ',
                      'ip route 0.0.0.0 '],
    'SW-ENTWICKLUNG': ['ip default-gateway', 'banner motd'],
    'R-VERWALTUNG': None,
    'SW-VERWALTUNG': None,
}
VPCS_FEHLT = {'Laptop-Entwicklung': ['ip dns'], 'PC-Verwaltung': None}


def musterloesung():
    return dict((name, [BANNER if l.startswith('banner motd ^C') else l for l in lines])
                for name, lines in mk.loesung(X).items())


def ohne(lines, muster):
    out, im_block = [], False
    for line in lines:
        if im_block and line.startswith(' '):
            continue
        im_block = False
        if any(line.startswith(m) for m in muster):
            im_block = True
            continue
        out.append(line)
    return out


def unvollstaendig():
    full = musterloesung()
    out = {}
    for name, muster in FEHLT.items():
        if muster is not None:
            out[name] = ohne(full[name], [m.format(x=X) for m in muster])
    return out


def vpcs(version):
    out = {}
    for name, cmds in VPCS.items():
        cmds = [c.format(x=X) for c in cmds]
        if version == 'unvollstaendig' and name in VPCS_FEHLT:
            if VPCS_FEHLT[name] is None:
                continue
            cmds = [c for c in cmds if not any(c.startswith(m) for m in VPCS_FEHLT[name])]
        out[name] = cmds
    return out


def schreiben(version, cfgs):
    d = os.path.join(HERE, PC, PROJEKT, version)
    os.makedirs(d, exist_ok=True)
    for name in os.listdir(d):                       # alte Dateien dieser Version entfernen
        if name.endswith(('.cfg', '.vpc')):
            os.remove(os.path.join(d, name))
    for name, lines in sorted(cfgs.items()):
        with open(os.path.join(d, name + '.cfg'), 'w', encoding='utf-8', newline='\n') as fh:
            fh.write('\n'.join(lines) + '\n')
    for name, cmds in sorted(vpcs(version).items()):
        with open(os.path.join(d, name + '.vpc'), 'w', encoding='utf-8', newline='\n') as fh:
            fh.write('# %s - %s (NovaTech, x = %d)\n' % (name, version, X) + '\n'.join(cmds) + '\n')
    return d


def main():
    for version, cfgs in (('musterloesung', musterloesung()), ('unvollstaendig', unvollstaendig())):
        d = schreiben(version, cfgs)
        print('%s: %d .cfg, %d .vpc' % (os.path.relpath(d, HERE), len(cfgs), len(vpcs(version))))


if __name__ == '__main__':
    main()
