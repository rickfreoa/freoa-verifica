"""Seleção de captura considera só recibos de tipo válido; dados sintéticos."""
from __future__ import annotations

import hashlib
import json
import sqlite3

import pytest

from freoa_verifica.parsers.planalto import parse_planalto
from freoa_verifica.service import Verifica
from tests.test_0091_cf_entrega import KEY

URL = "https://example.invalid/l9999.htm"
ANTIGA, NOVA = "2026-01-01T00:00:00+00:00", "2026-02-01T00:00:00+00:00"
DATA_ANTIGA = "art. 1º da Lei nº 9.999, de 1 de janeiro de 2000"
DATA_NOVA = "art. 1º da Lei nº 9.999, de 2 de fevereiro de 2000"
TRECHO = "Fica instituido o teste sintetico."
POLITICAS = ["sem_conteudo", "completo", "somente_leitura"]


@pytest.fixture(autouse=True)
def _ambiente(monkeypatch):
    monkeypatch.setenv("FV_OFFLINE", "1")
    monkeypatch.delenv("FV_READ_ONLY", raising=False)


def _html(dia: str) -> bytes:
    return (f"<html><head><title>Lei 9.999</title></head><body><p>LEI Nº 9.999, DE {dia.upper()} DE 2000</p>"
            f'<p>Dispõe sobre testes.</p><font face="Arial"><p>Art. 1º {TRECHO}</p></font></body></html>').encode()


def _indexar(svc, dia: str, fetched_at, work_date: str):
    html = _html(dia)
    doc = parse_planalto(html, base_url=URL)
    return svc.indexar_obra(source_id="planalto", work_key=KEY, document=doc, body=html, url=URL,
                            label="Lei 9.999/2000", fetched_at=fetched_at, work_date=work_date,
                            content_type="text/html; charset=utf-8")


def _duas_capturas(home) -> dict[str, str]:
    """Grava a antiga e a nova pelo escritor normal; devolve {fetched_at: id}."""
    with Verifica(home=home) as svc:
        _indexar(svc, "1º de janeiro", ANTIGA, "2000-01-01")
        _indexar(svc, "2 de fevereiro", NOVA, "2000-02-02")
        return {r["fetched_at"]: r["id"] for r in svc.conn.execute("SELECT id, fetched_at FROM capture")}


def _legado_em_blob(home) -> None:
    """Prepara recibos sintéticos para seleção por tipo."""
    with Verifica(home=home) as svc:
        gatilho = svc.conn.execute("SELECT sql FROM sqlite_master WHERE name='capture_no_update'").fetchone()[0]
        svc.conn.execute("DROP TRIGGER capture_no_update")
        try:
            svc.conn.execute("UPDATE capture SET fetched_at=CAST(fetched_at AS BLOB) WHERE fetched_at=?", (ANTIGA,))
        finally:  # o gatilho volta mesmo se o UPDATE falhar
            svc.conn.execute(gatilho)
            svc.conn.commit()
        tipos = {r["t"] for r in svc.conn.execute("SELECT typeof(fetched_at) t FROM capture")}
        assert tipos == {"blob", "text"}


def _verificar(home, monkeypatch, politica: str, citacao: str) -> dict:
    if politica == "somente_leitura":
        monkeypatch.setenv("FV_READ_ONLY", "1")
    else:
        monkeypatch.delenv("FV_READ_ONLY", raising=False)
    with Verifica(home=home, registro=None if politica == "somente_leitura" else politica) as svc:
        out = svc.verificar_citacao(citacao, trecho=TRECHO)
    json.dumps(out)
    return out


def _capturas_citadas(out: dict) -> set[str]:
    return {e["capture_id"] for dim in ("identity", "text", "temporal") for e in out[dim].get("evidence", [])}


def _tipos_das_evidencias(out: dict) -> set[type]:
    return {type(e["fetched_at"]) for dim in ("identity", "text", "temporal") for e in out[dim].get("evidence", [])}



@pytest.mark.parametrize("politica", POLITICAS)
def test_controle_recibos_em_texto_a_mais_nova_e_canonica(tmp_path, monkeypatch, politica):
    ids = _duas_capturas(tmp_path)
    antiga = _verificar(tmp_path, monkeypatch, politica, DATA_ANTIGA)
    assert antiga["identity"]["status"] == "not_found" and antiga["identity"]["reason_code"] == "IDENTIDADE_DIVERGENTE"
    assert antiga["text"]["status"] != "verified" and not _capturas_citadas(antiga)
    nova = _verificar(tmp_path, monkeypatch, politica, DATA_NOVA)
    assert nova["identity"]["status"] == "verified" and nova["text"]["status"] == "verified"
    assert _capturas_citadas(nova) == {ids[NOVA]}



