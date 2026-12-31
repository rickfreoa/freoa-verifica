"""Seleção de captura por tipo de recibo, com dados sintéticos em tmp_path."""
from __future__ import annotations

import hashlib
import json
import sqlite3

import pytest

from freoa_verifica.connectors.base import Candidate, Unavailable
from freoa_verifica.connectors.stj import StjConnector
from freoa_verifica.connectors.stj_portal import ROBOTS_VETA_API
from freoa_verifica.service import Verifica
from freoa_verifica.store import repo
from freoa_verifica.transport import Response
from tests.test_captura_canonica_fetched_at import ANTIGA
from tests.test_captura_elegivel import _selecionar_tipo


@pytest.mark.parametrize("campo", [None, "fetched_at", "url", "sha256", "final_url"])
@pytest.mark.parametrize("cache", [False, True])
def test_conector_seleciona_recibo_de_tipo_valido(tmp_path, monkeypatch, campo, cache):
    monkeypatch.setenv("FV_OFFLINE", "1")
    monkeypatch.delenv("FV_READ_ONLY", raising=False)
    corpo = b'[{"id":"sintetico","ementa":"Texto sintetico"}]'
    sha = hashlib.sha256(corpo).hexdigest()
    url = "https://dadosabertos.web.stj.jus.br/dataset/sintetico.json"
    resposta = Response(url, url, 200, {"content-type": "application/json"}, corpo,
                        sha, ANTIGA, [], "application/json")
    with Verifica(home=tmp_path) as svc:
        svc.conn.execute("INSERT OR IGNORE INTO source(id,authority,profile,hosts_json) "
                         "VALUES ('stj','STJ','stj','[]')")
        repo.save_capture(svc.conn, resposta, "stj", home=tmp_path)
        svc.conn.commit()
        if campo:
            _selecionar_tipo(svc.conn, campo)
    conector = StjConnector(tmp_path / "stj.sqlite")
    conector.resource_dir.mkdir(exist_ok=True)
    (conector.resource_dir / f"{sha}.json").write_bytes(corpo)
    if cache:
        conector._last_resource = resposta
    candidato = Candidate(source_id="stj", key="sintetico", title="Sintético", metadata={
        "_resource_sha256": sha, "_resource_url": url, "_resource_fetched_at": ANTIGA,
    })
    if campo:
        with pytest.raises(Unavailable, match=f"{ROBOTS_VETA_API}|stj_proveniencia_indisponivel"):
            conector.fetch(candidato)
    else:
        assert conector.fetch(candidato) == resposta
    with sqlite3.connect(conector.db_path) as conn:
        conn.execute("CREATE TABLE fts_stj(payload TEXT)")
        conn.execute("INSERT INTO fts_stj VALUES (?)", (json.dumps(candidato.metadata),))
    with conector._ler_indice() as (conn, filtro):
        assert conn.execute(f"SELECT COUNT(*) FROM fts_stj WHERE {filtro}").fetchone()[0] == (0 if campo else 1)


