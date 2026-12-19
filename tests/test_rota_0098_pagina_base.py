"""Regressões 9.3a; eventos e documentos sintéticos, sem rede."""

import pytest
import io
import time
from contextlib import nullcontext
from types import SimpleNamespace

from freoa_verifica import transport as t
from freoa_verifica.assistida import automatizada as n
from freoa_verifica.assistida import ambiente as a
from freoa_verifica.connectors import planalto as p
from freoa_verifica.connectors.base import Candidate, Unavailable
from tests.test_navegador_0098 import adapter, request, entregar, URL, BODY
from tests.assistida_0089_util import CanalSintetico, VigiaSintetico


@pytest.mark.parametrize("status,motivo", [
    (404, "http_404"), (410, "http_410"), (403, "http_403"), (429, "http_429"),
    (500, "STATUS_NAVEGADOR_RECUSADO"), (302, "STATUS_NAVEGADOR_RECUSADO"),
])
@pytest.mark.parametrize("desafio", [False, True])
def test_status_observado_sem_captura(monkeypatch, status, motivo, desafio):
    ad = adapter()
    def executar(*args, **kwargs):
        request(ad)
        entregar(ad, status=status, body=b"<html>captcha g-recaptcha</html>" if desafio else BODY)
        return ad.resultado()
    monkeypatch.setattr(n, "executar", executar)
    try:
        with pytest.raises(Unavailable) as exc:
            t.capturar_navegador(URL)
        # Redirect é recusado na pausa; seu corpo nem chega ao detector.
        assert exc.value.reason == ("DESAFIO_NAVEGADOR" if desafio and status != 302 else motivo)
        assert all(c.admitida is None for c in ad.pedidos.values())
        if status == 302:
            assert not any(c["method"] == "Fetch.getResponseBody" for c in ad.canal.comandos)
    finally:
        ad.descartar()


def test_texto_livre_nao_fabrica_status():
    ad = adapter()
    try:
        # Sem resposta observada, nem uma mensagem plausível é fonte de status.
        ad._recusar(URL, "HTTPStatusError", "HTTP_404")
        assert ad.motivos_recusas[-1][1] == "STATUS_NAVEGADOR_RECUSADO"
    finally:
        ad.descartar()


@pytest.mark.parametrize("status", [410, 403, 429])
def test_status_de_robots_nao_vira_ausencia_do_documento(monkeypatch, status):
    ad = adapter()
    url = "https://www.planalto.gov.br/robots.txt"
    ad.perfil = n.perfil_para(url)
    ad.sessao.perfil = ad.perfil.porta
    ad.abrir_navegacao(url, "cdp")
    def executar(*args, **kwargs):
        request(ad, url=url)
        entregar(ad, status=status, body=b"Indisponivel",
                 headers={"Content-Type": "text/plain; charset=utf-8"})
        return ad.resultado()
    monkeypatch.setattr(n, "executar", executar)
    try:
        with pytest.raises(Unavailable, match="^STATUS_NAVEGADOR_RECUSADO$"):
            t.capturar_navegador(URL)
        assert all(c.admitida is None for c in ad.pedidos.values())
    finally:
        ad.descartar()


@pytest.fixture
def con(tmp_path, monkeypatch):
    n.config_gravar(tmp_path, True)
    connector = p.PlanaltoConnector()
    connector.home = tmp_path
    monkeypatch.setattr(p, "connector_fetch", lambda *a, **kw: pytest.fail("HTTP direto"))
    return connector


def candidata(urls):
    return Candidate("planalto", "sintetica", "sintetica", urls[0], metadata={"urls": urls})


@pytest.mark.parametrize("ausencia", ["http_404", "http_410"])
def test_lsa_avanca_so_ausencia(con, monkeypatch, ausencia):
    chamadas = []
    ad = adapter()
    try:
        request(ad)
        entregar(ad)
        resposta = ad.resultado()
        def capturar(url, **kw):
            chamadas.append(url)
            if len(chamadas) == 1:
                raise Unavailable(ausencia)
            return resposta
        monkeypatch.setattr(t, "capturar_navegador", capturar)
        obtida = con.fetch(con.resolve("LEI:6404:1976"))
        assert obtida.body == BODY
        assert chamadas == [
            "https://www.planalto.gov.br/ccivil_03/leis/l6404consol.htm",
            "https://www.planalto.gov.br/ccivil_03/leis/l6404.htm",
        ]
    finally:
        ad.descartar()


@pytest.mark.parametrize("motivo", ["http_403", "http_429", "DESAFIO_NAVEGADOR",
                                    "STATUS_NAVEGADOR_RECUSADO", "RESET_NAVEGADOR"])
