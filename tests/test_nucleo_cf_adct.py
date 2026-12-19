"""0148: identidade e escopo conferidos na captura oficial, sem rede."""
import copy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from freoa_verifica import carga, indice_federal
from freoa_verifica.aliases import WorkKey
from freoa_verifica.identity import declared_identity
from freoa_verifica.orcamento_planalto import Orcamento
from freoa_verifica.parsers.planalto import parse_planalto
from freoa_verifica.service import Verifica
from freoa_verifica.verify import SourceUnavailable
from tests.test_carga import resposta0098

CHAVE = WorkKey("federal", "constituicao", "1988", 1988)
CABECALHO = "ATO DAS DISPOSIÇÕES CONSTITUCIONAIS TRANSITÓRIAS"
NUCLEO_REAL = indice_federal.NUCLEO_TITULAR


def test_catalogo_real_conferido():
    entradas = json.loads(NUCLEO_REAL.read_text("utf-8"))
    assert len(entradas) == 50
    cf = [e for e in entradas if e["especie"] == "constituicao"]
    assert {e["numero"] for e in cf} == {None, "ADCT"}
    assert all(e["conferir"] is False for e in cf)


@pytest.fixture(scope="module")
def real():
    raiz = Path(__file__).parent / "fixtures/planalto"
    nome = "planalto_cf_1988_compilada_0098"
    body = (raiz / f"{nome}.html").read_bytes()
    meta = json.loads((raiz / f"{nome}.captura.json").read_text("utf-8"))
    return body, parse_planalto(body), meta


@pytest.fixture
def sintetica():
    """Gerador sintético de página-base CF/ADCT; não é captura da fonte.

    A fixture oficial compilada fica exclusiva da prova de parser. Os testes
    de carga exercitam recibo e página-base admissíveis sem rebatizar seus bytes.
    """
    body = ("<html><h1>CONSTITUIÇÃO DA REPÚBLICA FEDERATIVA DO BRASIL DE 1988</h1>"
            f"<p>Art. 1º Texto sintético da CF.</p><p>{CABECALHO}</p>"
            "<p>Art. 1º Texto sintético do ADCT.</p></html>").encode()
    return body, parse_planalto(body), {
        "url": "https://www.planalto.gov.br/ccivil_03/constituicao/constituicao.htm",
        "capturado_em": "2026-12-01T00:00:00+00:00",
    }


def test_fixture_identidade_e_dispositivo_real(real):
    _, doc, _ = real
    assert doc.title == "CONSTITUIÇÃO DA REPÚBLICA FEDERATIVA DO BRASIL DE 1988"
    assert declared_identity(doc) == (CHAVE, None)
    dispositivo = doc.provision("adct/art1")
    assert CABECALHO in dispositivo.headings
    assert dispositivo.current_text().startswith("O Presidente da República")


