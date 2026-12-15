"""Exemplo reduzido de I1: a reextração isolada perde a restrição contextual."""

import inspect
import ast
from dataclasses import replace
from pathlib import Path

import pytest

import freoa_verifica.service as service
from freoa_verifica.citation import extract
from tests.test_issue76_corpus import semear


@pytest.fixture
def svc(tmp_path, monkeypatch, proibir_rede):
    monkeypatch.setenv('FV_OFFLINE', '1')
    monkeypatch.setenv('FV_HOME', str(tmp_path))
    with Verifica(home=tmp_path) as instancia:
        semear(instancia)
        yield instancia
    assert not proibir_rede


@pytest.mark.parametrize('campo', ['work', 'path'])
def test_forjada_antes_da_resolucao(svc, monkeypatch, campo):
    ref = extract('art. 4 da Lei 8.069/1990')[0]
    ref = replace(ref, **{campo: WorkKey('cvm', 'resolucao', '160', 2022) if campo == 'work' else None})
    antes = svc.conn.execute('select count(*) from run').fetchone()[0]
    def proibida(*a, **kw):
        pytest.fail('referência forjada chegou à resolução')
    monkeypatch.setattr(svc, '_resolve', proibida)
    with pytest.raises(ValueError) as exc:
        svc._verificar_citacao_com_referencia(ref.raw, _path=ref.path, _cite=ref)
    assert type(exc.value).__name__ == '_ReferenciaDivergente'
    assert svc.conn.execute('select count(*) from run').fetchone()[0] == antes


TEXTO = 'art. 1 da Lei 6.404/1976; art. 4 da Lei 8.069/1990; art. 3 da Resolução CVM 160/2022'


@pytest.mark.parametrize('prefixo', ['e do art.3', 'E DO ART. 3', 'a do art. 3', 'e do artigo 3', 'e do art 3'])
def test_letra_preposta_marcada_em_todas_as_grafias(prefixo):
    ref = extract(prefixo + ' da RCVM 160')[0]
    assert ref.path in {'art3.ali-e', 'art3.ali-a'}
    assert 'residuo_de_dispositivo' in ref.flags


def test_marca_nova_preserva_restricoes_preexistentes():
    ref = extract('e do art. 18 da Resolução CVM 160/2022')[0]
    assert {'citacao_composta', 'residuo_de_dispositivo'} <= set(ref.flags)


def plantar(monkeypatch):
    original = service.extract
    def adulterar(texto, *a, **kw):
        refs = original(texto, *a, **kw)
        if texto == TEXTO:
            assert len(refs) == 3
            refs[1] = replace(refs[1], work=WorkKey('federal', 'lei', '6404', 1976))
        return refs
    monkeypatch.setattr(service, 'extract', adulterar)


def normalizar(obj):
    if isinstance(obj, dict):
        return {k: normalizar(v) for k, v in obj.items() if k not in {'run_id', 'created_at', 'checked_at'}}
    if isinstance(obj, list):
        return [normalizar(v) for v in obj]
    return obj


def conferir_isolamento(svc, original, out):
    assert out['total'] == out['total_processado'] == 3
    for i in (0, 2):
        assert normalizar(out['citacoes'][i]) == normalizar(original['citacoes'][i])
    c = out['citacoes'][1]
    assert c['status'] == 'indisponivel'
    assert c['identity'] == {'status': 'unknown', 'reason_code': 'REFERENCIA_DIVERGENTE', 'evidence': []}
    assert c['evidencia'] is None
    assert 'capture_id' not in str(c), 'PARADA FABLE: _finalizar acrescentou captura'
    assert c['verificacao']['temporal']['status'] in {'not_assessed', 'unknown'}, 'PARADA FABLE: temporal definitivo'
    registro = svc.obter_registro(c['verificacao']['run_id'])
    assert registro['status'] == 'encontrada'
    assert registro['integridade']['confere'] is True
    assert registro['estado']['identity'] == {'status': 'unknown', 'reason_code': 'REFERENCIA_DIVERGENTE'}
    assert service._REFERENCIA_DE_TEXTO.get() is None


def test_isola_divergencia_python(svc, monkeypatch):
    original = svc.verificar_texto(TEXTO)
    plantar(monkeypatch)
    conferir_isolamento(svc, original, svc.verificar_texto(TEXTO))
    svc.verificar_citacao('art. 4 da Lei 8.069/1990')
    assert service._REFERENCIA_DE_TEXTO.get() is None


def test_valueerror_outra_origem(svc, monkeypatch):
    def falha(*a, **kw):
        raise ValueError('outra origem')
    monkeypatch.setattr(svc, '_verificar_citacao', falha)
    with pytest.raises(ValueError, match='outra origem'):
        svc.verificar_texto(TEXTO)
    assert service._REFERENCIA_DE_TEXTO.get() is None