@pytest.mark.parametrize("campo", [None, "fetched_at", "url", "sha256", "final_url"])
def test_indice_seleciona_recibo_alternativo_de_tipo_valido(tmp_path, monkeypatch, campo):
    monkeypatch.setenv("FV_OFFLINE", "1")
    monkeypatch.delenv("FV_READ_ONLY", raising=False)
    corpo = b'[{"id":"sintetico"}]'
    sha = hashlib.sha256(corpo).hexdigest()
    url = "https://dadosabertos.web.stj.jus.br/dataset/sintetico.json"
    with Verifica(home=tmp_path) as svc:
        svc.conn.execute("INSERT OR IGNORE INTO source(id,authority,profile,hosts_json) "
                         "VALUES ('stj','STJ','stj','[]')")
        repo.save_capture(svc.conn, Response(url, url, 200, {}, corpo, sha, ANTIGA, [], "application/json"),
                          "stj", home=tmp_path)
        if campo:
            _selecionar_tipo(svc.conn, campo)
        outra = "https://dadosabertos.web.stj.jus.br/api/sintetico"
        repo.save_capture(svc.conn, Response(outra, outra, 200, {}, corpo, sha, ANTIGA, [], "application/json"),
                          "stj", home=tmp_path)
        svc.conn.commit()
    conector = StjConnector(tmp_path / "stj.sqlite")
    conector.resource_dir.mkdir(exist_ok=True)
    (conector.resource_dir / f"{sha}.json").write_bytes(corpo)
    with sqlite3.connect(conector.db_path) as conn:
        conn.execute("CREATE TABLE fts_stj(payload TEXT)")
        conn.execute("INSERT INTO fts_stj VALUES (?)", (json.dumps({
            "_resource_sha256": sha, "_resource_url": url, "_resource_fetched_at": ANTIGA,
        }),))
    with conector._ler_indice() as (conn, filtro):
        assert conn.execute(f"SELECT COUNT(*) FROM fts_stj WHERE {filtro}").fetchone()[0] == (0 if campo else 1)
    if campo:
        with pytest.raises(Unavailable, match=ROBOTS_VETA_API):
            conector._conferir_obtencao(sha, ANTIGA, url)
    else:
        conector._conferir_obtencao(sha, ANTIGA, url)
    candidato = Candidate(source_id="stj", key="sintetico", title="Sintético", metadata={
        "_resource_sha256": sha, "_resource_url": url, "_resource_fetched_at": ANTIGA,
    })
    if campo:
        with pytest.raises(Unavailable, match=f"{ROBOTS_VETA_API}|stj_proveniencia_indisponivel"):
            conector.fetch(candidato)
    else:
        assert conector.fetch(candidato).sha256 == sha


@pytest.mark.parametrize("campo", [None, "url", "final_url", "sha256", "fetched_at"])
@pytest.mark.parametrize("alternativo", [False, True])
def test_proveniencia_considera_todos_os_recibos(tmp_path, monkeypatch, campo, alternativo):
    monkeypatch.setenv("FV_OFFLINE", "1")
    monkeypatch.delenv("FV_READ_ONLY", raising=False)
    corpo = b'[{"id":"sintetico"}]'
    sha = hashlib.sha256(corpo).hexdigest()
    url = "https://dadosabertos.web.stj.jus.br/dataset/sintetico.json"
    origem = "https://dadosabertos.web.stj.jus.br/api/sintetico"
    with Verifica(home=tmp_path) as svc:
        svc.conn.execute("INSERT OR IGNORE INTO source(id,authority,profile,hosts_json) "
                         "VALUES ('stj','STJ','stj','[]')")
        cid = repo.save_capture(svc.conn, Response(origem, origem, 200, {}, corpo, sha, ANTIGA, [],
                                                  "application/json"), "stj", home=tmp_path)
        svc.conn.execute("INSERT OR IGNORE INTO capture_marca(capture_id,marca) VALUES (?,?)",
                         (cid, ROBOTS_VETA_API))
        did = repo.upsert_decision(svc.conn, court="STJ", kind="acordao", class_="REsp", number="1234567",
                                   official_id="sintetico", identity_status="confirmed")
        svc.conn.execute("INSERT INTO decision_document(id,decision_id,capture_id,kind,text) "
                         "VALUES ('sintetico',?,?,'ementa','sintetico')", (did, cid))
        svc.conn.commit()
        if campo:
            _selecionar_tipo(svc.conn, campo)
        assert svc._decisao_vetada(did)
        assert repo.decisions_by_number(svc.conn, "STJ", "1234567") == []
        if alternativo:
            repo.save_capture(svc.conn, Response(url, url, 200, {}, corpo, sha, ANTIGA, [], "application/json"),
                              "stj", home=tmp_path)
            svc.conn.commit()
    conector = StjConnector(tmp_path / "stj.sqlite")
    conector.resource_dir.mkdir(exist_ok=True)
    (conector.resource_dir / f"{sha}.json").write_bytes(corpo)
    meta = {"_resource_sha256": sha, "_resource_url": url, "_resource_fetched_at": ANTIGA,
            "id": "sintetico", "siglaClasse": "REsp", "numeroProcesso": "1234567"}
    candidato = Candidate(source_id="stj", key="sintetico", title="Sintético", metadata=meta)
    with sqlite3.connect(conector.db_path) as conn:
        conn.execute("CREATE TABLE fts_stj(payload TEXT)")
        conn.execute("INSERT INTO fts_stj VALUES (?)", (json.dumps(meta),))
    with conector._ler_indice() as (conn, filtro):
        assert conn.execute(f"SELECT COUNT(*) FROM fts_stj WHERE {filtro}").fetchone()[0] == int(alternativo)
    from freoa_verifica.citation import DecisionKey
    with Verifica(home=tmp_path) as svc:
        monkeypatch.setattr(svc, "_get", lambda fonte: conector)
        assert svc._colide_no_indice(DecisionKey("STJ", "REsp", "1234567"), "2020-01-02", []) == (not alternativo)
    if alternativo:
        assert conector.fetch(candidato).sha256 == sha
    else:
        with pytest.raises(Unavailable, match=f"{ROBOTS_VETA_API}|stj_proveniencia_indisponivel"):
            conector.fetch(candidato)


