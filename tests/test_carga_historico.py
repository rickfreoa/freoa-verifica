"""Task 9.3b: capturas e recibos sintéticos, home temporário, sem rede."""
import json
from types import SimpleNamespace

import pytest

from freoa_verifica.aliases import WorkKey
from freoa_verifica.orcamento_planalto import Orcamento
from freoa_verifica import cli, indice_federal
from freoa_verifica.parsers.planalto import parse_planalto
from freoa_verifica.parsers.model import document_from_dict
from freoa_verifica.verify import SourceUnavailable
from tests.test_carga import (ambiente, carga, capturar, executar, marcas,  # noqa: F401
                              proibido, resposta0098, semear)

NUCLEO_REAL = indice_federal.NUCLEO_TITULAR


@pytest.mark.parametrize("tipo,motivo", [
    ("legada", "captura_legada"), ("snapshot", "captura_legada"),
    ("snapshot_modalidade_preservada", "captura_legada"),
    ("recibo", "captura_legada"), ("compilado", "pagina_compilada"),
    ("compilada", "pagina_compilada"), ("deslocada", "captura_nao_servida"),
])
def test_captura_inadmissivel_nao_conta(carga, ambiente, monkeypatch, tipo, motivo):
    semear(ambiente, 1)
    key = WorkKey("federal", "lei", "1", 2020)
    rw = capturar(ambiente, key, legado=tipo == "legada",
                  sufixo=tipo if tipo.startswith("compilad") else "")
    if tipo in {"snapshot", "snapshot_modalidade_preservada", "recibo"}:
        # Simula acervo adulterado: a API normal impede alterar o recibo.
        for (nome,) in ambiente.conn.execute(
                "SELECT name FROM sqlite_master WHERE type='trigger' AND tbl_name='capture'").fetchall():
            ambiente.conn.execute(f'DROP TRIGGER "{nome}"')
    if tipo == "snapshot":
        ambiente.conn.execute("UPDATE capture SET modalidade_acesso='snapshot'")
    if tipo == "snapshot_modalidade_preservada":
        ambiente.conn.execute("UPDATE capture SET procedencia='snapshot'")
    if tipo == "recibo":
        ambiente.conn.execute("UPDATE capture SET assistida_json='{}'")
    ambiente.conn.commit()
    if tipo == "deslocada":
        capturar(ambiente, key, fonte="normas_leg", legado=True, quando="2026-12-02T00:00:00+00:00")
    item = carga._itens(ambiente.conn)[0]
    assert carga._conferir(ambiente.conn, ambiente.home, item, rw.capture_id) == motivo
    chamadas = []
    monkeypatch.setattr(ambiente, "_capture_work", lambda *a, **kw: chamadas.append(1) or rw)
    r = executar(carga, ambiente)
    assert chamadas == [1]
    assert (r.capturados, r.retidos, marcas(ambiente)) == (0, 1, 0)
    assert r.retencoes[0]["motivo"] == motivo
    assert carga.cobertura(ambiente.conn)["nucleo"]["capturados"] == 0
    # Uma marca antiga não é apagada, nem sustenta a contagem.
    carga._marcar(ambiente.conn, item, rw.capture_id)
    antes = tuple(ambiente.conn.execute("SELECT * FROM indice_federal").fetchone())
    c = carga.cobertura(ambiente.conn)["nucleo"]
    assert c["capturados"] == 0
    assert c["itens"][0]["estado"] == motivo
    executar(carga, ambiente, limite=0)
    assert tuple(ambiente.conn.execute("SELECT * FROM indice_federal").fetchone()) == antes


def test_pagina_base_sem_candidata_segue(carga, ambiente, monkeypatch):
    semear(ambiente)
    chamadas = []

    def captura(work, **kw):
        chamadas.append(work.number)
        if work.number == "2":
            raise SourceUnavailable("planalto:pagina_base_sem_candidata")
        return capturar(ambiente, work)

    monkeypatch.setattr(ambiente, "_capture_work", captura)
    r = executar(carga, ambiente)
    assert chamadas == ["2", "1"]
    assert (r.capturados, r.retidos, r.interrompido) == (1, 1, None)
    assert r.retencoes[0]["motivo"] == "pagina_base_sem_candidata"


def test_completo_limite_zero(carga, ambiente, monkeypatch):
    semear(ambiente)
    for n in (1, 2):
        capturar(ambiente, WorkKey("federal", "lei", str(n), 2020))
    executar(carga, ambiente)
    monkeypatch.setattr(Orcamento, "permitir", proibido)
    monkeypatch.setattr(ambiente, "_capture_work", proibido)
    r = executar(carga, ambiente, limite=0)
    assert (r.capturados, r.interrompido, r.pendentes) == (0, None, 0)


