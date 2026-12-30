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
    assert conector.fetch(candidato) == resposta
    with sqlite3.connect(conector.db_path) as conn:
        conn.execute("CREATE TABLE fts_stj(payload TEXT)")
        conn.execute("INSERT INTO fts_stj VALUES (?)", (json.dumps(candidato.metadata),))
    with conector._ler_indice() as (conn, filtro):
        assert conn.execute(f"SELECT COUNT(*) FROM fts_stj WHERE {filtro}").fetchone()[0] == 1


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