@pytest.mark.parametrize("campo", ["url", "final_url", "sha256", "fetched_at"])
def test_corte_interno_seleciona_recibo_valido(tmp_path, monkeypatch, campo):
    from freoa_verifica.verify import populate_from_parsed
    from freoa_verifica.parsers.planalto import parse_planalto
    from tests.test_captura_canonica_fetched_at import KEY, URL, _html, _indexar

    monkeypatch.setenv("FV_OFFLINE", "1")
    with Verifica(home=tmp_path) as svc:
        _indexar(svc, "1º de janeiro", "2026-03-01T00:00:00+00:00", "2000-01-01")
        _selecionar_tipo(svc.conn, campo)
        body = _html("1º de janeiro")
        rw = populate_from_parsed(svc.conn, source_id="planalto", work_key=KEY,
                                  document=parse_planalto(body, base_url=URL), body=body, url=URL,
                                  fetched_at=ANTIGA, work_date="2000-01-01", home=tmp_path,
                                  content_type="text/html; charset=utf-8")
        assert rw.acervo_ate == "2026-01-01"


@pytest.mark.parametrize("campo", ["url", "final_url"])
def test_marca_temporaria_considera_tipo_do_recibo(tmp_path, monkeypatch, campo):
    from tests.test_captura_canonica_fetched_at import _indexar

    monkeypatch.setenv("FV_OFFLINE", "1")
    with Verifica(home=tmp_path) as svc:
        rw = _indexar(svc, "1º de janeiro", ANTIGA, "2000-01-01")
        _selecionar_tipo(svc.conn, campo)
        svc.conn.execute("DROP TABLE capture_marca")
        repo.marcas_em_memoria(svc.conn)
        assert svc.conn.execute("SELECT 1 FROM capture_marca WHERE capture_id=?", (rw.capture_id,)).fetchone()


