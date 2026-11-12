# -*- coding: utf-8 -*-
"""Erzeugt die Router-/Switch-Konfigurationen fuer den Ende-zu-Ende-Test (NovaTech, Katalognummer x).

Ablage im Format der H4-Sicherung (gns3_config_restore.yml):
  tests/e2e/loesung/<quelle>/<projekt>/latest/<geraet>.cfg   Musterloesung
  tests/e2e/loesung/<quelle>/<projekt>/fehler/<geraet>.cfg   typische Schuelerfehler (Merge auf die Loesung)
Uebungspasswort aller Geraete: cisco (nur Testumgebung).

  python3 tests/e2e/make_configs.py [--x 5] [--projekt ENAF_E2E_NovaTech]
"""
import argparse
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def base(name):
    return [
        'hostname %s' % name,
        'enable secret cisco',
        'service password-encryption',
        'no ip domain lookup',
        'banner motd #Zutritt nur fuer Befugte!#',
    ]


def lines_tail():
    return ['line con 0', ' password cisco', ' login', 'line vty 0 4', ' password cisco', ' login', 'end']


def iface(name, ip, mask):
    return ['interface %s' % name, ' ip address %s %s' % (ip, mask), ' no shutdown']


def loesung(x):
    X = str(x)
    cfg = {
        'R-PROVIDER': iface('GigabitEthernet0/0', '81.217.64.33', '255.255.255.240') +
                      iface('GigabitEthernet0/1', '9.9.9.254', '255.255.255.0'),
        'R-ZENTRALE': iface('GigabitEthernet0/0', '81.217.64.46', '255.255.255.240') +
                      iface('GigabitEthernet0/1', '172.31.%s.34' % X, '255.255.255.252') +
                      iface('GigabitEthernet0/2', '172.31.%s.38' % X, '255.255.255.252') +
                      iface('GigabitEthernet0/3', '172.31.%s.42' % X, '255.255.255.252') +
                      ['ip route 0.0.0.0 0.0.0.0 81.217.64.33',
                       'ip route 10.11.%s.0 255.255.255.192 172.31.%s.33' % (X, X),
                       'ip route 10.12.%s.128 255.255.255.128 172.31.%s.37' % (X, X),
                       'ip route 10.13.%s.224 255.255.255.224 172.31.%s.41' % (X, X)],
        'R-EMPFANG': iface('GigabitEthernet0/0', '172.31.%s.33' % X, '255.255.255.252') +
                     iface('GigabitEthernet0/1', '10.11.%s.62' % X, '255.255.255.192') +
                     ['ip route 0.0.0.0 0.0.0.0 172.31.%s.34' % X],
        'R-ENTWICKLUNG': iface('GigabitEthernet0/0', '172.31.%s.37' % X, '255.255.255.252') +
                         iface('GigabitEthernet0/1', '10.12.%s.254' % X, '255.255.255.128') +
                         ['ip route 0.0.0.0 0.0.0.0 172.31.%s.38' % X],
        'R-VERWALTUNG': iface('GigabitEthernet0/0', '172.31.%s.41' % X, '255.255.255.252') +
                        iface('GigabitEthernet0/1', '10.13.%s.254' % X, '255.255.255.224') +
                        ['ip route 0.0.0.0 0.0.0.0 172.31.%s.42' % X],
        'SW-EMPFANG': iface('Vlan1', '10.11.%s.61' % X, '255.255.255.192') + ['ip default-gateway 10.11.%s.62' % X],
        'SW-ENTWICKLUNG': iface('Vlan1', '10.12.%s.253' % X, '255.255.255.128') + ['ip default-gateway 10.12.%s.254' % X],
        'SW-VERWALTUNG': iface('Vlan1', '10.13.%s.253' % X, '255.255.255.224') + ['ip default-gateway 10.13.%s.254' % X],
    }
    return dict((n, base(n) + body + lines_tail()) for n, body in cfg.items())


def fehler(x):
    """Gleiche Fehler wie tests/unit/fixtures.py novatech_broken() - werden auf die Loesung gemergt."""
    X = str(x)
    return {
        'R-ZENTRALE': ['interface GigabitEthernet0/1', ' ip address 172.31.%s.33 255.255.255.252' % X,
                       'interface GigabitEthernet0/2', ' shutdown',
                       'no ip route 10.12.%s.128 255.255.255.128 172.31.%s.37' % (X, X),
                       'ip route 10.12.%s.0 255.255.255.128 172.31.%s.37' % (X, X), 'end'],
        'R-PROVIDER': ['ip route 10.0.0.0 255.0.0.0 81.217.64.46', 'end'],
        'SW-EMPFANG': ['no ip default-gateway', 'no enable secret', 'enable password cisco', 'end'],
    }


VPCS_LOESUNG = {
    'PC-Empfang': ['ip 10.11.{x}.1/26 10.11.{x}.62', 'ip dns 9.9.9.9', 'save'],
    'Laptop-Entwicklung': ['ip 10.12.{x}.129/25 10.12.{x}.254', 'ip dns 9.9.9.9', 'save'],
    'PC-Verwaltung': ['ip 10.13.{x}.225/27 10.13.{x}.254', 'ip dns 9.9.9.9', 'save'],
    'DNS-Server': ['ip 9.9.9.9/24 9.9.9.254', 'save'],
    'Webserver': ['ip 9.9.9.80/24 9.9.9.254', 'save'],
}
VPCS_FEHLER = {'Laptop-Entwicklung': ['ip 10.12.{x}.1/25 10.12.{x}.254', 'save']}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--x', type=int, default=5)
    ap.add_argument('--projekt', default='ENAF_E2E_NovaTech')
    ap.add_argument('--quelle', default='novatech_x5')
    a = ap.parse_args()
    root = os.path.join(HERE, 'loesung', a.quelle, a.projekt)
    for version, data in (('latest', loesung(a.x)), ('fehler', fehler(a.x))):
        d = os.path.join(root, version)
        os.makedirs(d, exist_ok=True)
        for name, lines in data.items():
            with open(os.path.join(d, name + '.cfg'), 'w', encoding='utf-8', newline='\n') as fh:
                fh.write('\n'.join(lines) + '\n')
        print('%s: %d Geraete' % (os.path.relpath(d, HERE), len(data)))


if __name__ == '__main__':
    main()