@pytest.fixture
def ambiente(tmp_path, monkeypatch):
    monkeypatch.setenv("FV_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("FV_OFFLINE", "0")
    monkeypatch.delenv("FV_READ_ONLY", raising=False)
    monkeypatch.setattr(carga, "exigir_planalto_0098", lambda _: None)
    # Apenas duas entradas para os testes unitários; o teste de cobertura usa as 50.
    entradas = [e for e in json.loads(indice_federal.NUCLEO_TITULAR.read_text("utf-8"))
                if e["especie"] == "constituicao"]
    for e in entradas:
        e["conferir"] = False
    arquivo = tmp_path / "nucleo.json"
    arquivo.write_text(json.dumps(entradas), encoding="utf-8")
    monkeypatch.setattr(indice_federal, "NUCLEO_TITULAR", arquivo)
    with Verifica(home=tmp_path / "home") as svc:
        yield svc


def semear(svc):
    def proibido(_):
        pytest.fail("CF/ADCT já conferidos não exigem resolução de URN")
    r = indice_federal.semear_nucleo(svc.conn, SimpleNamespace(resolve=proibido))
    svc.conn.commit()
    return r


def persistir(svc, body, doc, meta):
    resposta = resposta0098(body, meta["url"], meta["capturado_em"])
    rw = svc.indexar_obra(source_id="planalto", work_key=CHAVE, document=doc, body=body,
                         url=meta["url"], fetched_at=meta["capturado_em"],
                         content_type=resposta.content_type, resposta=resposta)
    svc.conn.commit()
    return rw


def executar(svc):
    return carga.carregar(svc, svc.conn, Orcamento(svc.home / "orcamento.json"),
                          "nucleo", dormir=lambda _: None)


def resumo_conferido(svc, *, dispositivos_cf=1):
    """Confere também o detalhe aditivo antes das igualdades agregadas originais."""
    nucleo = carga.cobertura(svc.conn)["nucleo"]
    assert set(nucleo) == {"capturados", "total", "fracao", "itens"}
    entradas = json.loads(indice_federal.NUCLEO_TITULAR.read_text("utf-8"))
    detalhes = nucleo["itens"]
    assert len(detalhes) == len(entradas)
    assert [d["rotulo"] for d in detalhes] == [e["rotulo"] for e in entradas]
    assert sum(d["estado"] == "ok" for d in detalhes) == nucleo["capturados"]
    for entrada, d in zip(entradas, detalhes, strict=True):
        assert set(d) == {"rotulo", "estado", "capture_id", "url", "fetched_at", "sha256",
                          "modalidade_acesso", "dispositivos", "com_redacao_anterior"}
        assert d["estado"] in {"ok", "pendente", "adct_ausente_na_captura"}
        if d["estado"] == "ok":
            assert d["capture_id"] is not None
            assert d["modalidade_acesso"] == "navegador_automatizado"
            assert d["url"].startswith("https://www.planalto.gov.br/")
            assert d["fetched_at"] == "2026-12-01T00:00:00+00:00"
            assert len(d["sha256"]) == 64
            cf = entrada["especie"] == "constituicao" and entrada["numero"] is None
            assert d["dispositivos"] == (dispositivos_cf if cf else 1)
            assert d["com_redacao_anterior"] == 0
        else:
            assert d["capture_id"] is None
            assert all(d[c] is None for c in ("url", "fetched_at", "sha256", "modalidade_acesso"))
            assert d["dispositivos"] == d["com_redacao_anterior"] == 0
    return {k: v for k, v in nucleo.items() if k != "itens"}


def test_arquivo_e_semeadura(ambiente):
    r = semear(ambiente)
    assert (r.semeados, r.pendentes_conferir, r.falhas, r.completo) == (2, (), (), True)
    itens = indice_federal.proximos(ambiente.conn, 10)
    assert len(itens) == 2
    assert all(not i.urn.startswith("urn:") and not i.data for i in itens)
    assert semear(ambiente).presentes == 2


@pytest.mark.parametrize("retomada", [False, True])
def test_mesma_captura_sem_duplicacao(ambiente, sintetica, monkeypatch, retomada):
    body, doc, meta = sintetica
    semear(ambiente)
    chamadas = []
    rw = persistir(ambiente, body, copy.deepcopy(doc), meta) if retomada else None
    def capturar(work, **kwargs):
        chamadas.append(work)
        assert work == CHAVE and kwargs["requested_work_date"] is None
        return persistir(ambiente, body, copy.deepcopy(doc), meta)
    monkeypatch.setattr(ambiente, "_capture_work", capturar)
    r = executar(ambiente)
    assert (r.capturados, r.retidos, r.pendentes) == (2, 0, 0)
    ids = {i.capture_id for i in carga._itens(ambiente.conn)}
    assert len(ids) == 1 and None not in ids
    if rw:
        assert ids == {rw.capture_id}
    assert len(chamadas) == (0 if retomada else 1)
    assert executar(ambiente).capturados == 0
    assert ambiente.conn.execute("SELECT count(*) FROM work WHERE kind='emenda_constitucional'").fetchone()[0] == 0
    assert carga.cobertura(ambiente.conn)["nucleo"]["fracao"] == 1.0


@pytest.mark.parametrize("defeito", ["cabecalho", "dispositivo"])
def test_adct_sem_prova_retido(ambiente, sintetica, monkeypatch, tmp_path, defeito):
    _, _, meta = sintetica
    # Derivado sintético independente em tmp_path; não altera fixture oficial.
    texto = "<html><h1>CONSTITUIÇÃO DA REPÚBLICA FEDERATIVA DO BRASIL DE 1988</h1><p>Art. 1º Texto sintético.</p>"
    if defeito == "dispositivo":
        texto += f"<p>{CABECALHO}</p><p>Art. 1º</p>"
    body = (texto + "</html>").encode()
    (tmp_path / "sem-adct.html").write_bytes(body)
    doc = parse_planalto(body)
    if defeito == "dispositivo":
        dispositivo = doc.provision("adct/art1")
        assert dispositivo.scope == "adct"
        assert CABECALHO in dispositivo.headings
        assert not any(r.text.strip() for r in dispositivo.redactions)
    semear(ambiente)
    chamadas = []
    def capturar(*args, **kwargs):
        chamadas.append(1)
        return persistir(ambiente, body, doc, meta)
    monkeypatch.setattr(ambiente, "_capture_work", capturar)
    r = executar(ambiente)
    assert (r.capturados, r.retidos, r.pendentes) == (1, 1, 0)
    assert r.retencoes[0]["motivo"] == "adct_ausente_na_captura"
    assert len(chamadas) == 1


@pytest.mark.parametrize("defeito", ["cabecalho", "caminho", "escopo", "redacoes", "texto_vazio", "texto_branco"])
def test_adct_requisitos_independentes_no_modelo_persistido(ambiente, sintetica, monkeypatch, tmp_path, defeito):
    _, _, meta = sintetica
    # Sintético: parser real seguido de corrupção isolada do modelo, para provar
    # cada trava independentemente das correlações que o parser normalmente cria.
    body = ("<html><h1>CONSTITUIÇÃO DA REPÚBLICA FEDERATIVA DO BRASIL DE 1988</h1>"
            f"<p>Art. 1º Texto da CF.</p><p>{CABECALHO}</p>"
            "<p>Art. 1º Texto do ADCT.</p></html>").encode()
    (tmp_path / "adct-sintetico.html").write_bytes(body)
    doc = parse_planalto(body)
    dispositivo = doc.provision("adct/art1")
    assert dispositivo.scope == "adct"
    assert CABECALHO in dispositivo.headings
    assert dispositivo.current_text() == "Texto do ADCT."
    if defeito == "cabecalho":
        dispositivo.headings = []
    elif defeito == "caminho":
        dispositivo.path = "art2"
    elif defeito == "escopo":
        dispositivo.scope = "principal"
    elif defeito == "redacoes":
        dispositivo.redactions = []
    else:
        for redacao in dispositivo.redactions:
            redacao.text = "" if defeito == "texto_vazio" else " \t\n "
    semear(ambiente)
    monkeypatch.setattr(ambiente, "_capture_work", lambda *a, **kw: persistir(ambiente, body, doc, meta))
    r = executar(ambiente)
    assert (r.capturados, r.retidos, r.pendentes) == (1, 1, 0)
    assert r.retencoes[0]["motivo"] == "adct_ausente_na_captura"
    itens = {i.numero: i for i in carga._itens(ambiente.conn)}
    assert itens["None"].capture_id is not None
    assert itens["ADCT"].capture_id is None
    # A corrupção de escopo desloca o dispositivo do ADCT para o principal.
    assert resumo_conferido(ambiente, dispositivos_cf=2 if defeito == "escopo" else 1) == {
        "capturados": 1, "total": 2, "fracao": 0.5}


@pytest.mark.parametrize("motivo", ["http_403", "http_429", "DESAFIO_NAVEGADOR"])
def test_recusa_interrompe_sem_ausencia(ambiente, monkeypatch, motivo):
    semear(ambiente)
    def recusar(*args, **kwargs):
        raise SourceUnavailable("planalto:" + motivo)
    monkeypatch.setattr(ambiente, "_capture_work", recusar)
    r = executar(ambiente)
    assert (r.interrompido, r.capturados, r.retidos) == ("disjuntor", 0, 0)


def test_outro_ato_na_url_cf(ambiente, real, monkeypatch):
    _, _, meta = real
    semear(ambiente)
    body = "<html><h1>LEI Nº 1, DE 1 DE JANEIRO DE 2020</h1><p>Art. 1º Texto sintético.</p></html>".encode()
    doc = parse_planalto(body)
    rw = ambiente.indexar_obra(source_id="planalto", work_key=WorkKey("federal", "lei", "1", 2020),
                              document=doc, body=body, url=meta["url"],
                              fetched_at=meta["capturado_em"], content_type="text/html")
    ambiente.conn.commit()
    monkeypatch.setattr(ambiente, "_capture_work", lambda *a, **kw: rw)
    r = executar(ambiente)
    assert r.capturados == 0 and r.retidos == 2
    assert all(x["motivo"] == "identidade_do_item_divergente" for x in r.retencoes), r


@pytest.mark.parametrize("adct_presente", [True, False])
def test_cobertura_50_49_e_pendente(ambiente, sintetica, monkeypatch, adct_presente):
    body, doc, meta = sintetica
    if not adct_presente:
        body = ("<html><h1>CONSTITUIÇÃO DA REPÚBLICA FEDERATIVA DO BRASIL DE 1988</h1>"
                "<p>Art. 1º Derivado sintético sem ADCT.</p></html>").encode()
        (ambiente.home / "sem-adct.html").write_bytes(body)
        doc = parse_planalto(body)
    semear(ambiente)
    persistir(ambiente, body, copy.deepcopy(doc), meta)
    executar(ambiente)
    entradas = json.loads(NUCLEO_REAL.read_text("utf-8"))
    nomes = {"lei": "LEI", "lei_complementar": "LEI COMPLEMENTAR", "decreto_lei": "DECRETO-LEI",
             "decreto": "DECRETO"}
    tipos = indice_federal._TIPOS_URN
    for e in entradas:
        if e["especie"] == "constituicao":
            e["conferir"] = False
            continue
        especie, n, ano = e["especie"], str(e["numero"]), e["ano"]
        data = f"{ano}-01-01"
        urn = f"urn:lex:br:federal:{tipos[especie]}:{data};{n}"
        # Documentos sintéticos para os demais 48: prova da contagem, não da fonte.
        bruto = (f"<html><h1>{nomes[especie]} Nº {n}, DE 1 DE JANEIRO DE {ano}</h1>"
                 "<p>Art. 1º Texto sintético da contagem.</p></html>").encode()
        url = f"https://www.planalto.gov.br/ccivil_03/teste/{especie}/{ano}/{n}.htm"
        resposta = resposta0098(bruto, url, meta["capturado_em"])
        rw = ambiente.indexar_obra(source_id="planalto", work_key=WorkKey("federal", especie, n, ano),
                                  document=parse_planalto(bruto), body=bruto, url=url, resposta=resposta,
                                  fetched_at=meta["capturado_em"], content_type=resposta.content_type, work_date=data)
        ambiente.conn.execute(
            "INSERT INTO indice_federal(urn, especie, numero, ano, data, prioridade, capture_id, capturado_em) "
            "VALUES (?, ?, ?, ?, ?, 0, ?, ?)", (urn, especie, n, ano, data, rw.capture_id, meta["capturado_em"]))
    ambiente.conn.commit()
    arquivo = indice_federal.NUCLEO_TITULAR
    arquivo.write_text(json.dumps(entradas), encoding="utf-8")
    if not adct_presente:
        assert resumo_conferido(ambiente) == {"capturados": 49, "total": 50, "fracao": 49 / 50}
        assert ambiente.conn.execute("SELECT motivo FROM carga_retencao").fetchone()[0] == "adct_ausente_na_captura"
        return
    assert resumo_conferido(ambiente) == {"capturados": 50, "total": 50, "fracao": 1.0}
    ambiente.conn.execute("UPDATE indice_federal SET capture_id=NULL, capturado_em=NULL WHERE numero='None'")
    ambiente.conn.commit()
    assert resumo_conferido(ambiente) == {"capturados": 49, "total": 50, "fracao": 49 / 50}
    executar(ambiente)
    entradas[0]["conferir"] = True
    arquivo.write_text(json.dumps(entradas), encoding="utf-8")
    assert carga.cobertura(ambiente.conn)["nucleo"]["fracao"] == 49 / 50