@pytest.mark.parametrize("campo", [None, "url", "final_url", "sha256", "fetched_at"])
@pytest.mark.parametrize("politica", ["sem_conteudo", "completo", "somente_leitura"])
def test_julgados_consideram_recibo_valido(tmp_path, monkeypatch, campo, politica):
    from types import SimpleNamespace
    from freoa_verifica.citation import DecisionKey

    monkeypatch.setenv("FV_OFFLINE", "1")
    monkeypatch.delenv("FV_READ_ONLY", raising=False)
    with Verifica(home=tmp_path) as svc:
        svc.conn.execute("INSERT OR IGNORE INTO source(id,authority,profile,hosts_json) VALUES ('stj','STJ','stj','[]')")
        body = b'[{"id":"sintetico","ementa":"Texto sintetico"}]'
        url = "https://dadosabertos.web.stj.jus.br/dataset/sintetico.json"
        cid = repo.save_capture(svc.conn, Response(url, url, 200, {}, body, hashlib.sha256(body).hexdigest(),
                                                  ANTIGA, [], "application/json"), "stj", home=tmp_path)
        rw = SimpleNamespace(capture_id=cid, url=url)
        for n, data in enumerate(["2020-01-02", None]):
            did = repo.upsert_decision(svc.conn, court="STJ", kind="acordao", class_="REsp", number="1234567",
                                       official_id=f"sintetico-{n}", judgment_date=data, identity_status="confirmed")
            svc.conn.execute("INSERT INTO decision_document(id,decision_id,capture_id,kind,text,sha256,nivel_prova) "
                             "VALUES (?,?,?,'ementa','Texto sintético',?,'ementa_capturada')",
                             (f"doc-{n}", did, rw.capture_id, hashlib.sha256("Texto sintético".encode()).hexdigest()))
        svc.conn.commit()
        key = DecisionKey("STJ", "REsp", "1234567")
        assert svc._decision_evidence_rows(key, "2020-01-02")[0] == "unknown"
        if campo:
            _selecionar_tipo(svc.conn, campo)
        rows = svc.conn.execute("SELECT * FROM decision ORDER BY official_id").fetchall()
        assert len(svc._excedentes_unicidade(DecisionKey("STJ", "REsp", "1234567"), rows[:1])) == 1
        assert svc._decision_evidence_rows(key, "2020-01-02")[0] == "unknown"
        locais = svc._julgados_locais(rows)
        assert len(locais) == 2
        assert all(r["url"] is None for r in locais) if campo else all(r["url"] for r in locais)
        resposta = SimpleNamespace(final_url="https://example.invalid/atual")
        assert svc._url_do_recibo(rw.capture_id, resposta) == (resposta.final_url if campo else rw.url)
    if politica == "somente_leitura":
        monkeypatch.setenv("FV_READ_ONLY", "1")
    with Verifica(home=tmp_path, registro=None if politica == "somente_leitura" else politica) as svc:
        out = svc.verificar_citacao("REsp 1234567/SP, do STJ, j. 02/01/2020.")
        if campo:
            assert out["identity"]["status"] != "verified"
        json.dumps(out)
        texto = svc.verificar_texto("REsp 1234567/SP, do STJ, j. 02/01/2020.")
        json.dumps(texto)
        if campo:
            def conferir(valor):
                if isinstance(valor, dict):
                    if isinstance(valor.get("identity"), dict):
                        assert valor["identity"]["status"] != "verified"
                    for filho in valor.values():
                        conferir(filho)
                elif isinstance(valor, list):
                    for filho in valor:
                        conferir(filho)
            conferir(texto)


@pytest.mark.parametrize("campo", ["url", "final_url", "sha256", "fetched_at"])
def test_restricoes_preservam_capturas(tmp_path, monkeypatch, campo):
    from freoa_verifica import bateria, derivados, snapshot_recorte
    from tests.test_captura_canonica_fetched_at import _indexar

    monkeypatch.setenv("FV_OFFLINE", "1")
    with Verifica(home=tmp_path) as svc:
        rw = _indexar(svc, "1º de janeiro", ANTIGA, "2000-01-01")
        assert derivados.compativel(svc.conn)
        did = repo.upsert_decision(svc.conn, court="STJ", kind="acordao", class_="REsp", number="1",
                                   official_id="sintetico", identity_status="confirmed")
        svc.conn.execute("INSERT INTO decision_document(id,decision_id,capture_id,kind,text) "
                         "VALUES ('sintetico',?,?,'ementa','sintetico')", (did, rw.capture_id))
        svc.conn.commit()
        assert derivados.compativel(svc.conn)
        _selecionar_tipo(svc.conn, campo)
        filtros = snapshot_recorte.filtros(svc.conn)
        assert svc.conn.execute(f"SELECT COUNT(*) FROM capture WHERE {filtros['capture']}").fetchone()[0] == 1
        assert bateria._blobs(svc.conn, tmp_path)["verificados"] == 1
        assert bateria.coletar(svc.conn)["defeitos"]["decisoes_sem_captura"]["n"] == 0
        trigger = svc.conn.execute("SELECT sql FROM sqlite_master WHERE name='capture_no_update'").fetchone()[0]
        svc.conn.execute("DROP TRIGGER capture_no_update")
        svc.conn.execute("UPDATE capture SET codificacao=NULL, origem_da_codificacao=NULL")
        svc.conn.execute(trigger)
        svc.conn.execute("UPDATE parsed_document SET interpretacao_codificacao=NULL, interpretacao_origem=NULL")
        svc.conn.commit()
        assert not derivados.compativel(svc.conn)
        with pytest.raises(Unavailable):
            repo.persist_parsed_document(svc.conn, capture_id=rw.capture_id, document=rw.document, work_id=rw.work_id)
        monkeypatch.setattr(Verifica, "reprocessar_capturas", lambda self: {
            "falhas": [], "reprocessados": 0, "divergentes": [], "por_fonte": {}})
        with pytest.raises(RuntimeError, match="nenhuma_captura_reprocessada"):
            derivados.reprocessar_pasta(tmp_path)


