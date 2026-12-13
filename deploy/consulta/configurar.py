"""Configuração Ubuntu dedicada; parâmetros são dados, nunca shell."""
import ipaddress
import json
import re
import subprocess
import sys
from pathlib import Path


def parametros(path):
    d = json.loads(Path(path).read_text('utf-8'))
    if not re.fullmatch(r'[0-9]+(?:\.[0-9A-Za-z]+)+', d['version']):
        raise ValueError('versao_invalida')
    if not re.fullmatch(r'[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+', d['repository']):
        raise ValueError('repositorio_invalido')
    if not re.fullmatch(r'[a-z0-9.-]+', d['domain']) or d['resource'] != 'https://' + d['domain'] + '/mcp':
        raise ValueError('dominio_invalido')
    if any(s.startswith('SUB_') for s in d['subjects']):
        raise ValueError('configure_os_titulares')
    return d


def gravar(path, text):
    p = Path(path)
    if p.is_symlink():
        raise ValueError('link_recusado')
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists() or p.read_text('utf-8') != text:
        p.write_text(text, encoding='utf-8')


def aplicar(d):
    subprocess.run(['/opt/fvconsulta/venv/bin/python', '-B', '-c',  # noqa: S603 — argv fixo, configuração local sem shell
                    'from freoa_verifica.consulta_zdr import Config; import sys; Config.ler(sys.argv[1])',
                    sys.argv[2]], check=True)  # noqa: S603 — configuração local, argv sem shell
    oauth = {k: d[k] for k in ('issuer', 'resource', 'public_key', 'subjects', 'scope')}
    gravar('/etc/fvconsulta/oauth.json', json.dumps(oauth, indent=2) + '\n')
    unit = Path(__file__).with_name('fvconsulta.service').read_text('utf-8')
    gravar('/etc/systemd/system/fvconsulta.service', unit)
    gravar('/etc/systemd/journald.conf.d/90-fvconsulta.conf', '[Journal]\nStorage=volatile\n')
    gravar('/etc/systemd/coredump.conf.d/90-fvconsulta.conf', '[Coredump]\nStorage=none\nProcessSizeMax=0\n')
    gravar('/etc/sysctl.d/90-fvconsulta.conf', 'fs.suid_dumpable=0\n')
    subprocess.run(['/usr/sbin/sysctl', '-w', 'fs.suid_dumpable=0'], check=True)
    gravar('/etc/ssh/sshd_config.d/00-fvconsulta.conf',
           'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin no\n')
    gravar('/etc/apt/apt.conf.d/99-fvconsulta-security',
           'Unattended-Upgrade::Allowed-Origins { "${distro_id}:${distro_codename}-security"; };\n')
    gravar('/etc/caddy/Caddyfile', '{\n admin off\n log default {\n output discard\n }\n}\n' +
           d['domain'] + ' {\n tls /etc/caddy/cert.pem /etc/caddy/key.pem\n' +
           ' request_body {\n max_size 2MB\n }\n reverse_proxy 127.0.0.1:8765\n}\n')


if __name__ == '__main__':
    action, path = sys.argv[1:]
    if action == 'faixas':
        d = json.loads(Path(path).read_text('utf-8'))
        if not d['anthropic'] or not d['checked_at']:
            raise ValueError('faixas_ausentes')
        for cidr in d['anthropic'] + d['other_provider']:
            net = ipaddress.ip_network(cidr, strict=True)
            if not net.is_global or net.prefixlen == 0:
                raise ValueError('faixa_invalida')
            print(net)
    else:
        d = parametros(path)
        if action == 'validar':
            print(d['version'], d['repository'])
        elif action == 'aplicar':
            aplicar(d)
        else:
            raise ValueError('acao_invalida')
