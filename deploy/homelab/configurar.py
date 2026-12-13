"""Operações locais privilegiadas do provisionamento, nunca chamadas por --verificar."""
import json
import os
import pwd
import stat
import subprocess
import sys
from pathlib import Path

from comum import APP, DADOS, administradores, configuracoes, parametros


def rodar(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout  # noqa: S603


def seguro(path):
    path = Path(path)
    if not path.is_file() or path.is_symlink():
        raise ValueError('arquivo_parametro_inseguro')
    for p in [path, *path.parents]:
        st = p.stat()
        if st.st_uid != 0 or st.st_mode & 0o022:
            raise ValueError('parametro_ou_ancestral_nao_controlado_por_root')


def gravar(path, texto, modo=0o644):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise ValueError('destino_link_simbolico')
    changed = not path.exists() or path.read_text(encoding='utf-8') != texto
    if changed:
        path.write_text(texto, encoding='utf-8')
    if stat.S_IMODE(path.stat().st_mode) != modo:
        path.chmod(modo)
    return changed


def permissao(path, modo, uid, gid):
    st = path.stat()
    if stat.S_IMODE(st.st_mode) != modo:
        path.chmod(modo)
    if (st.st_uid, st.st_gid) != (uid, gid):
        os.chown(path, uid, gid)


def preparar_dados(uid, gid):
    """O servico controla o home: nunca seguir seus links como root (nem em corrida)."""
    try:
        os.mkdir(DADOS, 0o700)
    except FileExistsError:
        pass
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    home_fd = os.open(DADOS, flags)
    tmp_fd = None
    try:
        try:
            os.mkdir('tmp', 0o700, dir_fd=home_fd)
        except FileExistsError:
            pass
        tmp_fd = os.open('tmp', flags, dir_fd=home_fd)
        # Ambos abertos com O_NOFOLLOW antes de qualquer alteracao de dono/modo.
        for fd in (home_fd, tmp_fd):
            st = os.fstat(fd)
            if not stat.S_ISDIR(st.st_mode):
                raise ValueError('diretorio_dados_invalido')
            if stat.S_IMODE(st.st_mode) != 0o700:
                os.fchmod(fd, 0o700)
            if (st.st_uid, st.st_gid) != (uid, gid):
                os.fchown(fd, uid, gid)
    finally:
        if tmp_fd is not None:
            os.close(tmp_fd)
        os.close(home_fd)


def aplicar(config, origem, param_path):
    admins = administradores(config['ADMINS_ARQUIVO'])
    for a in admins:
        user = a['usuario']
        try:
            conta = pwd.getpwnam(user)
        except KeyError:
            rodar('/usr/sbin/useradd', '--create-home', '--shell', '/bin/bash', user)
            conta = pwd.getpwnam(user)
        if conta.pw_uid == 0:
            raise ValueError('administrador_uid_zero')
        if conta.pw_shell != '/bin/bash':
            rodar('/usr/sbin/usermod', '--shell', '/bin/bash', user)
        if 'sudo' not in rodar('/usr/bin/id', '-nG', user).split():
            rodar('/usr/sbin/usermod', '-aG', 'sudo', user)
        ssh = Path(conta.pw_dir) / '.ssh'
        if ssh.is_symlink():
            raise ValueError('ssh_link_simbolico')
        ssh.mkdir(mode=0o700, exist_ok=True)
        permissao(ssh, 0o700, conta.pw_uid, conta.pw_gid)
        keyfile = ssh / 'authorized_keys'
        gravar(keyfile, a['chave'] + '\n', 0o600)
        rodar('/usr/bin/ssh-keygen', '-l', '-f', str(keyfile))
        permissao(keyfile, 0o600, conta.pw_uid, conta.pw_gid)
        # Administração por chave individual; sem senha compartilhada de sudo.
        gravar('/etc/sudoers.d/fvcoletor-' + user, f'{user} ALL=(ALL:ALL) NOPASSWD: ALL\n', 0o440)
    rodar('/usr/sbin/visudo', '-cf', '/etc/sudoers')
    configs = configuracoes(admins)
    ssh_path = Path('/etc/ssh/sshd_config.d/00-fvcoletor.conf')
    anterior = ssh_path.read_text(encoding='utf-8') if ssh_path.exists() else None
    changed = gravar(ssh_path, configs.pop(str(ssh_path)))
    try:
        rodar('/usr/sbin/sshd', '-t')
        for user in ['root', *(a['usuario'] for a in admins)]:
            effective = rodar('/usr/sbin/sshd', '-T', '-C', f'user={user},host=localhost,addr=::1')
            for directive in ('passwordauthentication no', 'kbdinteractiveauthentication no', 'permitrootlogin no', 'port 22'):
                if directive not in effective.splitlines():
                    raise ValueError('sshd_efetivo_divergente')
    except (ValueError, subprocess.CalledProcessError):
        if anterior is None:
            ssh_path.unlink()
        else:
            gravar(ssh_path, anterior)
        raise
    if changed:
        rodar('/usr/bin/systemctl', 'reload', 'ssh')
    journal = False
    for path, texto in configs.items():
        modified = gravar(path, texto)
        journal = journal or (modified and 'journald' in path)
    if journal:
        rodar('/usr/bin/systemctl', 'restart', 'systemd-journald')
    if rodar('/usr/bin/timedatectl', 'show', '-p', 'Timezone', '--value').strip() != 'UTC':
        rodar('/usr/bin/timedatectl', 'set-timezone', 'UTC')
    units = False
    for name in ('fvcoletor.service', 'fvcoletor.timer'):
        units = gravar('/etc/systemd/system/' + name, (origem / name).read_text(encoding='utf-8')) or units
    for name in ('comum.py', 'executar.py'):
        gravar(APP / name, (origem / name).read_text(encoding='utf-8'))
    target = Path('/etc/fvcoletor/parametros.env')
    if param_path.resolve() != target:
        gravar(target, param_path.read_text(encoding='utf-8'))
    if units:
        rodar('/usr/bin/systemctl', 'daemon-reload')
    conta = pwd.getpwnam('fvcoletor')
    preparar_dados(conta.pw_uid, conta.pw_gid)
    for unit in ('fvcoletor.timer', 'unattended-upgrades.service', 'apt-daily.timer', 'apt-daily-upgrade.timer'):
        state = subprocess.run(['/usr/bin/systemctl', 'is-enabled', unit], capture_output=True, text=True, check=False)  # noqa: S603
        if state.returncode:
            rodar('/usr/bin/systemctl', 'enable', unit)
        active = subprocess.run(['/usr/bin/systemctl', 'is-active', unit], capture_output=True, text=True, check=False)  # noqa: S603
        if active.returncode:
            rodar('/usr/bin/systemctl', 'start', unit)


if __name__ == '__main__':
    param_path = Path(sys.argv[2])
    seguro(param_path)
    config = parametros(param_path)
    for key in ('ADMINS_ARQUIVO', 'PLAYWRIGHT_LOCK'):
        seguro(config[key])
    administradores(config['ADMINS_ARQUIVO'])
    if sys.argv[1] == 'parametros':
        for key, value in config.items():
            print(f'{key}={value}')
    elif sys.argv[1] == 'aplicar':
        aplicar(config, Path(__file__).resolve().parent, param_path)
    elif sys.argv[1] == 'registro':
        from comum import sha256
        from playwright.sync_api import sync_playwright

        wheel, lock = map(Path, sys.argv[3:5])
        with sync_playwright() as p:
            chromium = Path(p.chromium.executable_path)
        browser_version = rodar(str(chromium), '--version').strip()
        gravar(APP / 'instalacao.json', json.dumps({'versao': config['VERSAO'],
            'wheel': str(wheel), 'wheel_sha256': sha256(wheel), 'lock': str(lock),
            'lock_sha256': sha256(lock), 'playwright_lock_sha256': sha256(config['PLAYWRIGHT_LOCK']),
            'chromium': str(chromium), 'chromium_sha256': sha256(chromium), 'chromium_versao': browser_version,
            'attestation_verificada': True}, indent=2) + '\n')