def test_guarda_raw_permanece_valueerror(svc):
    ref = extract('art. 4 da Lei 8.069/1990')[0]
    with pytest.raises(ValueError) as exc:
        svc._verificar_citacao_com_referencia('outro raw', _cite=ref, _path=ref.path)
    assert type(exc.value) is ValueError


def test_obra_trocada_eca_rcvm_sem_registro(svc):
    ref = extract('art. 3 da Resolução CVM 160/2022')[0]
    antes = svc.conn.execute('select count(*) from run').fetchone()[0]
    with pytest.raises(ValueError):
        svc._verificar_citacao_com_referencia('art. 4 da Lei 8.069/1990', _cite=ref, _path=ref.path)
    assert svc.conn.execute('select count(*) from run').fetchone()[0] == antes


def test_ast_excecao_exclusiva():
    tree = ast.parse(Path(service.__file__).read_text(encoding='utf-8'))
    fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == 'verificar_texto')
    guarded = next(n for n in ast.walk(fn) if isinstance(n, ast.Try) and n.finalbody)
    handlers = guarded.handlers
    assert len(handlers) == 1
    assert isinstance(handlers[0].type, ast.Name) and handlers[0].type.id == '_ReferenciaDivergente'
    raises = [n for n in ast.walk(tree) if isinstance(n, ast.Raise) and isinstance(n.exc, ast.Call)
              and isinstance(n.exc.func, ast.Name) and n.exc.func.id == '_ReferenciaDivergente']
    assert len(raises) == 1


def test_isolamento_e_injecao_rest(svc, monkeypatch):
    from fastapi.testclient import TestClient
    from freoa_verifica.rest import create_app
    monkeypatch.delenv('FV_API_TOKEN', raising=False)
    app = create_app(home=str(svc.home), token=None)
    try:
        with TestClient(app, client=('127.0.0.1', 50000), base_url='http://127.0.0.1',
                        raise_server_exceptions=False) as client:
            for route, body in (('/v1/verificacoes', {'citacao': TEXTO}),
                                ('/v1/verificacoes/texto', {'texto': TEXTO})):
                baseline = client.post(route, json=body)
                assert baseline.status_code == 200
                injected = client.post(route, json={**body, '_cite': {'work': 'outra'}, '_path': 'art3'})
                assert injected.status_code in {200, 422}
                if injected.status_code == 200:
                    assert normalizar(injected.json()) == normalizar(baseline.json())
                assert client.get(route, params={**body, '_cite': 'outra', '_path': 'art3'}).status_code == 405
            baseline = client.post('/v1/verificacoes/texto', json={'texto': TEXTO}).json()
            plantar(monkeypatch)
            out = client.post('/v1/verificacoes/texto', json={'texto': TEXTO})
            assert out.status_code == 200
            conferir_isolamento(svc, baseline, out.json())
            def falha(*a, **kw):
                raise ValueError('outra origem')
            monkeypatch.setattr(Verifica, '_verificar_citacao', falha)
            erro = client.post('/v1/verificacoes/texto', json={'texto': TEXTO})
            assert erro.status_code == 500
            assert 'erro_interno' in erro.text
    finally:
        app.state.verifica.close()


def test_isolamento_e_injecao_mcp(svc, monkeypatch):
    import asyncio
    from mcp import Client
    from freoa_verifica import mcp_server as ms
    from tests.test_mcp import _tool_payload
    monkeypatch.setitem(ms._servicos, str(svc.home), svc)
    mcp = ms.create_mcp(home=str(svc.home))
    async def executar():
        async with Client(mcp) as client:
            for tool, body in (('verificar_citacao', {'citacao': TEXTO}), ('verificar_texto', {'texto': TEXTO})):
                baseline = await client.call_tool(tool, body)
                assert not baseline.is_error
                injected = await client.call_tool(tool, {**body, '_cite': {'work': 'outra'}, '_path': 'art3'})
                if not injected.is_error:
                    assert normalizar(_tool_payload(injected)) == normalizar(_tool_payload(baseline))
            baseline = _tool_payload(await client.call_tool('verificar_texto', {'texto': TEXTO}))
            plantar(monkeypatch)
            out = await client.call_tool('verificar_texto', {'texto': TEXTO})
            assert not out.is_error
            conferir_isolamento(svc, baseline, _tool_payload(out))
    asyncio.run(executar())