def test_recusa_encerra_sem_segunda(con, monkeypatch, motivo):
    chamadas = []
    def capturar(url, **kw):
        chamadas.append(url)
        raise Unavailable(motivo)
    monkeypatch.setattr(t, "capturar_navegador", capturar)
    with pytest.raises(Unavailable, match=motivo):
        con.fetch(con.resolve("LEI:6404:1976"))
    assert chamadas == ["https://www.planalto.gov.br/ccivil_03/leis/l6404consol.htm"]


@pytest.mark.parametrize("motivo", ["http_404", "http_410"])
def test_ausentes_teto_quatro_sem_repeticao(con, monkeypatch, motivo):
    urls = [f"https://www.planalto.gov.br/ccivil_03/leis/l{i}.htm" for i in range(6)]
    chamadas = []
    def capturar(url, **kw):
        chamadas.append(url)
        raise Unavailable(motivo)
    monkeypatch.setattr(t, "capturar_navegador", capturar)
    with pytest.raises(Unavailable, match="^http_404$"):
        con.fetch(candidata([urls[0], urls[0], *urls[1:]]))
    assert chamadas == urls[:4]


def test_sem_pagina_base_nao_pede_compilada(con, monkeypatch):
    monkeypatch.setattr(t, "capturar_navegador", lambda *a, **kw: pytest.fail("pediu compilada"))
    with pytest.raises(Unavailable, match="pagina_base_sem_candidata"):
        con.fetch(candidata(["https://www.planalto.gov.br/ccivil_03/leis/l1compilada.htm",
                            "https://www.planalto.gov.br/ccivil_03/leis/l1compilado.htm"]))


@pytest.mark.parametrize("prefixo", ["leis/l6404", "constituicao/constituicao"])
@pytest.mark.parametrize("sufixo", [
    "comp%69lada.htm", "compilad%61.htm", "compilada%2ehtm",
    "comp%69lado.htm", "compilad%6f.htm", "compilado%2Ehtm",
    "%43oMpIlAdA.HtM", "%63OMPILADO.HTM",
    "".join(f"%{ord(c):02x}" for c in "compilada.htm"),
    "".join(f"%{ord(c):02X}" for c in "compilado.htm"),
])
def test_compilada_codificada_nao_chega_ao_transporte(con, monkeypatch, prefixo, sufixo):
    monkeypatch.setattr(t, "capturar_navegador", lambda *a, **kw: pytest.fail("pediu compilada"))
    url = f"https://www.planalto.gov.br/ccivil_03/{prefixo}{sufixo}"
    with pytest.raises(Unavailable, match="^pagina_base_sem_candidata$"):
        con.fetch(candidata([url]))


@pytest.mark.parametrize("status", [403, 429])
@pytest.mark.parametrize("operacao", ["health", "fetch_sucessivos"])
def test_recusa_observada_bloqueia_sondas_da_operacao(con, monkeypatch, status, operacao):
    from freoa_verifica.connectors.guarda import da_chamada

    chamadas = []
    def executar(url, **kw):
        chamadas.append(url)
        ad = adapter()
        try:
            ad.perfil = n.perfil_para(url)
            ad.sessao.perfil = ad.perfil.porta
            ad.abrir_navegacao(url, "cdp")
            request(ad, url=url)
            entregar(ad, status=status)
            return ad.resultado()
        finally:
            ad.descartar()
    monkeypatch.setattr(n, "executar", executar)
    primeira = "https://www.planalto.gov.br/ccivil_03/leis/l6404consol.htm"
    with da_chamada():
        if operacao == "health":
            report = con.health()
            assert len(report.probes) == 3
            assert all(probe.status == "unavailable" for probe in report.probes)
            assert all(probe.detail == f"http_{status}" for probe in report.probes)
        else:
            for chave in ["LEI:6404:1976", "CF:1988", "DECRETO:11129:2022"]:
                with pytest.raises(Unavailable, match=f"^http_{status}$"):
                    con.fetch(con.resolve(chave))
    assert chamadas == [primeira]


def test_candidata_malformada_so_e_avaliada_na_sua_vez(con, monkeypatch):
    chamadas = []
    def capturar(url, **kw):
        chamadas.append(url)
        raise Unavailable("http_404")
    monkeypatch.setattr(t, "capturar_navegador", capturar)
    with pytest.raises(Unavailable, match="URL_NAVEGADOR_RECUSADA"):
        con.fetch(candidata([URL, "https://[invalido/ccivil_03/lei.htm"]))
    assert chamadas == [URL]


