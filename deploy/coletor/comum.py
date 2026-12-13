"""Parâmetros locais, sem avaliação de shell. Nenhuma requisição de rede."""
import base64
import hashlib
import ipaddress
import json
import re
from pathlib import Path

DADOS = Path('/var/lib/fvcoletor')
APP = Path('/opt/fvcoletor')
PACOTES = ('python3-venv', 'python3-pip', 'openssh-server', 'sudo', 'ufw',
           'unattended-upgrades', 'ca-certificates', 'curl', 'gh')
CHAVES = {'VERSAO', 'PACOTE_REPO', 'PROVEDOR', 'IP_SAIDA', 'ADMINS_ARQUIVO',
          'CAIXA_REPO', 'PLAYWRIGHT_LOCK', 'PLAYWRIGHT_VERSAO'}


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def parametros(path):
    values = {}
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        if not line.strip() or line.startswith('#'):
            continue
        key, sep, value = line.partition('=')
        if not sep or key not in CHAVES or key in values or not re.fullmatch(r'[A-Za-z0-9_./:+@-]*', value):
            raise ValueError('parametro_invalido')
        values[key] = value
    if CHAVES - values.keys() or any(not v for v in values.values()):
        raise ValueError('parametro_ausente')
    for key in ('PACOTE_REPO', 'CAIXA_REPO'):
        if not re.fullmatch(r'[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+', values[key]):
            raise ValueError('repositorio_invalido')
    if values['PACOTE_REPO'] == values['CAIXA_REPO']:
        raise ValueError('caixa_deve_ser_separada')
    if not re.fullmatch(r'[0-9]+(?:\.[0-9A-Za-z]+)+', values['VERSAO']):
        raise ValueError('versao_invalida')
    ip = ipaddress.ip_address(values['IP_SAIDA'])
    if not ip.is_global or ip.is_multicast:
        raise ValueError('ip_de_saida_nao_publico')
    for key in ('ADMINS_ARQUIVO', 'PLAYWRIGHT_LOCK'):
        if not values[key].startswith('/'):
            raise ValueError('caminho_deve_ser_absoluto')
    return values


def administradores(path):
    admins = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(admins, list) or not admins:
        raise ValueError('administrador_ausente')
    users, keys = set(), set()
    for admin in admins:
        user, key = admin['usuario'], admin['chave'].split()
        if not re.fullmatch(r'[a-z][a-z0-9_-]{0,30}', user) or user in {'root', 'fvcoletor'} or user in users:
            raise ValueError('usuario_invalido')
        if len(key) != 2 or key[0] not in {'ssh-ed25519', 'sk-ssh-ed25519@openssh.com'}:
            raise ValueError('chave_invalida_sem_comentario')
        raw = base64.b64decode(key[1], validate=True)
        if raw in keys:
            raise ValueError('chave_compartilhada')
        users.add(user)
        keys.add(raw)
    return admins


def configuracoes(admins):
    return {
        '/etc/ssh/sshd_config.d/00-fvcoletor.conf':
            'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin no\n'
            'PubkeyAuthentication yes\nAllowUsers ' + ' '.join(a['usuario'] for a in admins) + '\n',
        '/etc/apt/apt.conf.d/99-fvcoletor-security':
            '#clear Unattended-Upgrade::Allowed-Origins;\n'
            '#clear Unattended-Upgrade::Origins-Pattern;\n'
            'Unattended-Upgrade::Allowed-Origins { "${distro_id}:${distro_codename}-security"; };\n'
            'APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "1";\n',
        '/etc/systemd/journald.conf.d/99-fvcoletor.conf':
            '[Journal]\nSystemMaxUse=256M\nRuntimeMaxUse=64M\nMaxRetentionSec=14day\n',
    }