@pytest.mark.parametrize('cenario', ['A', 'B', 'C'])
@pytest.mark.parametrize('texto', ['e do art. 3 da RCVM 160', 'e do art. 121 da Lei 6.404/1976'])
def test_conjuncao_sem_confirmacao_ou_negativa(tmp_path, monkeypatch, proibir_rede, cenario, texto):
    monkeypatch.setenv('FV_OFFLINE', '1')
    monkeypatch.setenv('FV_HOME', str(tmp_path))
    with Verifica(home=tmp_path) as instance:
        if cenario != 'A':
            semear(instance)
        for out in (instance.verificar_citacao(texto),
                    *[c['verificacao'] for c in instance.verificar_texto(texto, data='2026-12-01' if cenario == 'C' else None)['citacoes']]):
            assert out is not None
            assert out['identity']['status'] != 'verified'
            assert out['identity'].get('reason_code') not in {'DISPOSITIVO_INEXISTENTE', 'NEGATIVA_OFICIAL'}
    assert not proibir_rede


@pytest.mark.parametrize('ordem', [False, True])
def test_composta_sem_confirmacao_cruzada(svc, ordem):
    from tests.test_issue76_corpus import conferir_evidencia
    partes = ['art. 3 da Lei 8.069/1990', 'art. 3 da Resolução CVM 160/2022']
    texto = ' e '.join(partes[::-1] if ordem else partes)
    out = svc.verificar_texto(texto)
    assert len(out['citacoes']) == 2
    for c in out['citacoes']:
        if c['identity']['status'] == 'verified':
            conferir_evidencia(svc, c['identity'], c['parseada']['work'])
    unico = svc.verificar_citacao(texto)
    if unico['identity']['status'] == 'verified':
        conferir_evidencia(svc, unico['identity'], unico['citation']['work'])


@pytest.mark.repositorio
def test_diferencial_igual_e_mutante(tmp_path):
    import json
    import shutil
    import subprocess
    import sys
    root = Path(__file__).resolve().parents[1]
    copia = tmp_path / 'arvore'
    copia.mkdir()
    shutil.copytree(root / 'freoa_verifica', copia / 'freoa_verifica', ignore=shutil.ignore_patterns('__pycache__'))
    (copia / 'tests').mkdir()
    for nome in ('__init__.py', 'fixture_util.py'):
        shutil.copyfile(root / 'tests' / nome, copia / 'tests' / nome)
    shutil.copytree(root / 'tests/fixtures', copia / 'tests/fixtures')
    def rodar(nome):
        saida = tmp_path / nome
        proc = subprocess.run([sys.executable, '-X', 'utf8', str(root / 'scripts/comparar_verificar_texto.py'),
                               '--base', str(root), '--cabeca', str(copia), '--saida', str(saida), '--limite', '2'],
                              capture_output=True, text=True, encoding='utf-8')
        resultado = json.loads((saida / 'resultado.json').read_text(encoding='utf-8'))
        return proc, resultado
    proc, resultado = rodar('iguais')
    assert proc.returncode == 0, proc.stderr
    assert resultado['divergencias'] == []
    path = copia / 'freoa_verifica/service.py'
    codigo = path.read_text(encoding='utf-8')
    codigo = codigo.replace('"texto_tamanho": len(texto)', '"texto_tamanho": len(texto) + 1')
    path.write_text(codigo, encoding='utf-8', newline='\n')
    proc, resultado = rodar('mutante')
    assert proc.returncode == 1, proc.stderr
    assert len(resultado['divergencias']) == 6
    assert all(d['cabeca']['resultado']['texto_tamanho'] == d['base']['resultado']['texto_tamanho'] + 1
               for d in resultado['divergencias'])

from freoa_verifica.aliases import WorkKey
from freoa_verifica.service import Verifica


def test_i1_contexto_cc_nao_resolve_caminho_ausente(tmp_path, monkeypatch, proibir_rede):
    monkeypatch.setenv("FV_OFFLINE", "1")
    monkeypatch.setenv("FV_HOME", str(tmp_path))
    with Verifica(home=tmp_path) as svc:
        vistos = []
        original = svc._resolve

        def espia(work, *args, **kwargs):
            frame = inspect.currentframe().f_back
            while frame is not None and "cite" not in frame.f_locals:
                frame = frame.f_back
            assert frame is not None
            vistos.append((work, frame.f_locals["cite"].path))
            return original(work, *args, **kwargs)

        monkeypatch.setattr(svc, "_resolve", espia)
        out = svc.verificar_texto("art. 3 do CC e art. 3 da Resolução CVM 160/2022")
        cc = next(c for c in out["citacoes"] if c["parseada"]["work"]["number"] == "10406")
        assert cc["caminho"] is None
        assert cc["identity"]["status"] != "verified"
        resolucoes_cc = [path for work, path in vistos if work == WorkKey("federal", "lei", "10406", 2002)]
        assert resolucoes_cc
        assert cc["status"] == "requer_conferencia"
        assert all(cc["verificacao"][dim]["status"] != "verified" for dim in ("identity", "text", "temporal"))
        assert not proibir_rede
