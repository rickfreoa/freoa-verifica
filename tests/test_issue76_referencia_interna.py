"""Issue #76: a referência interna (`_cite`, `_path`) de `verificar_citacao` sai da assinatura pública.

Só `verificar_texto` entrega a referência, ao método privado, que recusa referência que não seja a da própria entrada.
"""

from __future__ import annotations

import ast
import asyncio
import inspect
from pathlib import Path

import pytest

from freoa_verifica.citation import extract
from freoa_verifica.service import Verifica

SERVICE = Path(__file__).resolve().parents[1] / "freoa_verifica" / "service.py"
TEXTO_ECA = "art. 4 da Lei 8.069/1990"
TEXTO_RCVM = "art. 5º da Resolução CVM 160"


@pytest.fixture
def svc(tmp_path, monkeypatch):
    monkeypatch.setenv("FV_OFFLINE", "1")
    with Verifica(home=tmp_path) as s:
        yield s


def test_assinatura_publica_sem_referencia_interna():
    params = list(inspect.signature(Verifica.verificar_citacao).parameters)
    assert params == ["self", "citacao", "trecho", "data", "modo", "proposicao"]


@pytest.mark.parametrize("kw", [{"_cite": None}, {"_path": "x"}])
def test_chamada_publica_com_referencia_interna_levanta_typeerror(svc, kw):
    with pytest.raises(TypeError):
        svc.verificar_citacao(TEXTO_ECA, **kw)


def test_entrada_publica_mantem_obra_da_citacao_e_da_evidencia(svc):
    out = svc.verificar_citacao(TEXTO_ECA)
    assert out["identity"]["status"] != "verified"  # home vazio e offline: nunca confirma
    obra = out["citation"]["work"] if isinstance(out.get("citation"), dict) and "work" in out["citation"] else None
    for ev in out["identity"].get("evidence", []):
        assert "6404" not in str(ev) and "160" not in str(ev.get("work", ""))
    assert obra is None or "8069" in str(obra) or "8.069" in str(obra)


def test_metodo_privado_recusa_referencia_de_outra_obra(svc):
    outra = extract(TEXTO_RCVM)[0]
    antes = len(svc.conn.execute("select 1 from runs").fetchall()) if _tem_runs(svc) else None
    with pytest.raises(ValueError):
        svc._verificar_citacao_com_referencia(TEXTO_ECA, _path=outra.path, _cite=outra)
    with pytest.raises(ValueError):
        svc._verificar_citacao_com_referencia(outra.raw, _path="outro.caminho", _cite=outra)
    if antes is not None:
        assert len(svc.conn.execute("select 1 from runs").fetchall()) == antes


def _tem_runs(svc) -> bool:
    return bool(svc.conn.execute("select 1 from sqlite_master where name='runs'").fetchall())


def test_metodo_privado_aceita_referencia_da_propria_entrada(svc):
    cite = extract(TEXTO_ECA)[0]
    out = svc._verificar_citacao_com_referencia(cite.raw, _path=cite.path, _cite=cite)
    assert "identity" in out


def test_verificar_texto_mesmos_estados_sem_excecao(svc):
    r = svc.verificar_texto("Art. 14 do CC. Conforme o CC, aplica-se o art. 5.")
    assert isinstance(r["citacoes"], list)
    assert all("status" in c for c in r["citacoes"])


def test_texto_composto_cada_citacao_com_a_propria_obra(svc):
    r = svc.verificar_texto(f"{TEXTO_ECA}; {TEXTO_RCVM}.")
    assert len(r["citacoes"]) == 2
    for c in r["citacoes"]:
        assert c["status"] != "encontrada"  # home vazio: nada é confirmado
    brutas = [c.get("citacao") or c.get("raw") or str(c) for c in r["citacoes"]]
    assert any("8.069" in b or "8069" in b for b in brutas)
    assert any("160" in b for b in brutas)


def test_estrutural_so_verificar_texto_passa_referencia():
    arvore = ast.parse(SERVICE.read_text(encoding="utf-8"))
    chamadores = set()
    for fn in ast.walk(arvore):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for no in ast.walk(fn):
            if isinstance(no, ast.Call) and isinstance(no.func, ast.Attribute) \
                    and no.func.attr in {"_verificar_citacao_com_referencia", "verificar_citacao"} \
                    and any(k.arg in {"_cite", "_path"} for k in no.keywords):
                chamadores.add((fn.name, no.func.attr))
    assert {nome for nome, _ in chamadores} <= {"verificar_texto", "verificar_citacao"}
    assert ("verificar_texto", "_verificar_citacao_com_referencia") in chamadores
    assert not any(attr == "verificar_citacao" and nome == "verificar_texto" for nome, attr in chamadores)


def test_esquemas_mcp_e_rest_sem_parametros_internos(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    from freoa_verifica import mcp_server as ms
    from freoa_verifica.rest import create_app

    monkeypatch.setenv("FV_OFFLINE", "1")
    mcp = ms.create_mcp(home=str(tmp_path))

    async def run():
        return [t.input_schema for t in await mcp.list_tools()]

    try:
        esquemas = asyncio.run(run())
    finally:
        [v.close() for v in ms._servicos.values()]
    assert esquemas
    for esq in esquemas:
        assert "_cite" not in str(esq) and "_path" not in str(esq)
    openapi = create_app(home=str(tmp_path)).openapi()
    assert "_cite" not in str(openapi) and "_path" not in str(openapi)


def test_urn_lexml_pela_api_publica_igual_a_citacao_equivalente(svc):
    urn = "urn:lex:br:federal:lei:1990-07-13;8069!art4"
    por_urn = svc.verificar_citacao(urn)
    equivalente = svc.verificar_citacao("art. 4º da Lei nº 8.069, de 13 de julho de 1990")
    assert por_urn["identity"]["status"] != "verified"
    assert por_urn["identity"]["status"] == equivalente["identity"]["status"]
    assert por_urn["identity"]["reason_code"] == equivalente["identity"]["reason_code"]
