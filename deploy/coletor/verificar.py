"""Auditoria local SOMENTE LEITURA. subprocessos de consulta em lista fechada."""
import json
import re
import subprocess
import sys
from pathlib import Path

from comum import APP, PACOTES, administradores, configuracoes, parametros, sha256


def consulta(*args):
    try:
        r = subprocess.run(args, capture_output=True, text=True, check=False)  # noqa: S603
        return r.stdout.strip() if r.returncode == 0 else ''
    except OSError:
        return ''


def ufw_correto(texto):
    if 'Status: active' not in texto or 'Default: deny (incoming), allow (outgoing)' not in texto:
        return False
    regras = [l for l in texto.splitlines() if re.search(r'\b(ALLOW|DENY|REJECT|LIMIT)\b', l)]
    return bool(regras) and all(re.fullmatch(r'OpenSSH(?: \(v6\))?\s+ALLOW IN\s+Anywhere(?: \(v6\))?', l.strip()) for l in regras)


def verificar(path):
    itens = {}

    def item(nome, ok):
        itens[nome] = 'ok' if ok else 'divergente'

    def conteudo(path):
        try:
            return Path(path).read_text(encoding='utf-8')
        except OSError:
            return ''

    config = parametros(path)
    admins = administradores(config['ADMINS_ARQUIVO'])
    item('ubuntu_24_04', 'VERSION_ID="24.04"' in conteudo('/etc/os-release') and '\nID=ubuntu\n' in conteudo('/etc/os-release'))
    for pacote in PACOTES:
        item('pacote_' + pacote, consulta('/usr/bin/dpkg-query', '-W', '-f=${Status}', pacote) == 'install ok installed')
    item('gh_attestation', bool(consulta('/usr/bin/gh', 'attestation', 'verify', '--help')))
    conta = consulta('/usr/bin/getent', 'passwd', 'fvcoletor').split(':')
    item('conta_servico', len(conta) == 7 and conta[2] != '0' and conta[5:] == ['/var/lib/fvcoletor', '/usr/sbin/nologin']
         and consulta('/usr/bin/id', '-Gn', 'fvcoletor') == 'fvcoletor')
    for path, esperado in configuracoes(admins).items():
        item(path, conteudo(path) == esperado)
    item('sshd_sintaxe', consulta('/usr/sbin/sshd', '-T') != '')
    for a in admins:
        efetivo = consulta('/usr/sbin/sshd', '-T', '-C', f"user={a['usuario']},host=localhost,addr=::1").splitlines()
        item('sshd_efetivo_' + a['usuario'], all(x in efetivo for x in (
            'passwordauthentication no', 'kbdinteractiveauthentication no', 'permitrootlogin no', 'port 22',
            'allowusers ' + ' '.join(a['usuario'] for a in admins))))
        dados = consulta('/usr/bin/getent', 'passwd', a['usuario']).split(':')
        key = Path(dados[5]) / '.ssh/authorized_keys' if len(dados) == 7 else Path('/nonexistent')
        item('administrador_' + a['usuario'], conteudo(key) == a['chave'] + '\n'
             and 'sudo' in consulta('/usr/bin/id', '-nG', a['usuario']).split()
             and key.is_file() and key.stat().st_mode & 0o777 == 0o600)
    item('ufw', ufw_correto(consulta('/usr/sbin/ufw', 'status', 'verbose')))
    item('UTC', consulta('/usr/bin/timedatectl', 'show', '-p', 'Timezone', '--value') == 'UTC')
    apt = consulta('/usr/bin/apt-config', 'dump')
    origins = [l for l in apt.splitlines() if re.match(r'Unattended-Upgrade::(?:Allowed-Origins|Origins-Pattern):: ', l)]
    item('atualizacoes_so_seguranca', origins == ['Unattended-Upgrade::Allowed-Origins:: "${distro_id}:${distro_codename}-security";']
         and 'APT::Periodic::Unattended-Upgrade "1";' in apt)
    journal = consulta('/usr/bin/systemd-analyze', 'cat-config', 'systemd/journald.conf')
    for key, value in (('SystemMaxUse', '256M'), ('RuntimeMaxUse', '64M'), ('MaxRetentionSec', '14day')):
        values = re.findall(r'^' + key + r'=(.*)$', journal, re.M)
        item('journald_' + key, bool(values) and values[-1] == value)
    for unit in ('fvcoletor.service', 'fvcoletor.timer'):
        item(unit, conteudo('/etc/systemd/system/' + unit) == conteudo(Path(__file__).parent / unit))
    for key, value in (('NoNewPrivileges', 'yes'), ('ProtectSystem', 'strict'), ('ProtectHome', 'yes'),
                       ('PrivateTmp', 'yes'), ('User', 'fvcoletor'), ('Group', 'fvcoletor'),
                       ('ReadWritePaths', '/var/lib/fvcoletor')):
        item('systemd_efetivo_' + key,
             consulta('/usr/bin/systemctl', 'show', 'fvcoletor.service', '-p', key, '--value') == value)
    for unit in ('fvcoletor.timer', 'unattended-upgrades.service', 'apt-daily.timer', 'apt-daily-upgrade.timer'):
        item(unit + '_habilitado', consulta('/usr/bin/systemctl', 'is-enabled', unit) == 'enabled')
        item(unit + '_ativo', consulta('/usr/bin/systemctl', 'is-active', unit) == 'active')
    py = str(APP / 'venv/bin/python')
    item('versao_pacote', consulta(py, '-B', '-c', 'from importlib.metadata import version; print(version("freoa-verifica"))') == config['VERSAO'])
    item('versao_playwright', consulta(py, '-B', '-c', 'from importlib.metadata import version; print(version("playwright"))') == config['PLAYWRIGHT_VERSAO'])
    try:
        registro = json.loads((APP / 'instalacao.json').read_text(encoding='utf-8'))
        item('instalacao_hashes', registro['attestation_verificada'] is True and registro['versao'] == config['VERSAO']
             and sha256(registro['wheel']) == registro['wheel_sha256'] and sha256(registro['lock']) == registro['lock_sha256']
             and sha256(config['PLAYWRIGHT_LOCK']) == registro['playwright_lock_sha256'])
        browser = registro['chromium']
        deps = consulta('/usr/bin/ldd', browser)
        item('chromium_dependencias', bool(deps) and 'not found' not in deps)
        item('chromium_hash_versao', sha256(browser) == registro['chromium_sha256']
             and consulta(browser, '--version') == registro['chromium_versao'])
    except (OSError, ValueError, KeyError):
        item('instalacao_hashes', False)
    token = Path('/etc/fvcoletor/caixa-token')
    item('token_permissoes', token.is_file() and token.stat().st_uid == 0 and token.stat().st_mode & 0o777 == 0o600)
    for name, status in itens.items():
        print(f'{status}: {name}')
    return 0 if all(v == 'ok' for v in itens.values()) else 1


if __name__ == '__main__':
    if sys.argv[1] == '--ufw':
        raise SystemExit(0 if ufw_correto(sys.argv[2]) else 1)
    raise SystemExit(verificar(sys.argv[1]))
