"""A reconstrução do índice indexa cada texto vivo uma vez por dispositivo, como a gravação."""

from __future__ import annotations

import pytest

from freoa_verifica.aliases import WorkKey
from freoa_verifica.derivados import reindexar_fts
from freoa_verifica.parsers.model import ParsedDocument, Provision, Redaction
from freoa_verifica.service import Verifica

CHAVE = WorkKey("cvm", "resolucao", "999", 2022)
ROTULO = "Resolução CVM 999"
TEXTO = "prazo zebroide"


@pytest.fixture
def svc(tmp_path, monkeypatch):
    monkeypatch.setenv("FV_OFFLINE", "1")
    with Verifica(tmp_path) as s:
        yield s


def _red(*redacoes):
    return [Redaction(text=t, struck=r, order=i) for i, (t, r) in enumerate(redacoes)]


def _gravar(svc, provisoes, chave=CHAVE, rotulo=ROTULO, alvo="fts_redaction"):
    doc = ParsedDocument(profile="cvm", parser_version="t", title=rotulo, ementa=None,
                         text=f"{rotulo}\n{provisoes}", provisions=provisoes)
    return svc.indexar_obra(source_id="cvm_normas", work_key=chave, document=doc, body=f"{rotulo}{provisoes}".encode(),
                            url=f"https://conteudo.cvm.gov.br/{chave.number}", label=rotulo, fts_alvo=alvo)


def _art1(*redacoes, rubrica=None, scope="", path="art1"):
    return Provision(path=path, label="Art. 1º", scope=scope, rubrica=rubrica, redactions=_red(*redacoes))


def _indice(svc):
    return sorted(tuple(r) for r in svc.conn.execute(
        "SELECT work_label, path, text, rubrica FROM fts_redaction"))


def _staging(svc):
    return sorted(tuple(r) for r in svc.conn.execute("SELECT work_label, path, text FROM fts_staging"))


@pytest.mark.parametrize("rubrica", [None, "Dever de Lealdade"])
@pytest.mark.parametrize("redacoes", [
    ((TEXTO, False), (TEXTO, False)),
    ((TEXTO, True), (TEXTO, False), (TEXTO, False)),
    ((TEXTO, False), (TEXTO, True), (TEXTO, False)),
])
def test_paridade_no_canonico(svc, redacoes, rubrica):
    _gravar(svc, [_art1(*redacoes, rubrica=rubrica)])
    antes = _indice(svc)
    assert antes == [(ROTULO, "art1", TEXTO, rubrica)]
    reindexar_fts(svc.conn)
    assert _indice(svc) == antes


def test_dispositivo_repetido_no_modelo_fica_com_a_rubrica_da_primeira(svc):
    _gravar(svc, [_art1((TEXTO, False), rubrica="Primeira"), _art1((TEXTO, False), rubrica="Segunda")])
    antes = _indice(svc)
    assert antes == [(ROTULO, "art1", TEXTO, "Primeira")]
    reindexar_fts(svc.conn)
    assert _indice(svc) == antes


def test_mesmo_caminho_em_escopos_distintos_nao_se_deduplica(svc):
    _gravar(svc, [_art1((TEXTO, False), scope=""), _art1((TEXTO, False), scope="adct")])
    antes = _indice(svc)
    assert len(antes) == 2
    reindexar_fts(svc.conn)
    assert _indice(svc) == antes


def test_obras_distintas_mantem_uma_linha_cada(svc):
    outra = WorkKey("cvm", "resolucao", "998", 2022)
    _gravar(svc, [_art1((TEXTO, False), (TEXTO, False))])
    _gravar(svc, [_art1((TEXTO, False), (TEXTO, False))], chave=outra, rotulo="Resolução CVM 998")
    reindexar_fts(svc.conn)
    assert [(r[0], r[1], r[2]) for r in _indice(svc)] == [
        ("Resolução CVM 998", "art1", TEXTO), (ROTULO, "art1", TEXTO)]


def test_staging_mantem_paridade(svc):
    _gravar(svc, [_art1((TEXTO, False), (TEXTO, False))], alvo="fts_staging")
    antes = _staging(svc)
    assert antes == [(ROTULO, "art1", TEXTO)]
    reindexar_fts(svc.conn)
    assert _staging(svc) == antes


def test_busca_nao_repete_item_nem_infla_total(svc):
    _gravar(svc, [_art1((TEXTO, False), (TEXTO, False))])
    reindexar_fts(svc.conn)
    r = svc.buscar_legislacao("zebroide")
    assert len(r["itens"]) == 1 and r["total"] == 1
    r = svc.buscar_legislacao("zebroide", limite=1)
    assert r["truncado"] is False and r["cursor"] is None


def test_retorno_conta_linhas_inseridas_no_canonico(svc):
    _gravar(svc, [_art1((TEXTO, False), (TEXTO, False), ("outro texto", False))])
    n = reindexar_fts(svc.conn)
    assert n == svc.conn.execute("SELECT COUNT(*) FROM fts_redaction").fetchone()[0] == 2