@pytest.mark.parametrize("campo", ["url", "final_url", "sha256", "fetched_at"])
def test_conferencia_camara_considera_tipos(tmp_path, monkeypatch, campo):
    from freoa_verifica.connectors.camara_descoberta import validar_acervo
    from freoa_verifica.verify import SourceUnavailable

    monkeypatch.setenv("FV_OFFLINE", "1")
    with Verifica(home=tmp_path) as svc:
        svc.conn.execute("INSERT OR IGNORE INTO source(id,authority,profile,hosts_json) "
                         "VALUES ('camara_legin','federal','camara_legin','[]')")
        url = "https://www2.camara.leg.br/legin/sintetico.html"
        body = b"<html>sintetico</html>"
        sha = hashlib.sha256(body).hexdigest()
        cid = repo.save_capture(svc.conn, Response(url, url, 200, {}, body, sha, ANTIGA, [], "text/html"),
                                "camara_legin", home=tmp_path)
        svc.conn.commit()
        _selecionar_tipo(svc.conn, campo)
        with pytest.raises(Unavailable):
            validar_acervo(svc.conn, tmp_path)
        with pytest.raises((Unavailable, SourceUnavailable)):
            svc._resposta_camara(url, sha, capture_id=cid)



@pytest.mark.parametrize("leitor", ["busca", "obra_item", "revalidacao", "cobertura", "situacao", "manifesto"])
def test_leitores_consideram_recibo_valido(tmp_path, monkeypatch, leitor):
    from freoa_verifica import revalidacao, situacao, snapshot
    from freoa_verifica.assistida.indicacao import cobertura
    from tests.test_captura_canonica_fetched_at import _indexar

    monkeypatch.setenv("FV_OFFLINE", "1")
    with Verifica(home=tmp_path) as svc:
        rw = _indexar(svc, "1º de janeiro", ANTIGA, "2000-01-01")
        row = repo.search_redactions(svc.conn, "sintetico", source_id="planalto")[0]
        svc.conn.execute("INSERT INTO work_status(work_id,situacao,captura_id,lido_em) VALUES (?,'ilegivel',?,?)",
                         (rw.work_id, rw.capture_id, ANTIGA))
        svc.conn.commit()
        _selecionar_tipo(svc.conn, "url")
        if leitor == "busca":
            assert repo.search_redactions(svc.conn, "sintetico", source_id="planalto") == []
        elif leitor == "obra_item":
            assert svc._obras_do_item(row, "planalto") == []
        elif leitor == "revalidacao":
            assert revalidacao._obras_elegiveis(svc.conn) == []
        elif leitor == "cobertura":
            assert all(v.get("capturas", 0) == 0 for v in cobertura(svc.conn, "planalto").values() if isinstance(v, dict))
        elif leitor == "situacao":
            assert situacao.carregar(svc.conn, rw, tmp_path).url is None
        else:
            assert snapshot._sem_recibo_vetado(svc.conn, {rw.capture_id: "sintetico"}) == {}
            assert snapshot._ref_vetada(b"sintetico", None)


@pytest.mark.parametrize("leitor", ["numero", "busca"])
def test_consulta_julgado_preserva_linha_sem_url(tmp_path, monkeypatch, leitor):
    from tests.test_captura_canonica_fetched_at import _indexar

    monkeypatch.setenv("FV_OFFLINE", "1")
    with Verifica(home=tmp_path) as svc:
        rw = _indexar(svc, "1º de janeiro", ANTIGA, "2000-01-01")
        did = repo.upsert_decision(svc.conn, court="STJ", kind="acordao", class_="REsp", number="1234567",
                                   official_id="sintetico", identity_status="confirmed")
        svc.conn.execute("INSERT INTO decision_document(id,decision_id,capture_id,kind,text,nivel_prova) "
                         "VALUES ('sintetico',?,?,'ementa','sintetico','ementa_capturada')", (did, rw.capture_id))
        repo.rebuild_decision_index(svc.conn)
        _selecionar_tipo(svc.conn, "url")
        if leitor == "numero":
            rows = repo.decisions_by_number(svc.conn, "STJ", "1234567")
        else:
            svc.conn.create_function("fv_authority", 4, lambda *args: "A")
            rows = repo.search_local_decisions(svc.conn, "sintetico", courts=None, desde=None, ate=None,
                                               autoridade_min=None, limit=10, offset=0)
        assert len(rows) == 1
        assert rows[0]["url_oficial"] is None
        json.dumps(rows)


