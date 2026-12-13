"""Preflight somente leitura. Falha fechada, sem alterar o host."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path


def comando(*args):
    program = shutil.which(args[0], path='/usr/sbin:/usr/bin:/sbin:/bin')
    if not program:
        return 127, ''
    p = subprocess.run([program, *args[1:]], capture_output=True, text=True, check=False)  # noqa: S603 — comandos fixos, busca em PATH administrativo
    return p.returncode, p.stdout.strip()


def firewall_ok(text, allowed):
    if 'Status: active' not in text or not re.search(r'^Default: deny \(incoming\),', text, re.M):
        return False
    rules = [s for s in text.splitlines() if 'ALLOW' in s or 'LIMIT' in s]
    public = [s for s in rules if ' on tailscale0 ' not in s]
    parsed = [re.fullmatch(r'443/tcp\s+ALLOW IN\s+(\S+)\s*', s.strip()) for s in public]
    return bool(parsed) and all(parsed) and {m[1] for m in parsed} == set(allowed) and all(
        re.fullmatch(r'(?:22|443)/tcp(?: \(v6\))? on tailscale0\s+ALLOW IN\s+Anywhere(?: \(v6\))?\s*', s.strip())
        for s in rules if ' on tailscale0 ' in s)


def verificar():
    checks = {}
    def check(name, ok):
        checks[name] = bool(ok)
    def config(path, *tokens):
        code, text = comando('systemd-analyze', 'cat-config', path)
        lines = [s.strip() for s in text.splitlines() if s.strip() and not s.startswith('#')]
        return code == 0 and all(next((s for s in reversed(lines) if s.startswith(t.split('=')[0] + '=')), '') == t
                                 for t in tokens)
    check('journal_ram', config('systemd/journald.conf', 'Storage=volatile'))
    check('coredump', config('systemd/coredump.conf', 'Storage=none', 'ProcessSizeMax=0'))
    check('suid_dumpable', comando('sysctl', '-n', 'fs.suid_dumpable') == (0, '0'))
    for pkg in ('kdump-tools', 'linux-crashdump'):
        check(pkg + '_ausente', comando('dpkg-query', '-W', '-f=${Status}', pkg)[1] != 'install ok installed')
    installed = comando('dpkg-query', '-W', '-f=${Status}', 'apport')[1] == 'install ok installed'
    check('apport', not installed or (Path('/etc/default/apport').exists() and
                                     'enabled=0' in Path('/etc/default/apport').read_text()))
    try:
        swaps = Path('/proc/swaps').read_text().splitlines()[1:]
        # Só zram; variante de swap cifrada exige prova da chave efêmera no crypttab.
        crypttab = Path('/etc/crypttab').read_text() if Path('/etc/crypttab').exists() else ''
        entries = [s.split() for s in crypttab.splitlines() if s.strip() and not s.startswith('#')]
        safe = True
        for line in swaps:
            device = line.split()[0]
            if device.startswith('/dev/zram'):
                continue
            name = device.removeprefix('/dev/mapper/')
            entry = next((e for e in entries if len(e) >= 4 and e[0] == name), None)
            code, status = comando('cryptsetup', 'status', name)
            safe = safe and device.startswith('/dev/mapper/') and entry is not None and entry[2] == '/dev/urandom' and 'swap' in entry[3].split(',') and code == 0 and 'type:    PLAIN' in status
        check('swap', safe)
    except (OSError, ValueError):
        check('swap', False)
    expected = {'ProtectSystem': 'strict', 'ProtectHome': 'yes', 'PrivateTmp': 'yes',
                'NoNewPrivileges': 'yes', 'LimitCORE': '0', 'ReadWritePaths': '',
                'StandardOutput': 'null', 'StandardError': 'null', 'User': 'fvconsulta'}
    for key, value in expected.items():
        check('unit_' + key, comando('systemctl', 'show', 'fvconsulta', '-p', key, '--value') == (0, value))
    check('unit_acervo_ro', '/srv/fvconsulta' in comando('systemctl', 'show', 'fvconsulta', '-p', 'ReadOnlyPaths', '--value')[1])
    tmp = comando('systemctl', 'show', 'fvconsulta', '-p', 'TemporaryFileSystem', '--value')[1]
    check('unit_tmpfs', '/tmp:' in tmp and '/var/tmp:' in tmp)  # noqa: S108 — conferência, sem escrita
    code, firewall = comando('ufw', 'status', 'verbose')
    # Não aceita regra pública além de TCP/443 para as faixas versionadas; tailnet é explícita.
    d = json.loads(Path(__file__).with_name('faixas.json').read_text('utf-8'))
    allowed = set(d['anthropic'] + d['other_provider'])
    rules = [s for s in firewall.splitlines() if 'ALLOW' in s]
    check('firewall', code == 0 and firewall_ok(firewall, allowed))
    ipv6 = Path('/etc/default/ufw')
    check('firewall_ipv6', (ipv6.exists() and 'IPV6=yes' in ipv6.read_text().splitlines()) or
          comando('sysctl', '-n', 'net.ipv6.conf.all.disable_ipv6') == (0, '1'))
    check('ssh_tailnet', any('22/tcp' in s and 'tailscale0' in s for s in rules))
    code, ssh = comando('sshd', '-T')
    check('ssh', code == 0 and all(s in ssh.splitlines() for s in
          ('passwordauthentication no', 'kbdinteractiveauthentication no', 'permitrootlogin no')))
    check('tailscale', comando('tailscale', 'status', '--json')[0] == 0)
    try:
        caddy = Path('/etc/caddy/Caddyfile').read_text('utf-8')
        check('caddy', 'output discard' in caddy and 'reverse_proxy 127.0.0.1:8765' in caddy and
              'admin off' in caddy and 'tls /etc/caddy/cert.pem /etc/caddy/key.pem' in caddy and
              comando('caddy', 'validate', '--config', '/etc/caddy/Caddyfile')[0] == 0)
    except OSError:
        check('caddy', False)
    check('sem_navegador', all(comando('dpkg-query', '-W', '-f=${Status}', p)[1] != 'install ok installed'
          for p in ('chromium', 'chromium-browser', 'google-chrome-stable')) and
          not Path('/opt/fvconsulta/chromium').exists())
    return checks


if __name__ == '__main__':
    try:
        checks = verificar()
        for name, ok in checks.items():
            print(('ok ' if ok else 'divergente ') + name)
        sys.exit(0 if all(checks.values()) else 1)
    except Exception:  # noqa: BLE001 — falha fechada, diagnóstico sem valores
        print('divergente verificacao_incompleta')
        sys.exit(1)
