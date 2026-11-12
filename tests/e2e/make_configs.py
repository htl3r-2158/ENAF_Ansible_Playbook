# -*- coding: utf-8 -*-
"""Erzeugt die Router-/Switch-Konfigurationen fuer den Ende-zu-Ende-Test (NovaTech, Katalognummer x).

Ablage im Format der H3-Sicherung (show running-config), wie sie H4 (gns3_config_restore.yml) erwartet:
  tests/e2e/loesung/<quelle>/<projekt>/latest/<geraet>.cfg   Musterloesung
  tests/e2e/loesung/<quelle>/<projekt>/fehler/<geraet>.cfg   typische Schuelerfehler (Merge auf die Loesung)
  tests/e2e/loesung/<quelle>/<projekt>/banner/<geraet>.cfg   nur das MOTD-Banner (H4 ueberspringt ^C-Banner)
Wie in einer echten Sicherung stehen die Passwoerter verschluesselt drin (enable secret 5, password 7),
damit die H4-Kontrolle (show running-config gegen Sicherung) ohne Abweichung durchlaeuft.
Uebungspasswort aller Geraete: cisco (nur Testumgebung).

  python3 tests/e2e/make_configs.py [--x 5] [--projekt ENAF_E2E_NovaTech]
"""
import argparse
import hashlib
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PASSWORT = 'cisco'          # Uebungspasswort (nur Testumgebung)
SALT = 'mERr'               # fester Salt -> reproduzierbare Dateien
BANNER = 'Zutritt nur fuer Befugte!'
_ITOA64 = './0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'
_XLAT7 = 'dsfd;kfoA,.iyewrkldJKDHSUBsgvca69834ncxv9873254k;fg87'


def md5_crypt(pw, salt):
    """MD5-crypt ($1$) wie "enable secret 5" (gleich wie openssl passwd -1)."""
    pw, salt, magic = pw.encode(), salt.encode()[:8], b'$1$'
    ctx = hashlib.md5(pw + magic + salt)
    alt = hashlib.md5(pw + salt + pw).digest()
    for left in range(len(pw), 0, -16):
        ctx.update(alt[:min(16, left)])
    i = len(pw)
    while i:
        ctx.update(b'\x00' if i & 1 else pw[:1])
        i >>= 1
    final = ctx.digest()
    for i in range(1000):
        c = hashlib.md5()
        c.update(pw if i & 1 else final)
        if i % 3:
            c.update(salt)
        if i % 7:
            c.update(pw)
        c.update(final if i & 1 else pw)
        final = c.digest()

    def to64(v, n):
        out = ''
        for _ in range(n):
            out += _ITOA64[v & 0x3f]
            v >>= 6
        return out
    f = final
    enc = ''.join(to64((f[a] << 16) | (f[b] << 8) | f[c], 4)
                  for a, b, c in ((0, 6, 12), (1, 7, 13), (2, 8, 14), (3, 9, 15), (4, 10, 5))) + to64(f[11], 2)
    return '$1$%s$%s' % (salt.decode(), enc)


def type7(pw, seed=8):
    """Cisco-Typ-7-Verschluesselung (service password-encryption)."""
    return '%02d' % seed + ''.join('%02X' % (ord(ch) ^ ord(_XLAT7[(seed + i) % len(_XLAT7)])) for i, ch in enumerate(pw))


def header(lines):
    body = '\n'.join(lines) + '\n'
    return ['Building configuration...', '', 'Current configuration : %d bytes' % len(body), '!'] + lines


# So zeigen die Geraete am UCS-Client "show running-config" an (E2E-Test, Semaphore-Task #57):
#  - IOSv 15.9 wandelt "enable secret 5" beim Speichern in Typ 9 um ($14$ = Typ-5-Hash nochmals mit scrypt
#    gehasht) und schreibt "no ip domain lookup";
#  - IOSvL2 15.2 behaelt Typ 5 und schreibt "no ip domain-lookup".
# Eine echte H3-Sicherung enthaelt genau diese Formen - nur dann meldet die H4-Kontrolle keine Abweichung.
SECRET_IOSV = '9 $14$mERr$qFBAoA/JVm5Y4U$DF2qBPNJaKklIuRlSiHd1Urpw9vMUKU/ZpB6eSeZM1U'   # = cisco, von IOSv erzeugt