def test_detalhe_modelo(carga, ambiente):
    semear(ambiente, 1)
    rw = capturar(ambiente, WorkKey("federal", "lei", "1", 2020))
    item = carga._itens(ambiente.conn)[0]
    carga._marcar(ambiente.conn, item, rw.capture_id)
    c = carga.cobertura(ambiente.conn)["nucleo"]
    assert len(c["itens"]) == 2
    detalhe, pendente = c["itens"]
    assert detalhe == dict(rotulo="1", estado="ok", capture_id=rw.capture_id, url=rw.url,
                          fetched_at=rw.fetched_at, sha256=rw.sha256,
                          modalidade_acesso="navegador_automatizado", dispositivos=1,
                          com_redacao_anterior=0)
    assert pendente == dict(rotulo="2", estado="pendente", capture_id=None, url=None,
                           fetched_at=None, sha256=None, modalidade_acesso=None,
                           dispositivos=0, com_redacao_anterior=0)
    saved = ambiente.conn.execute("SELECT model_json FROM parsed_document").fetchone()[0]
    model = json.loads(saved)
    redacoes = model["provisions"][0]["redactions"]
    redacoes.append({**redacoes[0], "order": 1})
    ambiente.conn.execute("UPDATE parsed_document SET model_json=?", (json.dumps(model),))
    ambiente.conn.commit()
    assert carga.cobertura(ambiente.conn)["nucleo"]["itens"][0]["com_redacao_anterior"] == 1


def test_cobertura_cai_quando_servico_troca_fonte(carga, ambiente):
    semear(ambiente, 1)
    key = WorkKey("federal", "lei", "1", 2020)
    rw = capturar(ambiente, key)
    executar(carga, ambiente)
    assert carga.cobertura(ambiente.conn)["nucleo"]["capturados"] == 1
    nova = capturar(ambiente, key, "normas_leg", quando="2026-12-02T00:00:00+00:00")
    assert ambiente._rebuild_from_db(key, _exact=True).capture_id == nova.capture_id
    antes = ambiente.conn.total_changes
    c = carga.cobertura(ambiente.conn)["nucleo"]
    assert (c["capturados"], c["itens"][0]["estado"], c["itens"][0]["capture_id"]) == (
        0, "captura_nao_servida", rw.capture_id)
    assert ambiente.conn.total_changes == antes


@pytest.mark.parametrize("defeito,motivo", [
    ("host", "fonte_nao_planalto"), ("final_compilada", "pagina_compilada"),
    ("outra_obra", "identidade_do_item_divergente"), ("quarentena", "captura_nao_canonica"),
    ("candidata", "captura_nao_canonica"), ("rebaixada", "captura_nao_canonica"),
    ("status", "captura_nao_autentica"),
])
def test_marcas_invalidas_com_motivo(carga, ambiente, defeito, motivo):
    semear(ambiente, 1)
    rw = capturar(ambiente, WorkKey("federal", "lei", "99" if defeito == "outra_obra" else "1", 2020))
    for (nome,) in ambiente.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='trigger' AND tbl_name='capture'").fetchall():
        ambiente.conn.execute(f'DROP TRIGGER "{nome}"')
    if defeito == "host":
        ambiente.conn.execute("UPDATE capture SET final_url='https://outro.invalid/lei.htm'")
    elif defeito == "status":
        ambiente.conn.execute("UPDATE capture SET status=201")
    elif defeito == "final_compilada":
        url = "https://www.planalto.gov.br/ccivil_03/leis/l1compilada.htm"
        recibo = json.loads(carga.repo.get_capture(ambiente.conn, rw.capture_id)["assistida_json"])
        recibo["url"] = url
        ambiente.conn.execute("UPDATE capture SET final_url=?, assistida_json=?", (url, json.dumps(recibo)))
    elif defeito == "quarentena":
        ambiente.conn.execute("UPDATE parsed_document SET quarantined=1")
    elif defeito == "candidata":
        ambiente.conn.execute("UPDATE parsed_document SET candidato_ao_vivo=1")
    elif defeito == "rebaixada":
        pd = carga.repo.get_parsed_document(ambiente.conn, rw.capture_id)
        model = json.loads(pd["model_json"])
        model["provisions"].append({**model["provisions"][0], "path": "art2", "label": "Art. 2º"})
        ambiente.conn.execute("UPDATE parsed_document SET model_json=?", (json.dumps(model),))
        ambiente.conn.commit()
        capturar(ambiente, WorkKey("federal", "lei", "1", 2020), quando="2026-12-02T00:00:00+00:00")
        # indexar_obra devolve a canônica anterior quando rebaixa a nova.
        cid = ambiente.conn.execute("SELECT id FROM capture ORDER BY fetched_at DESC, id DESC").fetchone()[0]
        assert cid != rw.capture_id
        rw = SimpleNamespace(capture_id=cid)
    ambiente.conn.commit()
    carga._marcar(ambiente.conn, carga._itens(ambiente.conn)[0], rw.capture_id)
    c = carga.cobertura(ambiente.conn)["nucleo"]
    assert c["capturados"] == 0
    assert c["itens"][0]["estado"] == motivo
    assert c["itens"][0]["capture_id"] == rw.capture_id


