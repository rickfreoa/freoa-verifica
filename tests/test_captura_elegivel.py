"""Seleção de captura considera só recibo de tipo válido; dados sintéticos em tmp_path."""
from __future__ import annotations

import hashlib
import json
import sqlite3

import pytest

from freoa_verifica.service import Verifica
from tests.test_captura_canonica_fetched_at import (
    ANTIGA, DATA_ANTIGA, LEI_ANTIGA, POLITICAS, _indexar, _indexar_senado, _lei, _verificar,
)


@pytest.fixture(autouse=True)
def _ambiente(monkeypatch):
    monkeypatch.setenv("FV_OFFLINE", "1")
    monkeypatch.delenv("FV_READ_ONLY", raising=False)


def _selecionar_tipo(conn, campo):
    assert campo in {"fetched_at", "url", "sha256", "final_url"}
    trigger = conn.execute("SELECT sql FROM sqlite_master WHERE name='capture_no_update'").fetchone()[0]
    conn.execute("DROP TRIGGER capture_no_update")
    try:
        conn.execute(f"UPDATE capture SET {campo}=CAST({campo} AS BLOB)")
    finally:
        conn.execute(trigger)
        conn.commit()


def _arquivos(home):
    return {str(p.relative_to(home)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in home.rglob("*") if p.is_file()}


@pytest.mark.parametrize("politica", POLITICAS)
@pytest.mark.parametrize("fonte", ["planalto", "senado"])
@pytest.mark.parametrize("campo", ["fetched_at", "url", "sha256", "final_url"])
def test_obra_requer_recibo_elegivel(tmp_path, monkeypatch, politica, fonte, campo):
    with Verifica(home=tmp_path) as svc:
        if fonte == "planalto":
            _indexar(svc, "1º de janeiro", ANTIGA, "2000-01-01")
        else:
            _indexar_senado(svc, 1, ANTIGA)
        _selecionar_tipo(svc.conn, campo)
    with sqlite3.connect(tmp_path / "verifica.sqlite3") as conn:
        conn.execute("PRAGMA journal_mode=DELETE")
    antes = _arquivos(tmp_path)
    verificar, citacao = (_verificar, DATA_ANTIGA) if fonte == "planalto" else (_lei, LEI_ANTIGA)
    out = verificar(tmp_path, monkeypatch, politica, citacao)
    assert all(out[dim]["status"] != "verified" for dim in ("identity", "text", "temporal"))
    json.dumps(out)
    if politica == "somente_leitura":
        assert _arquivos(tmp_path) == antes


@pytest.mark.parametrize("campo", ["fetched_at", "url", "sha256", "final_url"])
@pytest.mark.parametrize("leitor", ["evidencia", "corte", "monotonia", "derivados", "cotejo", "carga", "recorte"])
def test_leitor_seleciona_recibo_elegivel(tmp_path, monkeypatch, campo, leitor):
    from freoa_verifica import carga, cotejo_relatorio, derivados, indice_federal
    from freoa_verifica.orcamento_planalto import Orcamento
    from freoa_verifica.store import repo

    with Verifica(home=tmp_path) as svc:
        rw = _indexar(svc, "1º de janeiro", ANTIGA, "2000-01-01")
        _selecionar_tipo(svc.conn, campo)
        if leitor == "evidencia":
            assert repo.get_capture(svc.conn, rw.capture_id) is None
            assert svc.obter_evidencia(rw.capture_id)["status"] != "ok"
        elif leitor == "corte":
            assert svc._acervo_ate_planalto() is None
        elif leitor == "recorte":
            assert svc._capacidade_e_recorte("planalto", {}) == ("nenhuma", {"capturas": 0, "capturado_em": None})
        elif leitor == "monotonia":
            assert repo.avaliar_monotonia(svc.conn, rw.work_id) == (set(), [], set())
        elif leitor == "derivados":
            assert derivados.reindexar_fts(svc.conn) == 0
            assert svc.conn.execute("SELECT COUNT(*) FROM fts_redaction").fetchone()[0] == 0
        elif leitor == "cotejo":
            assert cotejo_relatorio._principal(svc.conn, rw.work_id) is None
            assert cotejo_relatorio._itens(svc.conn, tmp_path, None) == []
        else:
            nucleo = tmp_path / "nucleo.json"
            nucleo.write_text(json.dumps([{"especie": "lei", "numero": 9999, "ano": 2000,
                                          "conferir": False, "rotulo": "9999"}]), encoding="utf-8")
            monkeypatch.setattr(indice_federal, "NUCLEO_TITULAR", nucleo)
            svc.conn.execute("INSERT INTO indice_federal(urn, especie, numero, ano, data, prioridade) "
                             "VALUES ('urn:lex:br:federal:lei:2000-01-01;9999', 'lei', '9999', 2000, "
                             "'2000-01-01', 0)")
            svc.conn.commit()
            vistos = []

            def conferir(conn, home, item, capture_id):
                vistos.append(capture_id)
                return "captura_nao_canonica"

            monkeypatch.setattr(carga, "_conferir", conferir)
            carga.carregar(svc, svc.conn, Orcamento(tmp_path / "orcamento.json"), "nucleo", limite=0)
            assert vistos == []


@pytest.mark.parametrize("pendente", [False, True])
def test_renovacao_seleciona_recibo_elegivel(tmp_path, monkeypatch, pendente):
    from freoa_verifica import revalidacao

    with Verifica(home=tmp_path) as svc:
        rw = _indexar(svc, "1º de janeiro", ANTIGA, "2000-01-01")
        _selecionar_tipo(svc.conn, "final_url")
        monkeypatch.setattr(svc, "_offline", lambda: False)
        monkeypatch.setattr(revalidacao, "obras_pendentes", lambda conn: [rw.work_id] if pendente else [])
        monkeypatch.setattr(svc, "_capture_work", lambda work: None)
        out = svc.renovar_acervo(dias=9999 if pendente else 0)
        assert out["candidatas"] == 0
        json.dumps(out)


def test_recorte_tribunal_seleciona_recibo_elegivel(tmp_path, monkeypatch):
    from freoa_verifica.store import repo

    with Verifica(home=tmp_path) as svc:
        rw = _indexar(svc, "1º de janeiro", ANTIGA, "2000-01-01")
        did = repo.upsert_decision(svc.conn, court="STJ", kind="acordao", class_="REsp", number="9999",
                                   official_id="teste-9999", judgment_date="2000-01-01", identity_status="confirmed")
        svc.conn.execute("INSERT INTO decision_document(id, decision_id, capture_id, kind, text, sha256, nivel_prova) "
                         "VALUES ('DOC-TESTE', ?, ?, 'ementa', 'Texto sintético', ?, 'ementa_capturada')",
                         (did, rw.capture_id, hashlib.sha256("Texto sintético".encode()).hexdigest()))
        svc.conn.commit()
        assert svc._acervo_do_tribunal("stj")["capturado_em"] is not None
        _selecionar_tipo(svc.conn, "fetched_at")
        assert svc._acervo_do_tribunal("stj")["capturado_em"] is None
        from freoa_verifica.citation import DecisionKey

        status, evidence, _ = svc._decision_evidence_rows(DecisionKey("STJ", "REsp", "9999"))
        assert status == "indisponivel" and evidence is None


def test_fila_conector_considera_recibo_elegivel(tmp_path, monkeypatch):
    from freoa_verifica.store import repo
    from freoa_verifica.transport import Response
    from tests.test_stj_portal_0106 import _com_estado, _montar
    from tests import stj_portal_helper as ph

    p = _montar(monkeypatch, tmp_path)
    conn = _com_estado(p)
    conn.row_factory = sqlite3.Row
    try:
        p.conector.sync(orgaos=[ph.CONJUNTO], precedentes=False)
        payload = conn.execute("SELECT payload_json FROM sync_state WHERE fonte='stj_resource' "
                               "AND json_extract(payload_json,'$.mes')='202607' LIMIT 1").fetchone()
        info = json.loads(payload[0])
        body = p.conector._bytes_ok(info["sha256"])
        assert body
        url = info["url"]
        conn.execute("INSERT OR IGNORE INTO source(id, authority, profile, hosts_json) "
                     "VALUES ('stj', 'STJ', 'stj', '[]')")
        repo.save_capture(conn, Response(url, url, 200, {"content-type": "application/json"}, body,
                                         info["sha256"], ANTIGA, [], "application/json"), "stj", home=tmp_path)
        _selecionar_tipo(conn, "final_url")
        monkeypatch.setattr(p.conector, "_visivel", lambda info: False)
        p.pedidos.clear()
        p.conector.sync(orgaos=[ph.CONJUNTO], precedentes=False)
        assert url in p.conteudos()
    finally:
        conn.close()


def test_reprocessamento_considera_recibo_elegivel(tmp_path):
    with Verifica(home=tmp_path) as svc:
        _indexar(svc, "1º de janeiro", ANTIGA, "2000-01-01")
        _selecionar_tipo(svc.conn, "fetched_at")
        out = svc.reprocessar_capturas()
        assert out["reprocessados"] == 0
        assert out["falhas"] == []


@pytest.mark.parametrize("campo", ["fetched_at", "url", "sha256", "final_url"])
def test_situacao_seleciona_recibo_elegivel(tmp_path, campo):
    from freoa_verifica import situacao
    from tests.test_c2_situacao import _art, _CvmFake, _indexar_cvm, _PAGINA

    with Verifica(home=tmp_path) as svc:
        rw, cand, path = _indexar_cvm(svc)
        pagina = _PAGINA.format(titulo="Resolução CVM 80", extra="")
        ws = situacao.registrar_cvm(svc.conn, svc.home, _CvmFake(pagina.encode()), cand, rw)
        assert situacao.carregar(svc.conn, rw, svc.home).situacao == "vigente_declarada"
        trigger = svc.conn.execute("SELECT sql FROM sqlite_master WHERE name='capture_no_update'").fetchone()[0]
        svc.conn.execute("DROP TRIGGER capture_no_update")
        try:
            svc.conn.execute(f"UPDATE capture SET {campo}=CAST({campo} AS BLOB) WHERE id=?", (ws.captura_id,))
        finally:
            svc.conn.execute(trigger)
            svc.conn.commit()
        assert situacao.carregar(svc.conn, rw, svc.home).situacao == "ilegivel"
        assert situacao._recibo_da_captura(svc.conn, ws, rw) is None
        out = svc.verificar_citacao(f"Resolução CVM 80/2022, {_art(path)}")
        json.dumps(out)
        assert out["temporal"]["status"] == "unknown"
        assert all(e.get("capture_id") != ws.captura_id for e in out["temporal"]["evidence"])


@pytest.mark.parametrize("campo", ["fetched_at", "url", "sha256", "final_url"])
def test_cobertura_seleciona_recibo_elegivel(tmp_path, campo):
    from freoa_verifica.snapshot import _cobertura

    with Verifica(home=tmp_path) as svc:
        _indexar(svc, "1º de janeiro", ANTIGA, "2000-01-01")
        assert _cobertura(svc.conn)["planalto"]["capturas"] == 1
        _selecionar_tipo(svc.conn, campo)
        assert _cobertura(svc.conn) == {}
        json.dumps(_cobertura(svc.conn))


@pytest.mark.parametrize("campo", ["fetched_at", "url", "sha256", "final_url"])
def test_exportacao_requer_recibos_elegiveis(tmp_path, campo):
    from freoa_verifica.snapshot import export_snapshot

    home, destino = tmp_path / "home", tmp_path / "snapshot"
    with Verifica(home=home) as svc:
        _indexar(svc, "1º de janeiro", ANTIGA, "2000-01-01")
        _selecionar_tipo(svc.conn, campo)
        out = export_snapshot(svc.conn, home, destino)
        assert out == {"status": "erro", "motivo": "snapshot_recibo_tipo_invalido"}
        json.dumps(out)
        assert not destino.exists()


@pytest.mark.parametrize("campo", ["fetched_at", "url", "sha256", "final_url"])
def test_envelhecimento_seleciona_recibo_elegivel(tmp_path, campo):
    from datetime import date

    from freoa_verifica.acervo import envelhecimento

    with Verifica(home=tmp_path) as svc:
        _indexar(svc, "1º de janeiro", "2026-12-29T00:00:00+00:00", "2000-01-01")
        assert envelhecimento(svc.conn, hoje=date(2026, 12, 30)) is None
        _selecionar_tipo(svc.conn, campo)
        assert envelhecimento(svc.conn, hoje=date(2026, 12, 30)) is None
        _indexar(svc, "1º de janeiro", ANTIGA, "2000-01-01")
        out = envelhecimento(svc.conn, hoje=date(2026, 12, 30))
        assert out is not None
        assert (out["obras"], out["de"], out["captura_mais_antiga"]) == (1, 1, "2026-01-01")
        json.dumps(out)