def base(name):
    router = name.startswith('R-')
    return [
        'version 15.9' if router else 'version 15.2',
        'service password-encryption',
        '!',
        'hostname %s' % name,
        '!',
        'enable secret %s' % (SECRET_IOSV if router else '5 ' + md5_crypt(PASSWORT, SALT)),
        '!',
        'no ip domain lookup' if router else 'no ip domain-lookup',
        '!',
    ]


def lines_tail():
    pw7 = type7(PASSWORT)
    return ['!', 'banner motd ^C%s^C' % BANNER, '!',
            'line con 0', ' password 7 %s' % pw7, ' login',
            'line vty 0 4', ' password 7 %s' % pw7, ' login', '!', 'end']


def iface(name, ip, mask):
    return ['interface %s' % name, ' ip address %s %s' % (ip, mask), '!']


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
    return dict((n, header(base(n) + body + lines_tail())) for n, body in cfg.items())


def fehler(x):
    """Fehler wie tests/unit/fixtures.py novatech_broken() - werden auf die Loesung gemergt
    (deshalb mit "no ..."-Zeilen; die H4-Kontrolle meldet diese als Abweichung -> enaf_fail_on_error=false).
    Nicht dabei: R-ZENTRALE Gi0/1 mit .33 (Adresse des Nachbarn R-EMPFANG) - echtes IOSv 15.9 uebernimmt das nicht
    (E2E-Test, Semaphore-Task #64/#68); dieses Fehlerbild ist nur mit Testdaten abgedeckt."""
    X = str(x)
    cfg = {
        'R-ZENTRALE': ['interface GigabitEthernet0/2', ' shutdown',
                       'no ip route 10.12.%s.128 255.255.255.128 172.31.%s.37' % (X, X),
                       'ip route 10.12.%s.0 255.255.255.128 172.31.%s.37' % (X, X), 'end'],
        'R-PROVIDER': ['ip route 10.0.0.0 255.0.0.0 81.217.64.46', 'end'],
        'SW-EMPFANG': ['no ip default-gateway', 'no enable secret', 'enable password %s' % PASSWORT, 'end'],
    }
    return dict((n, header(lines)) for n, lines in cfg.items())


def banner(x):
    """H4 ueberspringt Banner im show-run-Format (^C ... ^C). Fuer den Test wird das Banner deshalb
    als eigene "Version" mit #-Trennzeichen nachgezogen (H4-Kontrolle meldet die Zeile als Abweichung)."""
    return dict((n, header(['banner motd #%s#' % BANNER, 'end'])) for n in loesung(x))


VPCS_LOESUNG = {
    'PC-Empfang': ['ip 10.11.{x}.1/26 10.11.{x}.62', 'ip dns 9.9.9.9', 'save'],
    'Laptop-Entwicklung': ['ip 10.12.{x}.129/25 10.12.{x}.254', 'ip dns 9.9.9.9', 'save'],
    'PC-Verwaltung': ['ip 10.13.{x}.225/27 10.13.{x}.254', 'ip dns 9.9.9.9', 'save'],
    'DNS-Server': ['ip 9.9.9.9/24 9.9.9.254', 'save'],
    'Webserver': ['ip 9.9.9.80/24 9.9.9.254', 'save'],
}
VPCS_FEHLER = {'Laptop-Entwicklung': ['ip 10.12.{x}.1/24 10.12.{x}.254', 'save']}   # .1/25 + GW .254 lehnt VPCS ab


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--x', type=int, default=5)
    ap.add_argument('--projekt', default='ENAF_E2E_NovaTech')
    ap.add_argument('--quelle', default='novatech_x5')
    a = ap.parse_args()
    root = os.path.join(HERE, 'loesung', a.quelle, a.projekt)
    assert md5_crypt('cisco', 'mERr') == '$1$mERr$hx5rVt7rPNoS4wqbXKX7m0'   # Referenz: openssl passwd -1
    assert type7('cisco') == '0822455D0A16'
    for version, data in (('latest', loesung(a.x)), ('fehler', fehler(a.x)), ('banner', banner(a.x))):
        d = os.path.join(root, version)
        os.makedirs(d, exist_ok=True)
        for name, lines in data.items():
            with open(os.path.join(d, name + '.cfg'), 'w', encoding='utf-8', newline='\n') as fh:
                fh.write('\n'.join(lines) + '\n')
        print('%s: %d Geraete' % (os.path.relpath(d, HERE), len(data)))


if __name__ == '__main__':
    main()