@pytest.mark.parametrize("adct", [True, False])
def test_cli_cinquenta_com_historico(carga, ambiente, monkeypatch, capsys, adct):
    """Gerador de 49 obras sintéticas: contagem e escopos, não prova da fonte."""
    entradas = json.loads(NUCLEO_REAL.read_text("utf-8"))
    indice_federal.NUCLEO_TITULAR.write_text(json.dumps(entradas), encoding="utf-8")
    nomes = {"lei": "LEI", "lei_complementar": "LEI COMPLEMENTAR",
             "decreto_lei": "DECRETO-LEI", "decreto": "DECRETO"}
    ids = {}
    for e in entradas:
        especie, numero, ano = e["especie"], str(e["numero"]), e["ano"]
        constitucional = especie == "constituicao"
        key = WorkKey("federal", especie, "1988" if constitucional else numero, ano)
        if key not in ids:
            titulo = ("CONSTITUIÇÃO DA REPÚBLICA FEDERATIVA DO BRASIL DE 1988" if constitucional else
                      f"{nomes[especie]} Nº {numero}, DE 1 DE JANEIRO DE {ano}")
            texto = f"<html><h1>{titulo}</h1><p><s>Art. 1º Texto anterior.</s></p><p>Art. 1º Texto atual.</p>"
            if constitucional and adct:
                texto += "<p>ATO DAS DISPOSIÇÕES CONSTITUCIONAIS TRANSITÓRIAS</p><p>Art. 1º Texto transitório.</p>"
            body = (texto + "</html>").encode()
            url = ("https://www.planalto.gov.br/ccivil_03/constituicao/constituicao.htm" if constitucional else
                   f"https://www.planalto.gov.br/ccivil_03/leis/l{numero}.htm")
            resp = resposta0098(body, url)
            rw = ambiente.indexar_obra(source_id="planalto", work_key=key, document=parse_planalto(body),
                                      body=body, url=url, fetched_at=resp.fetched_at,
                                      content_type=resp.content_type, resposta=resp,
                                      work_date=None if constitucional else f"{ano}-01-01")
            ids[key] = rw.capture_id
        ambiente.conn.execute(
            "INSERT INTO indice_federal(urn, especie, numero, ano, data, prioridade) VALUES (?, ?, ?, ?, ?, 0)",
            (e["rotulo"], especie, numero, ano, "" if constitucional else f"{ano}-01-01"))
    ambiente.conn.commit()
    monkeypatch.setattr(Orcamento, "permitir", proibido)
    monkeypatch.setattr(ambiente, "_capture_work", proibido)
    r = executar(carga, ambiente)
    assert (r.capturados, r.retidos, r.pendentes) == ((50, 0, 0) if adct else (49, 1, 0))
    if not adct:
        assert r.retencoes[0]["motivo"] == "adct_ausente_na_captura"
    with pytest.raises(SystemExit) as exc:
        cli.main(["--home", str(ambiente.home), "acervo", "cobertura", "--json"])
    assert exc.value.code == 0
    nucleo = json.loads(capsys.readouterr().out)["nucleo"]
    assert (nucleo["capturados"], nucleo["total"], nucleo["fracao"]) == (r.capturados, 50, r.capturados / 50)
    assert len(nucleo["itens"]) == 50
    assert [d["rotulo"] for d in nucleo["itens"]] == [e["rotulo"] for e in entradas]
    for e, d in zip(entradas, nucleo["itens"], strict=True):
        assert set(d) == {"rotulo", "estado", "capture_id", "url", "fetched_at", "sha256",
                          "modalidade_acesso", "dispositivos", "com_redacao_anterior"}
        if e["numero"] == "ADCT" and not adct:
            assert d["estado"] == "adct_ausente_na_captura"
            continue
        assert d["estado"] == "ok"
        pd = carga.repo.get_parsed_document(ambiente.conn, d["capture_id"])
        doc = document_from_dict(json.loads(pd["model_json"]))
        provs = [p for p in doc.provisions if e["especie"] != "constituicao" or
                 (p.scope == "adct") == (e["numero"] == "ADCT")]
        assert d["dispositivos"] == len(provs)
        assert d["com_redacao_anterior"] == sum(len(p.redactions) >= 2 for p in provs)
    if adct:
        assert len({d["capture_id"] for d in nucleo["itens"]}) == 49
        cf = [d for e, d in zip(entradas, nucleo["itens"], strict=True) if e["especie"] == "constituicao"]
        assert cf[0]["capture_id"] == cf[1]["capture_id"]
        with pytest.raises(SystemExit) as exc:
            cli.main(["--home", str(ambiente.home), "acervo", "carregar", "--fase", "nucleo", "--limite", "0", "--json"])
        assert exc.value.code == 0
        out = json.loads(capsys.readouterr().out)
        assert (out["capturados"], out["interrompido"], out["pendentes"], out["retidos"]) == (0, None, 0, 0)
