# -*- coding: utf-8 -*-
"""Testdaten fuer die ENAF-Auswertung: simulierte Geraete einer geloesten NovaTech-Topologie (x = 5)."""
import copy

BASE = """Building configuration...

Current configuration : 2000 bytes
!
version 15.9
service timestamps debug datetime msec
service password-encryption
!
hostname {name}
!
enable secret 9 $9$abcdefghijklmnop$QRSTUVWXYZ0123456789abcdefghijklmnopqrstu
!
no ip domain lookup
!
{interfaces}
!
{routes}
!
banner motd ^C
Zutritt nur fuer Befugte!
^C
!
line con 0
 password 7 0822455D0A16
 login
line aux 0
line vty 0 4
 password 7 0822455D0A16
 login
 transport input none
!
end
"""


def iface(name, ip=None, mask=None, shutdown=False):
    lines = ['interface %s' % name]
    lines.append(' ip address %s %s' % (ip, mask) if ip else ' no ip address')
    if shutdown:
        lines.append(' shutdown')
    lines.append(' duplex auto')
    return '\n'.join(lines) + '\n!'


def ios(name, ifs, routes=(), extra=''):
    return {'kind': 'ios', 'ok': True,
            'config': BASE.format(name=name, interfaces='\n'.join(ifs), routes='\n'.join(routes)) + extra,
            'ip_brief': '', 'outputs': {}, 'pings': {}}


def vpcs(name, ip, prefix, gw, dns=''):
    return {'kind': 'vpcs', 'ok': True, 'pings': {}, 'outputs': {},
            'show_ip': ('NAME        : %s[1]\nIP/MASK     : %s/%s\nGATEWAY     : %s\nDNS         : %s\n'
                        'MAC         : 00:50:79:66:68:00\n' % (name, ip, prefix, gw, dns))}


def novatech_solution(x=5):
    X = str(x)
    d = {
        'R-PROVIDER': ios('R-PROVIDER', [iface('GigabitEthernet0/0', '81.217.64.33', '255.255.255.240'),
                                         iface('GigabitEthernet0/1', '9.9.9.254', '255.255.255.0')]),
        'R-ZENTRALE': ios('R-ZENTRALE', [
            iface('GigabitEthernet0/0', '81.217.64.46', '255.255.255.240'),
            iface('GigabitEthernet0/1', '172.31.%s.34' % X, '255.255.255.252'),
            iface('GigabitEthernet0/2', '172.31.%s.38' % X, '255.255.255.252'),
            iface('GigabitEthernet0/3', '172.31.%s.42' % X, '255.255.255.252')], [
            'ip route 0.0.0.0 0.0.0.0 81.217.64.33',
            'ip route 10.11.%s.0 255.255.255.192 172.31.%s.33' % (X, X),
            'ip route 10.12.%s.128 255.255.255.128 172.31.%s.37' % (X, X),
            'ip route 10.13.%s.224 255.255.255.224 172.31.%s.41' % (X, X)]),
        'R-EMPFANG': ios('R-EMPFANG', [iface('GigabitEthernet0/0', '172.31.%s.33' % X, '255.255.255.252'),
                                       iface('GigabitEthernet0/1', '10.11.%s.62' % X, '255.255.255.192')],
                         ['ip route 0.0.0.0 0.0.0.0 172.31.%s.34' % X]),
        'R-ENTWICKLUNG': ios('R-ENTWICKLUNG', [iface('GigabitEthernet0/0', '172.31.%s.37' % X, '255.255.255.252'),
                                               iface('GigabitEthernet0/1', '10.12.%s.254' % X, '255.255.255.128')],
                             ['ip route 0.0.0.0 0.0.0.0 172.31.%s.38' % X]),
        'R-VERWALTUNG': ios('R-VERWALTUNG', [iface('GigabitEthernet0/0', '172.31.%s.41' % X, '255.255.255.252'),
                                             iface('GigabitEthernet0/1', '10.13.%s.254' % X, '255.255.255.224')],
                            ['ip route 0.0.0.0 0.0.0.0 172.31.%s.42' % X]),
        'SW-EMPFANG': ios('SW-EMPFANG', [iface('Vlan1', '10.11.%s.61' % X, '255.255.255.192')],
                          ['ip default-gateway 10.11.%s.62' % X]),
        'SW-ENTWICKLUNG': ios('SW-ENTWICKLUNG', [iface('Vlan1', '10.12.%s.253' % X, '255.255.255.128')],
                              ['ip default-gateway 10.12.%s.254' % X]),
        'SW-VERWALTUNG': ios('SW-VERWALTUNG', [iface('Vlan1', '10.13.%s.253' % X, '255.255.255.224')],
                             ['ip default-gateway 10.13.%s.254' % X]),
        'PC-Empfang': vpcs('PC-Empfang', '10.11.%s.1' % X, 26, '10.11.%s.62' % X, '9.9.9.9'),
        'Laptop-Entwicklung': vpcs('Laptop-Entwicklung', '10.12.%s.129' % X, 25, '10.12.%s.254' % X, '9.9.9.9'),
        'PC-Verwaltung': vpcs('PC-Verwaltung', '10.13.%s.225' % X, 27, '10.13.%s.254' % X, '9.9.9.9'),
        'DNS-Server': vpcs('DNS-Server', '9.9.9.9', 24, '9.9.9.254'),
        'Webserver': vpcs('Webserver', '9.9.9.80', 24, '9.9.9.254'),
    }
    d['PC-Empfang']['pings'] = {'10.12.%s.129' % X: {'ok': True}, '10.13.%s.225' % X: {'ok': True}}
    d['Laptop-Entwicklung']['pings'] = {'10.13.%s.225' % X: {'ok': True}}
    d['Webserver']['pings'] = {'81.217.64.46': {'ok': True}}
    return {'project': 'PLF_Vorbereitung_NovaTech', 'devices': d, 'nodes': [], 'links': [], 'time': 'test'}


