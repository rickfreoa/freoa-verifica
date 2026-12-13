"""Canário offline em processo Windows isolado; tudo sintético, sem fonte real."""
import importlib.util
import hashlib
import json
import os
import secrets
import socket
import subprocess
import sys
import time
from pathlib import Path

import jwt
import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.repositorio


@pytest.fixture
def canario():
    # Só importa no job de checkout; coleta da wheel não tem deploy/.
    spec = importlib.util.spec_from_file_location('canario', ROOT / 'deploy/consulta/canario.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_scanner_detecta_ate_cruzamento_de_bloco(tmp_path, canario):
    marker = secrets.token_bytes(32)
    p = tmp_path / 'positivo.bin'
    p.write_bytes(b'x' * (1024 * 1024 - 10) + marker)
    assert canario.varrer([tmp_path], marker)
    p.write_bytes(b'limpo')
    assert not canario.varrer([tmp_path], marker)


@pytest.mark.parametrize('arguments', [False, True])
def test_scanner_detecta_digest_sem_conteudo(tmp_path, canario, arguments):
    marker = b'FVZDR_consulta_sintetica'
    value = json.dumps({'q': marker.decode(), 'fonte': '__somente_local__'},
                       sort_keys=True).encode() if arguments else marker
    for digest in (hashlib.sha256(value).digest(), hashlib.sha256(value).hexdigest().encode()):
        (tmp_path / 'registro.bin').write_bytes(b'x' * (1024 * 1024 - 10) + digest)
        assert canario.varrer([tmp_path], marker)
        assert canario.varrer_mounts([str(tmp_path)], marker)


def test_canario_falha_para_servicos_antes_de_propagar(monkeypatch, canario):
    calls = []
    def fail(*args):
        raise RuntimeError('falha_sintetica')
    monkeypatch.setattr(canario, '_real', fail)
    monkeypatch.setattr(canario.subprocess, 'run', lambda *a, **kw: calls.append(a[0]))
    with pytest.raises(RuntimeError, match='falha_sintetica'):
        canario.real('https://consulta.example/mcp', '/run/token')
    assert calls == [['/usr/bin/systemctl', 'stop', 'fvconsulta', 'caddy']]


@pytest.mark.serial
def test_canario_consulta_e_erro_processo_isolado(tmp_path, canario):
    from freoa_verifica.service import Verifica

    home = tmp_path / 'acervo'
    svc = Verifica(home=home)
    svc.close()
    database_before = (home / 'verifica.sqlite3').read_bytes()
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public = key.public_key().public_bytes(serialization.Encoding.PEM,
                                         serialization.PublicFormat.SubjectPublicKeyInfo)
    (tmp_path / 'public.pem').write_bytes(public)
    config = dict(issuer='https://id.example', resource='https://consulta.example/mcp',
                  public_key=str(tmp_path / 'public.pem'), subjects=['titular-a', 'titular-b'], scope='consulta')
    (tmp_path / 'oauth.json').write_text(json.dumps(config), encoding='utf-8')
    (tmp_path / 'proxy').mkdir()
    (tmp_path / 'temporarios').mkdir()
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    code = ('import sys,uvicorn; from freoa_verifica.consulta_zdr import Config,app_zdr; '
            'app=app_zdr(Config.ler(sys.argv[1]),sys.argv[2]); '
            'uvicorn.run(app,host="127.0.0.1",port=int(sys.argv[3]),access_log=False,log_config=None,proxy_headers=False)')
    env = {**os.environ, 'TMP': str(tmp_path / 'temporarios'), 'TEMP': str(tmp_path / 'temporarios'),
           'PYTHONPYCACHEPREFIX': str(tmp_path / 'pycache'), 'FV_OFFLINE': '1',
           'PYTHONPATH': str(ROOT)}
    with (tmp_path / 'stdout.log').open('wb') as log:
        process = subprocess.Popen([sys.executable, '-B', '-c', code, str(tmp_path / 'oauth.json'),
                                    str(home), str(port)], cwd=tmp_path, env=env, stdout=log, stderr=log)
        try:
            for _ in range(150):
                if process.poll() is not None:
                    pytest.fail('servidor encerrou antes do canario: ' + (tmp_path / 'stdout.log').read_text())
                try:
                    with socket.create_connection(('127.0.0.1', port), timeout=0.2):
                        break
                except OSError:
                    time.sleep(0.1)
            else:
                pytest.fail('servidor nao iniciou')
            # Marca nunca entra em argv, ambiente, nome de arquivo ou chave.
            marker = 'FVZDR_' + secrets.token_hex(32)
            token = jwt.encode(dict(iss=config['issuer'], aud=config['resource'], sub='titular-a',
                                    exp=int(time.time()) + 120, iat=int(time.time()),
                                    scope='consulta', client_id='canario'), key, algorithm='RS256')
            with httpx.Client(base_url=f'http://127.0.0.1:{port}', trust_env=False) as client:
                response = client.post('/mcp', json={'jsonrpc': '2.0', 'id': 0, 'method': 'tools/list'})
                assert response.status_code == 401
                assert 'resource_metadata=' in response.headers['www-authenticate']
                metadata = client.get('/.well-known/oauth-protected-resource/mcp').json()
                assert metadata['resource'] == config['resource']
                # v2 preserva o issuer exato sem adicionar barra (RFC 8414).
                import importlib.metadata
                if int(importlib.metadata.version('mcp').split('.')[0]) >= 2:
                    assert metadata['authorization_servers'] == [config['issuer']]
                assert client.post('/mcp?consulta=recusada', headers={
                    'Authorization': 'Bearer ' + token}, json={}).status_code == 400
                assert client.get('/mcp', headers={'Authorization': 'Bearer ' + token}).status_code == 400
            canario.enviar(f'http://127.0.0.1:{port}/mcp', token, marker)
        finally:
            process.terminate()
            process.wait(timeout=20)
    assert not canario.varrer([tmp_path], marker.encode())
    # Detecta inclusive registros só com HMAC/IDs que não contêm a marca literal.
    assert (home / 'verifica.sqlite3').read_bytes() == database_before
    import sqlite3
    with sqlite3.connect((home / 'verifica.sqlite3').as_uri() + '?mode=ro', uri=True) as conn:
        assert conn.execute('SELECT count(*) FROM run').fetchone()[0] == 0
