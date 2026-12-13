"""RegressÃµes ZDR; chaves e acervos sintÃ©ticos gerados durante o teste."""
import asyncio
import ast
import json
import importlib.util
import time
from pathlib import Path

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization

ROOT = Path(__file__).resolve().parents[1]


def deploy_module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'deploy/consulta' / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.repositorio
def test_preflight_recusa_firewall_default_allow(monkeypatch):
    mod = deploy_module('verificar')
    text = ('Status: active\nDefault: allow (incoming), allow (outgoing), deny (routed)\n'
            '443/tcp ALLOW IN 160.79.104.0/21\n443/tcp ALLOW IN 153.61.208.0/20\n'
            '22/tcp on tailscale0 ALLOW IN Anywhere\n')
    monkeypatch.setattr(mod, 'comando', lambda *args: (0, text) if args[0] == 'ufw' else (1, ''))
    assert mod.verificar()['firewall'] is False


@pytest.mark.repositorio
def test_firewall_443_so_faixas_ssh_so_tailnet():
    mod = deploy_module('verificar')
    allowed = ['160.79.104.0/21', '153.61.208.0/20']
    text = ('Status: active\nDefault: deny (incoming), allow (outgoing), deny (routed)\n'
            '443/tcp ALLOW IN 160.79.104.0/21\n443/tcp ALLOW IN 153.61.208.0/20\n'
            '22/tcp on tailscale0 ALLOW IN Anywhere\n443/tcp on tailscale0 ALLOW IN Anywhere\n')
    assert mod.firewall_ok(text, allowed)
    for extra in ('22/tcp ALLOW IN Anywhere', '443/tcp ALLOW IN Anywhere (v6)',
                  '443/tcp LIMIT IN Anywhere', '80/tcp on tailscale0 ALLOW IN Anywhere',
                  '443/tcp ALLOW IN Anywhere # 160.79.104.0/21 153.61.208.0/20'):
        assert not mod.firewall_ok(text + extra + '\n', allowed)


def test_sqlite_temporarios_em_memoria(verifica_populada, monkeypatch):
    from freoa_verifica.service import Verifica

    verifica_populada = verifica_populada[0]
    verifica_populada.close()
    monkeypatch.setenv('FV_READ_ONLY', '1')
    svc = Verifica(home=verifica_populada.home)
    assert svc.conn.execute('PRAGMA temp_store').fetchone()[0] == 2
    with pytest.raises(Exception, match='readonly'):
        svc.conn.execute("DELETE FROM work")
    svc.close()


@pytest.fixture
def oauth(tmp_path):
    from freoa_verifica.consulta_zdr import Config, Verificador

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public = key.public_key().public_bytes(serialization.Encoding.PEM,
                                         serialization.PublicFormat.SubjectPublicKeyInfo)
    (tmp_path / 'public.pem').write_bytes(public)
    config = dict(issuer='https://id.example', resource='https://consulta.example/mcp',
                  public_key=str(tmp_path / 'public.pem'), subjects=['titular-a', 'titular-b'],
                  scope='consulta')
    p = tmp_path / 'oauth.json'
    p.write_text(json.dumps(config), encoding='utf-8')
    verifier = Verificador(Config.ler(p))
    claims = dict(iss=config['issuer'], aud=config['resource'], sub='titular-a',
                  exp=int(time.time()) + 300, iat=int(time.time()), scope='consulta', client_id='cliente')
    return verifier, key, claims


def test_oauth_valida_identidade_audiencia_escopo_expiracao(oauth):
    verifier, key, claims = oauth
    def verify(c):
        return asyncio.run(verifier.verify_token(jwt.encode(c, key, algorithm='RS256')))
    assert verify(claims).subject == 'titular-a'
    for delta in ({'sub': 'intruso'}, {'aud': 'outro'}, {'iss': 'https://outro.example'},
                  {'scope': 'outro'}, {'exp': 1}):
        assert verify({**claims, **delta}) is None
    assert asyncio.run(verifier.verify_token('token-invalido')) is None


@pytest.mark.repositorio
def test_unidade_sem_escrita_em_disco():
    s = (ROOT / 'deploy/consulta/fvconsulta.service').read_text('utf-8')
    for value in ('ProtectSystem=strict', 'ReadOnlyPaths=/srv/fvconsulta',
                  'PrivateTmp=yes', 'ProtectHome=yes', 'NoNewPrivileges=yes', 'LimitCORE=0',
                  'TemporaryFileSystem=/tmp:rw,nosuid,nodev,noexec', '--zdr-config'):
        assert value in s
    assert 'ReadWritePaths' not in s


@pytest.mark.repositorio
def test_separacao_homelab():
    assert not (ROOT / 'deploy/coletor').exists()
    assert (ROOT / 'deploy/homelab/fvcoletor.timer').exists()
    assert 'deploy/homelab/validar_publicacao.py' in (
        ROOT / '.github/workflows/snapshot-coletado.yml').read_text('utf-8')


def interpolacoes_sensiveis(source):
    tree = ast.parse(source)
    sensitive = {'q', 'query', 'consulta', 'texto', 'trecho', 'citacao', 'arguments', 'params', 'token', 'claims'}
    findings = []
    for node in ast.walk(tree):
        is_log = isinstance(node, ast.Call) and ((isinstance(node.func, ast.Name) and node.func.id == 'print') or
            (isinstance(node.func, ast.Attribute) and node.func.attr in
             {'debug', 'info', 'warning', 'error', 'exception', 'critical', 'log'}))
        if isinstance(node, ast.Raise) or is_log:
            if any(isinstance(n, ast.Name) and n.id in sensitive for n in ast.walk(node)):
                findings.append(node.lineno)
    return findings


@pytest.mark.repositorio
def test_sem_interpolacao_de_consulta_em_excecao_ou_log():
    # Guard de fonte: impede introduzir eco de entradas nos pontos de diagnóstico.
    for filename in ('consulta_zdr.py', 'mcp_server.py', 'service.py'):
        assert not interpolacoes_sensiveis((ROOT / 'freoa_verifica' / filename).read_text('utf-8'))
    assert interpolacoes_sensiveis('raise ValueError(f"consulta: {q}")')
    assert interpolacoes_sensiveis('logger.error("consulta %s", arguments)')


@pytest.mark.repositorio
def test_verificacao_deploy_sem_escrita():
    shell = (ROOT / 'deploy/consulta/provisionar.sh').read_text('utf-8')
    branch = shell.split('# FIM DO MODO SOMENTE LEITURA')[0]
    assert 'exec python3 -B "$DIR/verificar.py"' in branch
    tree = ast.parse((ROOT / 'deploy/consulta/verificar.py').read_text('utf-8'))
    writes = {'write_text', 'write_bytes', 'mkdir', 'unlink', 'chmod', 'chown', 'rename', 'replace'}
    assert not any(isinstance(n, ast.Attribute) and n.attr in writes for n in ast.walk(tree))