def novatech_broken(x=5):
    """Typische Schuelerfehler einbauen."""
    st = copy.deepcopy(novatech_solution(x))
    X = str(x)
    dev = st['devices']
    # R-ZENTRALE Gi0/1: .N statt .H und Gi0/2 shutdown
    dev['R-ZENTRALE']['config'] = dev['R-ZENTRALE']['config'].replace(
        'ip address 172.31.%s.34 255.255.255.252' % X, 'ip address 172.31.%s.33 255.255.255.252' % X).replace(
        ' ip address 172.31.%s.38 255.255.255.252\n duplex' % X,
        ' ip address 172.31.%s.38 255.255.255.252\n shutdown\n duplex' % X)
    # Entwicklung: Route mit falscher Netzadresse (.0 statt .128)
    dev['R-ZENTRALE']['config'] = dev['R-ZENTRALE']['config'].replace(
        'ip route 10.12.%s.128 255.255.255.128' % X, 'ip route 10.12.%s.0 255.255.255.128' % X)
    # Provider mit Route ins private Netz
    dev['R-PROVIDER']['config'] = dev['R-PROVIDER']['config'].replace(
        '!\nbanner', 'ip route 10.0.0.0 255.0.0.0 81.217.64.46\n!\nbanner')
    # Switch ohne Default-Gateway, ohne enable secret
    dev['SW-EMPFANG']['config'] = dev['SW-EMPFANG']['config'].replace(
        'ip default-gateway 10.11.%s.62' % X, '').replace('enable secret 9', 'enable password 7')
    # Laptop mit .1 statt .129 (klassischer Fehler)
    dev['Laptop-Entwicklung'] = vpcs('Laptop-Entwicklung', '10.12.%s.1' % X, 25, '10.12.%s.254' % X, '9.9.9.9')
    dev['Laptop-Entwicklung']['pings'] = {'10.13.%s.225' % X: {'ok': False}}
    # PC-Verwaltung nicht gestartet / Konsole nicht erreichbar
    dev['PC-Verwaltung'] = {'kind': 'vpcs', 'ok': False, 'error': 'Konsole nicht erreichbar (Timeout)'}
    dev['PC-Empfang']['pings']['10.12.%s.129' % X] = {'ok': False}
    return st