def test_promocao_seleciona_recibo_valido(tmp_path, monkeypatch):
    from freoa_verifica.citation import parse_one
    from tests.test_c2_situacao import _indexar_bcb, _bcb_body

    monkeypatch.setenv("FV_OFFLINE", "1")
    with Verifica(home=tmp_path) as svc:
        _indexar_bcb(svc, _bcb_body())
        assert svc._promover_sem_ano(parse_one("Resolução CMN 4.966"))
        _selecionar_tipo(svc.conn, "url")
        assert not svc._promover_sem_ano(parse_one("Resolução CMN 4.966"))


def test_campos_evidencia_selecionam_recibo_valido(tmp_path, monkeypatch):
    from tests.test_captura_canonica_fetched_at import _indexar

    monkeypatch.setenv("FV_OFFLINE", "1")
    with Verifica(home=tmp_path) as svc:
        rw = _indexar(svc, "1º de janeiro", ANTIGA, "2000-01-01")
        ev = {"capture_id": rw.capture_id, "sha256": rw.sha256, "url": rw.url, "fetched_at": ANTIGA}
        assert svc._ev_captura(dict(ev))["acervo_ate"] == "2026-01-01"
        _selecionar_tipo(svc.conn, "url")
        assert svc._ev_captura(dict(ev))["procedencia"] == "nao_identificado"


def test_reparo_seleciona_recibo_valido(tmp_path, monkeypatch):
    monkeypatch.setenv("FV_OFFLINE", "1")
    with Verifica(home=tmp_path) as svc:
        svc.conn.execute("INSERT OR IGNORE INTO source(id,authority,profile,hosts_json) VALUES ('tcu','TCU','tcu','[]')")
        corpo = b'{}'
        url = "https://example.invalid/sintetico"
        cid = repo.save_capture(svc.conn, Response(url, url, 200, {}, corpo, hashlib.sha256(corpo).hexdigest(),
                                                  ANTIGA, [], "application/json"), "tcu", home=tmp_path)
        did = repo.upsert_decision(svc.conn, court="TCU", kind="acordao", official_id="sintetico", class_=None,
                                   number="1", identity_status="confirmed")
        svc.conn.execute("INSERT INTO decision_document(id,decision_id,capture_id,kind,text,sha256) "
                         "VALUES ('sintetico',?,?,'inteiro_teor','sintetico','abc')", (did, cid))
        svc.conn.commit()
        _selecionar_tipo(svc.conn, "url")
        svc.reparar_identidades()
        assert svc.conn.execute("SELECT class FROM decision WHERE id=?", (did,)).fetchone()[0] is None
        assert svc.conn.execute("SELECT kind FROM decision_document WHERE id='sintetico'").fetchone()[0] == "inteiro_teor"


@pytest.mark.parametrize("politica", ["completo", "sem_conteudo"])
def test_registro_considera_recibo_permitido_valido(tmp_path, monkeypatch, politica):
    from tests import test_stj_portal_0106 as t
    from tests.test_stj_portal_0106_legado import _simples, _resultado, _gravar_resultado, DECISAO

    monkeypatch.setenv("FV_REGISTRO", politica)
    with t._acervo_stj(tmp_path, monkeypatch) as svc:
        t._misto(svc, "ementa")
        resultado = _resultado([_simples(svc, "ident")], DECISAO)
        run = _gravar_resultado(svc, politica, resultado)
        _selecionar_tipo(svc.conn, "fetched_at")
        out = t._estado_publico(svc, run)
        assert out["estado"]["identity"]["status"] != "verified"
        json.dumps(out)


@pytest.mark.parametrize("modalidade,chave", [(None, "modalidade_desconhecida"), ("automatico", "automatico"),
    ("sessao_assistida", "assistido"), ("navegador_automatizado", "navegador_automatizado")])