def test_sonda_negativa_usa_candidatas_base(con, monkeypatch):
    chamadas = []
    def capturar(url, **kw):
        chamadas.append(url)
        raise Unavailable("http_404")
    monkeypatch.setattr(t, "capturar_navegador", capturar)
    report = con.health()
    negativo = next(probe for probe in report.probes if probe.name == "negativo")
    assert negativo.status == "ok"
    assert "https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/lei/l999999.htm" in chamadas
    assert not any(url.endswith(("compilado.htm", "compilada.htm")) for url in chamadas)


@pytest.mark.parametrize("key,url", [
    ("DECRETO:11129:2022", "https://www.planalto.gov.br/ccivil_03/_ato2019-2022/2022/decreto/d11129.htm"),
    ("DECRETO:1:2019", "https://www.planalto.gov.br/ccivil_03/_ato2019-2022/2019/decreto/d1.htm"),
    ("DECRETO:1:2023", "https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2023/decreto/d1.htm"),
    ("DECRETO:1:2027", "https://www.planalto.gov.br/ccivil_03/_ato2027-2030/2027/decreto/d1.htm"),
    ("LEI:10931:2004", "https://www.planalto.gov.br/ccivil_03/_ato2004-2006/2004/lei/l10.931.htm"),
    ("CF:1988", "https://www.planalto.gov.br/ccivil_03/constituicao/constituicao.htm"),
])
def test_candidatas_novas(key, url):
    cand = p.PlanaltoConnector().resolve(key)
    assert cand is not None
    assert url in cand.metadata["urls"]


@pytest.mark.parametrize("segunda", ["permitida", "robots_veda", "url_invalida"])
def test_duas_tentativas_com_transporte_robots_e_taxa(con, monkeypatch, segunda):
    """Só processo/SO e mensagens CDP são dublês; caminho de captura é real."""
    agora = [time.monotonic() - 10]
    pedidos = []
    real_adapter = n.AdaptadorNavegador
    monkeypatch.setattr(n, "TAXA", n.TaxaNavegador(
        relogio=lambda: agora[0], dormir=lambda dt: agora.__setitem__(0, agora[0] + dt)))
    monkeypatch.setattr(a, "navegador_instalado", lambda _: ("brave", con.home / "brave.exe"))
    monkeypatch.setattr(a, "conferir_politicas", lambda _: None)
    monkeypatch.setattr(a, "proteger_diretorio", lambda _: None)
    monkeypatch.setattr(a, "lock_sessao", lambda _: nullcontext())
    perfis = []
    def preparar(home):
        path = home / f"perfil-{len(perfis)}"
        (path / "Default").mkdir(parents=True)
        perfis.append(path)
        return path
    monkeypatch.setattr(a, "preparar_diretorio", preparar)
    def vigia(path, exe):
        v = VigiaSintetico()
        v.perfil, v.navegador = path, exe
        return v
    monkeypatch.setattr(a, "Vigilancia", vigia)
    monkeypatch.setattr(a, "ObservadorWindows", lambda _: SimpleNamespace(fechar=lambda: None))
    monkeypatch.setattr(a, "lancar_pipe", lambda *args, **kw: (
        SimpleNamespace(args=[]), io.BytesIO(), io.BytesIO()))
    monkeypatch.setattr(n, "EncerramentoAtivo", lambda _: SimpleNamespace(
        fechar=lambda: None, limpar=lambda *args: None, limpeza_pendente=False, diagnostico=None))
    canal = CanalSintetico()
    canal.iniciar = canal.fechar = lambda: None
    monkeypatch.setattr(n, "CanalPipe", lambda *args: canal)
    monkeypatch.setattr(n, "componentes_admitidos", lambda *args: set())
    monkeypatch.delenv("FV_0098_DIAGNOSTICO_CDP", raising=False)
    def adaptador(perfil, sessao, canal, vigia):
        from tests.test_navegador_0098 import NATIVO
        from freoa_verifica.assistida.cdp import Alvo
        ad = real_adapter(perfil, sessao, canal, vigia, relogio=lambda: agora[0])
        ad.fase = 3
        ad.ua = n.user_agent_do_modo("navegador_identificado", ua_nativo=NATIVO)
        ad.alvos["cdp"] = Alvo("aba", "page", "", True, "raiz", URL)
        ad.autoattach_enviado = True
        ad.iniciar = lambda: None
        cursor = [len(canal.comandos)]
        def passo():
            agora[0] += 0.001
            if cursor[0] >= len(canal.comandos):
                return
            cmd = canal.comandos[cursor[0]]
            cursor[0] += 1
            if cmd["id"] not in ad.pendentes:
                return
            metodo = cmd["method"]
            resultado = ({"targetInfos": []} if metodo == "Target.getTargets" else
                         {"frameId": "raiz"} if metodo == "Page.navigate" else {})
            ad.processar({"id": cmd["id"], "result": resultado})
            if metodo == "Page.navigate":
                url = cmd["params"]["url"]
                pedidos.append((url, agora[0]))
                rid = "robots" if url.endswith("robots.txt") else "pedido"
                request(ad, url=url, rid=rid)
                if rid == "robots":
                    body = (b"User-agent: *\nDisallow: /" if segunda == "robots_veda" and len(perfis) == 2
                            else b"User-agent: *\nAllow: /\n")
                    entregar(ad, rid=rid, body=body, headers={"Content-Type": "text/plain; charset=utf-8"})
                else:
                    entregar(ad, status=404 if len(perfis) == 1 else 200)
                ad.processar({"sessionId": "cdp", "method": "Page.loadEventFired", "params": {}})
        ad.passo = passo
        return ad
    monkeypatch.setattr(n, "AdaptadorNavegador", adaptador)
    urls = ["https://www.planalto.gov.br/ccivil_03/leis/l6404consol.htm",
            "https://www.planalto.gov.br/ccivil_03/leis/l6404.htm"]
    if segunda == "url_invalida":
        urls[1] = "https://example.org/ccivil_03/leis/l6404.htm"
    if segunda == "permitida":
        resp = con.fetch(candidata(urls))
        assert resp.final_url == urls[1]
        assert resp.status == 200 and resp.body == BODY
    else:
        with pytest.raises(Unavailable, match="ROBOTS_NAVEGADOR_VEDA" if segunda == "robots_veda"
                           else "URL_NAVEGADOR_RECUSADA"):
            con.fetch(candidata(urls))
    documentos = [(url, instante) for url, instante in pedidos if not url.endswith("robots.txt")]
    assert [url for url, _ in documentos] == (urls if segunda == "permitida" else urls[:1])
    assert len(pedidos) == {"permitida": 4, "robots_veda": 3, "url_invalida": 2}[segunda]
    assert all(depois[1] - antes[1] >= 2 for antes, depois in zip(pedidos, pedidos[1:]))
    if segunda == "permitida":
        assert documentos[1][1] - documentos[0][1] >= 4