@pytest.mark.parametrize("politica", POLITICAS)
def test_save_capture_exige_recibo_de_tipo_valido(tmp_path, monkeypatch, politica):
    with Verifica(home=tmp_path) as svc:
        nova = _indexar(svc, "2 de fevereiro", NOVA, "2000-02-02")
        with pytest.raises(ValueError, match="RECIBO_TIPO_INVALIDO:fetched_at"):
            _indexar(svc, "1º de janeiro", ANTIGA.encode(), "2000-01-01")
        linhas = svc.conn.execute("SELECT id, typeof(fetched_at) t FROM capture").fetchall()
        assert [(r["id"], r["t"]) for r in linhas] == [(nova.capture_id, "text")]
    antiga = _verificar(tmp_path, monkeypatch, politica, DATA_ANTIGA)
    assert antiga["identity"]["status"] != "verified" and antiga["text"]["status"] != "verified"
    assert not _capturas_citadas(antiga)
    atual = _verificar(tmp_path, monkeypatch, politica, DATA_NOVA)
    assert atual["text"]["status"] == "verified" and _capturas_citadas(atual) == {nova.capture_id}





class _VerificacaoLegada(AssertionError):
    """Falha da verificação aferida após a contagem de registros."""


def _sem_bytes(out: dict) -> None:
    assert "b'" not in json.dumps(out) and bytes not in _tipos_das_evidencias(out)


def _data_antiga_nao_confirma(out: dict) -> None:
    _sem_bytes(out)
    assert all(out[dim]["status"] != "verified" for dim in ("identity", "text", "temporal"))
    assert "b'" not in json.dumps(out)


@pytest.mark.parametrize("politica", POLITICAS)
def test_selecao_elegivel_por_politica(tmp_path, monkeypatch, politica):
    _duas_capturas(tmp_path)
    _legado_em_blob(tmp_path)
    _data_antiga_nao_confirma(_verificar(tmp_path, monkeypatch, politica, DATA_ANTIGA))


def test_corte_considera_recibo_elegivel(tmp_path):
    _duas_capturas(tmp_path)
    _legado_em_blob(tmp_path)
    with Verifica(home=tmp_path) as svc:
        assert "b'" not in str(svc._acervo_ate_planalto())


def test_selecao_elegivel_somente_leitura(tmp_path, monkeypatch):
    _duas_capturas(tmp_path)
    _legado_em_blob(tmp_path)
    antes = sqlite3.connect(tmp_path / "verifica.sqlite3").execute("SELECT COUNT(*) FROM run").fetchone()[0]
    erro = None
    try:
        _data_antiga_nao_confirma(_verificar(tmp_path, monkeypatch, "somente_leitura", DATA_ANTIGA))
    except Exception as exc:
        erro = exc
    depois = sqlite3.connect(tmp_path / "verifica.sqlite3").execute("SELECT COUNT(*) FROM run").fetchone()[0]
    assert depois == antes
    if erro is not None:
        raise _VerificacaoLegada(str(erro)) from erro



LEI_ANTIGA = "Lei nº 9.999, de 1 de janeiro de 2000"
LEI_NOVA = "Lei nº 9.999, de 2 de janeiro de 2000"


def _indexar_senado(svc, dia: int, fetched_at: str):
    from freoa_verifica.connectors.senado import SenadoConnector
    from freoa_verifica.transport import Response
    url = "https://legis.senado.leg.br/dadosabertos/legislacao/9999"
    corpo = json.dumps({"documento": [{"identificacao": {
        "numero": "9999", "tipo": "LEI", "dataassinatura": f"0{dia}/01/2000"}}]}).encode()
    resp = Response(url, url, 200, {}, corpo, hashlib.sha256(corpo).hexdigest(), fetched_at, [], "application/json")
    return svc.indexar_obra(source_id="senado", work_key=KEY, document=SenadoConnector().parse(resp), body=corpo,
                            resposta=resp)


def _duas_do_senado(home) -> dict[str, str]:
    with Verifica(home=home) as svc:
        _indexar_senado(svc, 1, ANTIGA)
        _indexar_senado(svc, 2, NOVA)
        return {r["fetched_at"]: r["id"] for r in svc.conn.execute("SELECT id, fetched_at FROM capture")}


def _lei(home, monkeypatch, politica: str, citacao: str) -> dict:
    if politica == "somente_leitura":
        monkeypatch.setenv("FV_READ_ONLY", "1")
    else:
        monkeypatch.delenv("FV_READ_ONLY", raising=False)
    with Verifica(home=home, registro=None if politica == "somente_leitura" else politica) as svc:
        out = svc.verificar_citacao(citacao)
    json.dumps(out)
    return out


@pytest.mark.parametrize("politica", POLITICAS)
def test_senado_controle_recibos_em_texto(tmp_path, monkeypatch, politica):
    ids = _duas_do_senado(tmp_path)
    antiga = _lei(tmp_path, monkeypatch, politica, LEI_ANTIGA)
    assert antiga["identity"]["status"] == "not_found" and antiga["identity"]["reason_code"] == "IDENTIDADE_DIVERGENTE"
    nova = _lei(tmp_path, monkeypatch, politica, LEI_NOVA)
    assert nova["identity"]["status"] == "verified" and _capturas_citadas(nova) == {ids[NOVA]}


@pytest.mark.parametrize("politica", POLITICAS)
def test_senado_selecao_elegivel_por_politica(tmp_path, monkeypatch, politica):
    """A seleção do Senado obedece ao mesmo predicado de elegibilidade."""
    _duas_do_senado(tmp_path)
    _legado_em_blob(tmp_path)
    _data_antiga_nao_confirma(_lei(tmp_path, monkeypatch, politica, LEI_ANTIGA))
