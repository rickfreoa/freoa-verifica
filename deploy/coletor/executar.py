"""Runner do timer; manifesto lateral também em falha. Não cria comando de coleta."""
import json
import os
import socket
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

from comum import DADOS, parametros, sha256


def agora():
    return datetime.now(timezone.utc).isoformat()


def identidade(config):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        binary = Path(p.chromium.executable_path)
    result = subprocess.run([str(binary), '--version'], capture_output=True, text=True, check=True)  # noqa: S603
    return {'hostname': socket.gethostname(), 'machine_id_sha256': sha256('/etc/machine-id'),
            'provedor': config['PROVEDOR'], 'ip_saida': config['IP_SAIDA'],
            'pacote_versao': version('freoa-verifica'),
            'comandos_identidade': [{'argv': [str(binary), '--version'], 'codigo_saida': result.returncode}],
            'chromium': {'versao': result.stdout.strip(), 'sha256': sha256(binary)}}


def executar(config, *, dados=DADOS, fv='/opt/fvcoletor/venv/bin/fv'):
    inicio = agora()
    run = dados / 'saidas' / uuid.uuid4().hex
    run.mkdir(parents=True, mode=0o700 if os.name != 'nt' else 0o777)
    manifest = {'formato': 'fvcoletor-execucao-1', 'inicio_utc': inicio, 'fim_utc': None,
                'comandos': [], 'snapshot_sha256': None, 'concluida': False}
    destino = run / 'manifesto-execucao.json'
    codigo = 1
    try:
        manifest.update(identidade(config))
        comandos = [
            [fv, 'acervo', 'manter', '--json'],
            [fv, 'acervo', 'conferir', '--estrito', '--gravar-manifesto', str(run / 'bateria.json'), '--json'],
            [fv, 'snapshot', 'export', str(run / 'snapshot.tar.gz'), '--json'],
        ]
        for i, cmd in enumerate(comandos):
            log_path = run / f'comando-{i}.json'
            with log_path.open('wb') as log, (run / f'comando-{i}.stderr.log').open('wb') as err:
                result = subprocess.run(cmd, stdout=log, stderr=err, check=False)  # noqa: S603
            codigo = result.returncode
            registro = {'argv': cmd, 'codigo_saida': codigo}
            manifest['comandos'].append(registro)
            if codigo:
                return codigo
            try:
                status = json.loads(log_path.read_text(encoding='utf-8')).get('status')
            except (ValueError, AttributeError):
                status = None
            registro['status'] = status
            if status != 'ok':
                return 1  # manter pode sair 0 com parcial; isso nao autoriza publicacao.
        manifest['snapshot_sha256'] = sha256(run / 'snapshot.tar.gz')
        manifest['bateria_sha256'] = sha256(run / 'bateria.json')
        manifest['concluida'] = True
        codigo = 0
    finally:
        manifest['fim_utc'] = agora()
        destino.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    # O manifesto descreve a coleta, encerrada antes do envio. O envio tem log lateral separado.
    # Token nunca aparece em argv, no manifesto ou no ambiente dos comandos fv.
    token = Path(os.environ['CREDENTIALS_DIRECTORY'], 'caixa-token').read_text(encoding='utf-8').strip()
    env = {**os.environ, 'GH_TOKEN': token, 'GH_CONFIG_DIR': str(dados / 'gh')}
    tag = 'coleta-' + run.name
    cmd = ['/usr/bin/gh', 'release', 'create', tag, str(run / 'snapshot.tar.gz'),
           str(run / 'snapshot.tar.gz.sha256'), str(destino), str(run / 'bateria.json'),
           '--repo', config['CAIXA_REPO'], '--title', tag, '--notes', 'Coleta pendente de reverificacao.']
    with (run / 'envio.log').open('wb') as log:
        result = subprocess.run(cmd, env=env, stdout=log, stderr=subprocess.STDOUT, check=False)  # noqa: S603
    (run / 'envio.json').write_text(json.dumps({'argv': cmd, 'codigo_saida': result.returncode}), encoding='utf-8')
    return result.returncode


if __name__ == '__main__':
    raise SystemExit(executar(parametros(sys.argv[1])))