@pytest.mark.parametrize("status", [403, 429])
@pytest.mark.parametrize("operacao", ["health", "fetch_sucessivos"])
@pytest.mark.parametrize("desafio", [False, True])
def test_recusa_robots_bloqueia_operacao(con, monkeypatch, status, operacao, desafio):
    """Eventos sintéticos; adaptador, transporte e guarda reais, sem rede."""
    from freoa_verifica.connectors.guarda import da_chamada

    chamadas = []
    motivo = "DESAFIO_NAVEGADOR" if desafio else "STATUS_NAVEGADOR_RECUSADO"
    categoria = "ambiental_desafio" if desafio else "recusa_identificado"

    def executar(url, **kw):
        chamadas.append(url)
        ad = adapter()
        robots = "https://www.planalto.gov.br/robots.txt"
        try:
            ad.perfil = n.perfil_para(robots)
            ad.sessao.perfil = ad.perfil.porta
            ad.abrir_navegacao(robots, "cdp")
            request(ad, url=robots)
            entregar(ad, status=status,
                     body=b"captcha g-recaptcha" if desafio else b"Indisponivel",
                     headers={"Content-Type": "text/plain; charset=utf-8"})
            assert all(c.admitida is None for c in ad.pedidos.values())
            return ad.resultado()
        finally:
            ad.descartar()

    monkeypatch.setattr(n, "executar", executar)
    with da_chamada() as guarda:
        if operacao == "health":
            report = con.health()
            assert len(report.probes) == 3
            assert all(probe.status == "unavailable" for probe in report.probes)
            assert all(probe.detail == motivo for probe in report.probes)
        else:
            for chave in ["LEI:6404:1976", "CF:1988", "DECRETO:11129:2022"]:
                with pytest.raises(Unavailable, match=f"^{motivo}$"):
                    con.fetch(con.resolve(chave))
        assert chamadas == ["https://www.planalto.gov.br/ccivil_03/leis/l6404consol.htm"]
        assert set(guarda.bloqueios) == {"www.planalto.gov.br"}
        assert guarda.bloqueios["www.planalto.gov.br"].categoria == categoria
        assert guarda.requisicoes == 1