def test_cobertura_por_modalidade_considera_tipo(tmp_path, monkeypatch, modalidade, chave):
    from freoa_verifica.assistida.indicacao import cobertura
    from tests.test_captura_canonica_fetched_at import _indexar

    monkeypatch.setenv("FV_OFFLINE", "1")
    with Verifica(home=tmp_path) as svc:
        _indexar(svc, "1º de janeiro", ANTIGA, "2000-01-01")
        trigger = svc.conn.execute("SELECT sql FROM sqlite_master WHERE name='capture_no_update'").fetchone()[0]
        svc.conn.execute("DROP TRIGGER capture_no_update")
        try:
            svc.conn.execute("UPDATE capture SET modalidade_acesso=?", (modalidade,))
        finally:
            svc.conn.execute(trigger)
            svc.conn.commit()
        assert cobertura(svc.conn, "planalto")[chave]["capturas"] == 1
        _selecionar_tipo(svc.conn, "final_url")
        assert cobertura(svc.conn, "planalto")[chave]["capturas"] == 0


def test_dispositivo_confere_presenca_de_fonte(tmp_path, monkeypatch):
    from freoa_verifica.verify import SourceUnavailable
    from tests.test_captura_canonica_fetched_at import _indexar

    monkeypatch.setenv("FV_OFFLINE", "1")
    with Verifica(home=tmp_path) as svc:
        rw = _indexar(svc, "1º de janeiro", ANTIGA, "2000-01-01")
        svc.conn.execute("INSERT OR IGNORE INTO source(id,authority,profile,hosts_json) "
                         "VALUES ('camara_legin','federal','camara_legin','[]')")
        body = b"<html>sintetico</html>"
        url = "https://www2.camara.leg.br/legin/sintetico.html"
        cid = repo.save_capture(svc.conn, Response(url, url, 200, {}, body, hashlib.sha256(body).hexdigest(),
                                                  ANTIGA, [], "text/html"), "camara_legin", home=tmp_path)
        repo.persist_parsed_document(svc.conn, capture_id=cid, document=rw.document, work_id=rw.work_id)
        _selecionar_tipo(svc.conn, "final_url")
        chamados = []

        def resolver(*args, **kwargs):
            chamados.append(True)
            raise SourceUnavailable("fonte_indisponivel")

        monkeypatch.setattr(svc, "_resolve", resolver)
        out = svc.obter_dispositivo(work_id=rw.work_id, caminho="art1")
        assert chamados
        assert out["status"] != "ok"
        json.dumps(out)


def test_cobertura_seleciona_recibos_por_modalidade(tmp_path, monkeypatch):
    from freoa_verifica.assistida.indicacao import cobertura

    monkeypatch.setenv("FV_OFFLINE", "1")
    monkeypatch.delenv("FV_READ_ONLY", raising=False)
    modalidades = ["automatico", "sessao_assistida", "navegador_automatizado", None]
    with Verifica(home=tmp_path) as svc:
        svc.conn.execute("INSERT OR IGNORE INTO source(id,authority,profile,hosts_json) "
                         "VALUES ('planalto','federal','planalto','[]')")
        trigger = svc.conn.execute(
            "SELECT sql FROM sqlite_master WHERE name='capture_no_update'"
        ).fetchone()[0]
        svc.conn.execute("DROP TRIGGER capture_no_update")
        try:
            for n, modalidade in enumerate(modalidades):
                for valido in (False, True):
                    url = f"https://example.invalid/recibo/{n}/{int(valido)}"
                    corpo = b"sintetico"
                    cid = repo.save_capture(
                        svc.conn, Response(url, url, 200, {}, corpo,
                                           hashlib.sha256(corpo).hexdigest(),
                                           ANTIGA, [], "text/plain"),
                        "planalto", home=tmp_path,
                    )
                    svc.conn.execute(
                        "UPDATE capture SET modalidade_acesso=?, url=? WHERE id=?",
                        (modalidade, url if valido else url.encode(), cid),
                    )
        finally:
            svc.conn.execute(trigger)
        out = cobertura(svc.conn, "planalto")
        assert out == {
            "publico_humano": {"declarado": True},
            "automatico": {"capturas": 1},
            "navegador_automatizado": {"capturas": 1},
            "assistido": {"habilitado": True, "capturas": 1},
            "modalidade_desconhecida": {"capturas": 1},
            "contagem_parcial": True,
        }


