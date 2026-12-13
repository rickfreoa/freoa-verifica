"""Contratos offline do coletor; todos os acervos de teste são sintéticos."""
import ast
import importlib.util
import json
import re
import sys
import types
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "deploy/homelab"
pytestmark = pytest.mark.repositorio


def modulo(nome):
    spec = importlib.util.spec_from_file_location(nome, DEPLOY / f"{nome}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(DEPLOY))
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.path.pop(0)
    return mod


def test_workflow_sha_permissoes_e_ordem():
    wf = yaml.safe_load((ROOT / ".github/workflows/snapshot-coletado.yml").read_text("utf-8"))
    assert wf["permissions"] == {"contents": "read"}
    for job in wf["jobs"].values():
        assert "permissions" in job
        for step in job.get("steps", []):
            if "uses" in step:
                assert re.fullmatch(r"[\w/-]+@[0-9a-f]{40}", step["uses"])
    checks = wf["jobs"]["verificar"]
    assert checks["permissions"] == {"contents": "read"}
    publish = wf["jobs"]["publicar"]
    assert publish["needs"] == "verificar"
    steps = publish["steps"]
    attest = next(i for i, s in enumerate(steps) if s.get("uses", "").startswith("actions/attest-build-provenance@"))
    release = next(i for i, s in enumerate(steps) if "gh release create" in s.get("run", ""))
    assert attest < release
    assert "manifesto-execucao.json" in steps[attest]["with"]["subject-path"]


@pytest.mark.parametrize('arquivo', sorted((ROOT / '.github/workflows').glob('*.yml')), ids=lambda p: p.name)
def test_todos_workflows_acoes_fixadas_e_permissoes_declaradas(arquivo):
    wf = yaml.safe_load(arquivo.read_text('utf-8'))
    assert isinstance(wf.get('permissions'), dict)
    for job in wf['jobs'].values():
        assert isinstance(job.get('permissions', wf['permissions']), dict)
        for step in job.get('steps', []):
            if 'uses' in step:
                assert re.fullmatch(r'[\w/-]+@[0-9a-f]{40}', step['uses'])


def test_verificar_so_le_sem_escrita():
    shell = (DEPLOY / "provisionar.sh").read_text("utf-8")
    branch = shell.split('# FIM DO MODO SOMENTE LEITURA')[0]
    assert 'exec python3 -B "$DIR/verificar.py"' in branch
    assert not re.search(r"\b(mkdir|install|chmod|chown|apt-get|tee|touch|useradd|systemctl)\b", branch)
    tree = ast.parse((DEPLOY / "verificar.py").read_text("utf-8"))
    writes = {"write_text", "write_bytes", "mkdir", "unlink", "chmod", "chown", "rename", "replace"}
    assert not any(isinstance(n, ast.Attribute) and n.attr in writes for n in ast.walk(tree))


def test_parametros_nao_executam_shell_e_chaves_nao_compartilhadas(tmp_path):
    common = modulo("comum")
    env = tmp_path / "params.env"
    env.write_text("PROVEDOR=$(touch proibido)\n", encoding="utf-8")
    with pytest.raises(ValueError):
        common.parametros(env)
    admin = tmp_path / "admins.json"
    admin.write_text(json.dumps([{"usuario": "operador_a", "chave": "ssh-ed25519 AAAA"},
                                 {"usuario": "operador_b", "chave": "ssh-ed25519 AAAA"}]), encoding="utf-8")
    with pytest.raises(ValueError, match="compartilhada"):
        common.administradores(admin)


def test_manifesto_em_falha_sem_upload(tmp_path, monkeypatch):
    runner = modulo("executar")
    monkeypatch.setattr(runner, "identidade", lambda _: {"hostname": "sintetico", "chromium": {}})
    calls = []

    def fake(cmd, **kwargs):
        calls.append(cmd)
        return type("R", (), {"returncode": 7})()

    monkeypatch.setattr(runner.subprocess, "run", fake)
    assert runner.executar({"PROVEDOR": "sintetico", "IP_SAIDA": "", "CAIXA_REPO": "org/caixa"},
                          dados=tmp_path, fv="fv") == 7
    manifest = json.loads(next(tmp_path.glob("saidas/*/manifesto-execucao.json")).read_text("utf-8"))
    assert manifest["comandos"][0]["codigo_saida"] == 7
    assert manifest["inicio_utc"] and manifest["fim_utc"]
    assert len(calls) == 1 and calls[0][1:3] == ["acervo", "manter"]


def test_manter_parcial_com_exit_zero_nao_publica(tmp_path, monkeypatch):
    runner = modulo('executar')
    monkeypatch.setattr(runner, 'identidade', lambda _: {'hostname': 'sintetico'})
    calls = []

    def fake(cmd, **kwargs):
        calls.append(cmd)
        assert len(calls) == 1, 'resultado parcial nao pode prosseguir para conferir/export'
        kwargs['stdout'].write(b'{"status":"parcial"}')
        return type('R', (), {'returncode': 0})()

    monkeypatch.setattr(runner.subprocess, 'run', fake)
    assert runner.executar({}, dados=tmp_path, fv='fv') != 0
    assert len(calls) == 1
    m = json.loads(next(tmp_path.glob('saidas/*/manifesto-execucao.json')).read_text('utf-8'))
    assert m['concluida'] is False and m['comandos'][0]['codigo_saida'] == 0


def test_publicacao_recusa_digest_e_manifesto_invalido(tmp_path):
    validator = modulo("validar_publicacao")
    (tmp_path / "snapshot.tar.gz").write_bytes(b"sintetico")
    (tmp_path / "snapshot.tar.gz.sha256").write_text("0" * 64 + "  snapshot.tar.gz\n", encoding="utf-8")
    (tmp_path / "manifesto-execucao.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError):
        validator.validar(tmp_path, tmp_path / "validacao")


@pytest.fixture
def coleta_sintetica(tmp_path):
    import hashlib
    import ipaddress

    from freoa_verifica import bateria, snapshot
    from freoa_verifica.ids import new_ulid
    from freoa_verifica.service import Verifica
    from freoa_verifica.store import repo
    from freoa_verifica.transport import Response

    home, entrada = tmp_path / 'home', tmp_path / 'entrada'
    entrada.mkdir()
    with Verifica(home) as svc:
        body = b'documento sintetico para teste do gate de publicacao'
        resp = Response('https://example.invalid/teste', 'https://example.invalid/teste', 200, {}, body,
                        hashlib.sha256(body).hexdigest(), '2026-01-01T00:00:00+00:00', [], 'text/plain')
        svc.conn.execute("INSERT OR IGNORE INTO source(id, authority, profile, hosts_json) VALUES ('stj','STJ','p','[]')")
        capture = repo.save_capture(svc.conn, resp, 'stj', home=home)
        did = repo.upsert_decision(svc.conn, court='STJ', kind='acordao', number='sintetico',
                                   organ='sintetico', official_id='sintetico', judgment_date='2026-01-01')
        svc.conn.execute('INSERT INTO decision_document(id,decision_id,capture_id,kind,text) VALUES (?,?,?,?,?)',
                         (new_ulid(), did, capture, 'ementa', body.decode()))
        svc.conn.commit()
        assert bateria.executar(home, estrito=True, gravar=entrada / 'bateria.json')['status'] == 'ok'
        assert snapshot.export_snapshot(svc.conn, home, entrada / 'snapshot.tar.gz')['status'] == 'ok'
    common = modulo('comum')
    m = {'formato': 'fvcoletor-execucao-1', 'concluida': True, 'hostname': 'sintetico',
         'provedor': 'sintetico', 'pacote_versao': '1.4.0a13', 'machine_id_sha256': 'a' * 64,
         'ip_saida': str(ipaddress.IPv6Address(1 << 125)),  # endereco sintetico, nunca consultado
         'chromium': {'versao': 'sintetica', 'sha256': 'b' * 64},
         'inicio_utc': '2026-01-01T00:00:00+00:00', 'fim_utc': '2026-01-01T00:01:00+00:00',
         'snapshot_sha256': common.sha256(entrada / 'snapshot.tar.gz'),
         'bateria_sha256': common.sha256(entrada / 'bateria.json'),
         'comandos': [{'argv': ['fv', *cmd], 'codigo_saida': 0, 'status': 'ok'} for cmd in (
             ['acervo', 'manter'], ['acervo', 'conferir'], ['snapshot', 'export'])]}
    (entrada / 'manifesto-execucao.json').write_text(json.dumps(m), encoding='utf-8')
    return entrada


def test_publicacao_roundtrip_real_do_produto_sem_rede(coleta_sintetica, tmp_path):
    validator = modulo('validar_publicacao')
    digest = validator.validar(coleta_sintetica, tmp_path / 'validacao')
    assert len(digest) == 64
    r = json.loads((coleta_sintetica / 'reverificacao.json').read_text('utf-8'))
    assert r['antes']['status'] == r['depois']['status'] == r['instalacao']['status'] == 'ok'


@pytest.mark.parametrize('campo,valor', [('concluida', False), ('snapshot_sha256', '0' * 64),
                                       ('machine_id_sha256', None), ('comandos', []), ('fim_utc', '2025-01-01'),
                                       ('ip_saida', None), ('ip_saida', ''),
                                       ('fim_utc', '2026-01-01T00:01:00+01:00')])
def test_publicacao_falha_fechada_manifesto(coleta_sintetica, tmp_path, campo, valor):
    path = coleta_sintetica / 'manifesto-execucao.json'
    m = json.loads(path.read_text('utf-8'))
    m[campo] = valor
    path.write_text(json.dumps(m), encoding='utf-8')
    with pytest.raises((ValueError, TypeError)):
        modulo('validar_publicacao').validar(coleta_sintetica, tmp_path / 'validacao')


def test_ufw_recusa_porta_extra_e_inativo():
    verificar = modulo('verificar')
    base = 'Status: active\nDefault: deny (incoming), allow (outgoing), disabled (routed)\nOpenSSH ALLOW IN Anywhere'
    assert verificar.ufw_correto(base)
    assert not verificar.ufw_correto(base + '\n443 ALLOW IN Anywhere')
    assert not verificar.ufw_correto(base.replace('active', 'inactive'))


def test_publicacao_recusa_manifesto_parcial_exit_zero(coleta_sintetica, tmp_path):
    path = coleta_sintetica / 'manifesto-execucao.json'
    m = json.loads(path.read_text('utf-8'))
    m['comandos'][0]['status'] = 'parcial'
    path.write_text(json.dumps(m), encoding='utf-8')
    with pytest.raises(ValueError, match='coleta_incompleta'):
        modulo('validar_publicacao').validar(coleta_sintetica, tmp_path / 'validacao')


def test_publicacao_reconfere_s4_mesmo_com_digest_coerente(coleta_sintetica, tmp_path):
    path = coleta_sintetica / 'bateria.json'
    m = json.loads(path.read_text('utf-8'))
    m['conteudo']['decisoes'] += 1
    path.write_text(json.dumps(m), encoding='utf-8')
    execution = coleta_sintetica / 'manifesto-execucao.json'
    meta = json.loads(execution.read_text('utf-8'))
    meta['bateria_sha256'] = modulo('comum').sha256(path)
    execution.write_text(json.dumps(meta), encoding='utf-8')
    with pytest.raises(ValueError, match='S4_antes_instalacao'):
        modulo('validar_publicacao').validar(coleta_sintetica, tmp_path / 'validacao')


def test_publicacao_recusa_esquema_incompativel_com_hashes_coerentes(coleta_sintetica, tmp_path):
    from freoa_verifica import snapshot

    common = modulo('comum')
    directory = tmp_path / 'mutacao_sintetica'
    directory.mkdir()
    archive = coleta_sintetica / 'snapshot.tar.gz'
    snapshot._extract_archive(archive, directory)
    path = directory / 'MANIFEST.json'
    m = json.loads(path.read_text('utf-8'))
    m['esquema'] = [-1]
    path.write_text(json.dumps(m), encoding='utf-8')
    digest = common.sha256(path)
    (directory / 'MANIFEST.sha256').write_text(digest + '\n', encoding='utf-8')
    sums = {**m['arquivos_sha256'], 'MANIFEST.json': digest}
    (directory / 'SHA256SUMS').write_text(''.join(f'{h}  {name}\n' for name, h in sorted(sums.items())), encoding='utf-8')
    archive.unlink()
    snapshot.pack_snapshot(directory, archive)
    path = coleta_sintetica / 'manifesto-execucao.json'
    m = json.loads(path.read_text('utf-8'))
    m['snapshot_sha256'] = common.sha256(archive)
    path.write_text(json.dumps(m), encoding='utf-8')
    with pytest.raises(ValueError, match='esquema_incompativel'):
        modulo('validar_publicacao').validar(coleta_sintetica, tmp_path / 'validacao')


def test_reprovisionar_recusa_link_em_tmp_sem_chown_do_destino(monkeypatch):
    import errno

    # Simula o contrato POSIX tambem no Windows; ELOOP equivale ao link plantado
    # pelo servico entre mkdir e open. Nunca manipula /etc ou outro caminho real.
    monkeypatch.setitem(sys.modules, 'pwd', types.SimpleNamespace())
    config = modulo('configurar')
    monkeypatch.setattr(config.os, 'O_DIRECTORY', 0x10000, raising=False)
    monkeypatch.setattr(config.os, 'O_NOFOLLOW', 0x20000, raising=False)
    monkeypatch.setattr(config.os, 'O_CLOEXEC', 0x40000, raising=False)
    monkeypatch.setattr(config.os, 'mkdir', lambda *a, **kw: None)
    changes, opens = [], []

    def fake_open(path, flags, **kwargs):
        opens.append((path, flags, kwargs))
        assert flags & config.os.O_NOFOLLOW
        if len(opens) == 2:
            assert kwargs['dir_fd'] == 91
            raise OSError(errno.ELOOP, 'link sintetico')
        return 91

    monkeypatch.setattr(config.os, 'open', fake_open)
    monkeypatch.setattr(config.os, 'close', lambda fd: None)
    monkeypatch.setattr(config.os, 'fchmod', lambda *a: changes.append(a), raising=False)
    monkeypatch.setattr(config.os, 'fchown', lambda *a: changes.append(a), raising=False)
    with pytest.raises(OSError):
        config.preparar_dados(123, 123)
    assert not changes  # nem o proprio home e alterado antes de abrir ambos com seguranca
    assert len(opens) == 2 and opens[1][0] == 'tmp'


@pytest.mark.skipif(sys.platform == 'win32', reason='O_NOFOLLOW/dir_fd exigem POSIX; contrato simulado no Windows')
def test_posix_link_real_e_idempotencia_dos_descritores(tmp_path, monkeypatch):
    import os

    config = modulo('configurar')
    home, alvo = tmp_path / 'dados', tmp_path / 'sentinela'
    home.mkdir()
    alvo.mkdir(mode=0o755)
    (home / 'tmp').symlink_to(alvo, target_is_directory=True)
    antes = alvo.stat()
    monkeypatch.setattr(config, 'DADOS', home)
    with pytest.raises(OSError):
        config.preparar_dados(os.getuid(), os.getgid())
    assert alvo.stat().st_mode == antes.st_mode and alvo.stat().st_uid == antes.st_uid
    (home / 'tmp').unlink()
    config.preparar_dados(os.getuid(), os.getgid())
    estado = [(p.stat().st_mode, p.stat().st_uid, p.stat().st_ctime_ns) for p in (home, home / 'tmp')]
    config.preparar_dados(os.getuid(), os.getgid())
    assert estado == [(p.stat().st_mode, p.stat().st_uid, p.stat().st_ctime_ns) for p in (home, home / 'tmp')]
