"""Combinação dos PRs #182 e #183 com dados sintéticos locais, sem rede."""

from __future__ import annotations

import pytest

from freoa_verifica.aliases import WorkKey
from freoa_verifica.derivados import reindexar_fts
from freoa_verifica.parsers.model import ParsedDocument, Provision, Redaction
from freoa_verifica.service import Verifica

CHAVE = WorkKey("cvm", "resolucao", "999", 2022)
A = "Resolução CVM 999"
B = "[PDF] Resolução CVM 999 (texto consolidado)"
X = "prazo zebroide"


@pytest.fixture
def svc(tmp_path, monkeypatch):
    monkeypatch.setenv("FV_OFFLINE", "1")
    monkeypatch.setenv("FV_HOME", str(tmp_path))
    with Verifica(tmp_path) as s:
        yield s


def _indexar(svc, rotulo, *redacoes, n=1, alvo="fts_redaction"):
    """Construtor de test_trecho_vivo_no_indice, com rótulo variável como no #182."""
    doc = ParsedDocument(profile="cvm", parser_version="t", title=A, ementa=None, text=f"{A}\n{redacoes}", provisions=[
        Provision(path="art1", label="Art. 1º", scope="", redactions=[
            Redaction(text=t, struck=r, order=i) for i, (t, r) in enumerate(redacoes)])])
    return svc.indexar_obra(source_id="cvm_normas", work_key=CHAVE, document=doc, body=f"{n}{redacoes}".encode(),
                            url=f"https://conteudo.cvm.gov.br/{n}", label=rotulo, fts_alvo=alvo)


def _indice(svc, tabela="fts_redaction"):
    return sorted(tuple(r) for r in svc.conn.execute(f"SELECT text, work_label, path FROM {tabela}"))


def test_candidato_preserva_rotulo_e_indice_canonicos_com_trecho_vivo(svc):
    _indexar(svc, A, ("cota de fundo girafoide", False))
    antes = _indice(svc)
    assert antes == [("cota de fundo girafoide", A, "art1")]

    _indexar(svc, B, (X, True), (X, False), n=2, alvo="fts_staging")

    assert svc.conn.execute("SELECT label FROM work").fetchone()[0] == A
    assert _indice(svc, "fts_staging") == [(X, A, "art1")]
    assert _indice(svc) == antes


def test_cvm_corrige_rotulo_e_preserva_trecho_vivo_ao_reindexar(svc):
    _indexar(svc, A.encode().decode("latin-1"), (X, True), (X, False))

    gravado = svc.conn.execute("SELECT label FROM work").fetchone()[0]
    assert gravado == A
    antes = _indice(svc)
    assert antes == [(X, gravado, "art1")]
    reindexar_fts(svc.conn)
    assert _indice(svc) == antes


def test_candidato_preserva_rotulo_nulo_e_indexa_trecho_vivo_pelo_numero(svc):
    _indexar(svc, None, ("cota de fundo girafoide", False))
    assert svc.conn.execute("SELECT label FROM work").fetchone()[0] is None

    _indexar(svc, B, (X, True), (X, False), n=2, alvo="fts_staging")

    assert svc.conn.execute("SELECT label FROM work").fetchone()[0] is None
    assert _indice(svc, "fts_staging") == [(X, CHAVE.number, "art1")]


def test_reexecucao_da_captura_cvm_nao_duplica_trecho_vivo(svc):
    rotulo = A.encode().decode("latin-1")
    _indexar(svc, rotulo, (X, True), (X, False))
    antes = _indice(svc)
    assert antes == [(X, A, "art1")]

    _indexar(svc, rotulo, (X, True), (X, False))

    assert _indice(svc) == antes