@pytest.mark.parametrize("ausente", [None, "fetched_at", "url", "sha256", "final_url"])
def test_cobertura_preserva_contagens_do_esquema_anterior(ausente):
    from freoa_verifica.assistida.indicacao import cobertura

    campos = [c for c in ("fetched_at", "url", "sha256", "final_url")
              if ausente is not None and c != ausente]
    with sqlite3.connect(":memory:") as conn:
        conn.execute("CREATE TABLE capture(source_id TEXT, modalidade_acesso TEXT" +
                     "".join(f", {c} TEXT" for c in campos) + ")")
        for quantidade, modalidade in enumerate(
            ["automatico", "sessao_assistida", "navegador_automatizado", None], 1
        ):
            conn.executemany(
                "INSERT INTO capture(source_id,modalidade_acesso) VALUES (?,?)",
                [("planalto", modalidade)] * quantidade + [("outra", modalidade)],
            )
        assert cobertura(conn, "planalto") == {
            "publico_humano": {"declarado": True},
            "automatico": {"capturas": 1},
            "navegador_automatizado": {"capturas": 3},
            "assistido": {"habilitado": True, "capturas": 2},
            "modalidade_desconhecida": {"capturas": 4},
            "contagem_parcial": True,
        }


@pytest.mark.parametrize("campo", ["url", "final_url", "sha256", "fetched_at"])
def test_leitura_com_recibo_permitido_preserva_respostas(tmp_path, monkeypatch, campo):
    monkeypatch.setenv("FV_OFFLINE", "1")
    monkeypatch.delenv("FV_READ_ONLY", raising=False)
    corpo = b'[{"id":"sintetico"}]'
    sha = hashlib.sha256(corpo).hexdigest()
    url = "https://dadosabertos.web.stj.jus.br/dataset/sintetico.json"
    origem = "https://dadosabertos.web.stj.jus.br/api/sintetico"
    with Verifica(home=tmp_path) as svc:
        svc.conn.execute("INSERT OR IGNORE INTO source(id,authority,profile,hosts_json) "
                         "VALUES ('stj','STJ','stj','[]')")
        cid = repo.save_capture(
            svc.conn, Response(origem, origem, 200, {}, corpo, sha, ANTIGA, [],
                               "application/json"), "stj", home=tmp_path,
        )
        svc.conn.execute("INSERT OR IGNORE INTO capture_marca(capture_id,marca) VALUES (?,?)",
                         (cid, ROBOTS_VETA_API))
        _selecionar_tipo(svc.conn, campo)
        repo.save_capture(
            svc.conn, Response(url, url, 200, {}, corpo, sha, ANTIGA, [],
                               "application/json"), "stj", home=tmp_path,
        )
        svc.conn.commit()
    conector = StjConnector(tmp_path / "stj.sqlite")
    conector.resource_dir.mkdir(exist_ok=True)
    (conector.resource_dir / f"{sha}.json").write_bytes(corpo)
    meta = {"_resource_sha256": sha, "_resource_url": url, "_resource_fetched_at": ANTIGA}
    candidato = Candidate(source_id="stj", key="sintetico", title="Sintético", metadata=meta)
    with sqlite3.connect(conector.db_path) as conn:
        conn.execute("CREATE TABLE fts_stj(payload TEXT)")
        conn.execute("INSERT INTO fts_stj VALUES (?)", (json.dumps(meta),))
    with conector._ler_indice() as (conn, filtro):
        indice = conn.execute(f"SELECT payload FROM fts_stj WHERE {filtro}").fetchall()
    resposta = conector.fetch(candidato)
    with sqlite3.connect(tmp_path / "verifica.sqlite3") as conn:
        trigger = conn.execute(
            "SELECT sql FROM sqlite_master WHERE name='capture_no_update'"
        ).fetchone()[0]
        conn.execute("DROP TRIGGER capture_no_update")
        conn.execute(f"UPDATE capture SET {campo}=CAST({campo} AS TEXT) WHERE id=?", (cid,))
        conn.execute(trigger)
    controle = StjConnector(tmp_path / "stj.sqlite")
    with controle._ler_indice() as (conn, filtro):
        assert conn.execute(f"SELECT payload FROM fts_stj WHERE {filtro}").fetchall() == indice
    assert len(indice) == 1
    assert controle.fetch(candidato) == resposta
    assert resposta.body == corpo
