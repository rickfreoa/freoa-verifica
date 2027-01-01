"""0170: eventos sintéticos HTTP/1.0; sem navegador real, rede ou captura externa.

Gerador: entregar_traco_r4, com valores inventados para provar recusa e precedência.
"""

import pytest

from freoa_verifica import transport as t
from freoa_verifica.assistida import ambiente as a
from freoa_verifica.assistida import automatizada as n
from freoa_verifica.connectors.base import Unavailable
from freoa_verifica.connectors.guarda import da_chamada
from freoa_verifica.connectors.planalto import PlanaltoConnector
from freoa_verifica.orcamento_planalto import Orcamento
from tests.test_navegador_0098 import URL, adapter, entregar_traco_r4, request
from tests.test_transport_assistida_0089 import eventos, fluxo, pedido, perfil


STATUS = (403, 404, 410, 429)
ROBOTS = "https://www.planalto.gov.br/robots.txt"


def resposta(status, corpo=b"Not Found", *, url=URL, campos=None, **kw):
    """Adaptador e porta reais, mensagens sintéticas; sempre libera a sessão."""
    ad = adapter()
    ad.perfil = n.perfil_para(url)
    ad.sessao.perfil = ad.perfil.porta
    ad.abrir_navegacao(url, "cdp")
    try:
        request(ad, url=url)
        entregar_traco_r4(
            ad, status=status, protocolo="http/1.0", corpo=corpo,
            campos={"connection": "close", "content-length": str(len(corpo)),
                    "server": "sintetico", **(campos or {})}, **kw)
        return ad.resultado()
    finally:
        if status != 200 and not (url == ROBOTS and status == 404):
            assert all(c.admitida is None for c in ad.pedidos.values())
            assert all(c.porta._resultado is None for c in ad.pedidos.values())
        ad.descartar()
        assert ad.sessao._memoria == 0


@pytest.mark.parametrize("status", STATUS)
@pytest.mark.parametrize("corpo,motivo", [
    (b"Not Found", "HTTP"), (b"", "HTTP"),
    (b"<html>captcha g-recaptcha</html>", "DESAFIO_NAVEGADOR"),
    (b"\xff\xfe\x00", "INTERPRETACAO_ASSISTIDA_INVALIDA"),
])
def test_documento_recusado(status, corpo, motivo):
    esperado = f"HTTP_{status}" if motivo == "HTTP" else motivo
    with pytest.raises(a.RecusaSessao, match=f"^{esperado}$"):
        resposta(status, corpo)


@pytest.mark.parametrize("status", [200, 201, 401, 500, 503])
def test_outros_status_continuam_exigindo_tipo(status):
    with pytest.raises(a.RecusaSessao, match="^CONTENT_TYPE_ASSISTIDO_INVALIDO$"):
        resposta(status)


@pytest.mark.parametrize("status", STATUS)
@pytest.mark.parametrize("tipo", ["text/html\ntext/html", "text/html; charset=rot_13", ""])
def test_tipo_presente_invalido_nao_ganha_excecao(status, tipo):
    with pytest.raises(a.RecusaSessao, match="^CONTENT_TYPE_ASSISTIDO_INVALIDO$"):
        resposta(status, campos={"content-type": tipo})


def test_tipo_valido_continua_recusando_status():
    with pytest.raises(a.RecusaSessao, match="^HTTP_404$"):
        resposta(404, campos={"content-type": "text/html; charset=utf-8"})


@pytest.mark.parametrize("status", STATUS)
def test_desafio_em_cabecalho_prevalece(status):
    with pytest.raises(a.RecusaSessao, match="^DESAFIO_NAVEGADOR$"):
        resposta(status, campos={"cf-mitigated": "challenge"})


@pytest.mark.parametrize("response,motivo", [
    ({"fromDiskCache": True}, "ORIGEM_ASSISTIDA_SEM_PROVA"),
    ({"securityState": "insecure"}, "TLS_OU_STATUS_ASSISTIDO_INVALIDO"),
    ({"remoteIPAddress": "127.0.0.1"}, "IP_ASSISTIDO_RECUSADO"),
    ({"status": 200}, "RESPOSTA_FETCH_NAVEGADOR_DIVERGENTE"),
])
def test_provas_antes_do_status(response, motivo):
    with pytest.raises(a.RecusaSessao, match=f"^{motivo}$"):
        resposta(404, response=response)


def test_fetch_extra_divergentes():
    with pytest.raises(a.RecusaSessao, match="^RESPOSTA_FETCH_NAVEGADOR_DIVERGENTE$"):
        resposta(404, fetch_campos={"connection": "close", "content-length": "9", "server": "outro"})


@pytest.mark.parametrize("extra_antes", [True, False])
def test_status_fetch_extra_divergentes(monkeypatch, extra_antes):
    from tests import test_navegador_0098 as gerador

    original = gerador.eventos
    def divergentes(*args, **kw):
        evs = original(*args, **kw)
        extra = next(e.dados for e in evs if e.metodo == "responseReceivedExtraInfo")
        extra["statusCode"] = 410
        return evs
    monkeypatch.setattr(gerador, "eventos", divergentes)
    with pytest.raises(a.RecusaSessao, match="^RESPOSTA_FETCH_NAVEGADOR_DIVERGENTE$"):
        resposta(404, extra_antes=extra_antes)


@pytest.mark.parametrize("campos,motivo", [
    ({"content-length": "8"}, "CONTENT_LENGTH_ASSISTIDO_DIVERGENTE"),
    ({"cache-control": "private"}, "PERSONALIZACAO_ASSISTIDA_RECUSADA"),
    ({"vary": "Cookie"}, "PERSONALIZACAO_ASSISTIDA_RECUSADA"),
])
def test_framing_e_personalizacao_antes_do_status(campos, motivo):
    with pytest.raises(a.RecusaSessao, match=f"^{motivo}$"):
        resposta(404, campos=campos)


@pytest.mark.parametrize("status,motivo", [
    (403, "ROBOTS_HTTP_403"), (429, "ROBOTS_HTTP_429"), (410, "STATUS_NAVEGADOR_RECUSADO"),
])
def test_robots_recusado(status, motivo):
    with pytest.raises(a.RecusaSessao, match=f"^{motivo}$"):
        resposta(status, url=ROBOTS)


def test_robots404_administrativo_inalterado():
    r = resposta(404, b"\xff\xfe\x00", url=ROBOTS)
    assert r.status == 404 and r.body == b""
    assert r.navegador_automatizado["corpo_descartado"] is True


def test_passiva_inalterada():
    s = t.SessaoPortaAssistida(perfil(), navegador="Brave 1")
    p = pedido()
    try:
        evs = eventos(p, status=404, protocolo="http/1.0", body=b"Not Found",
                      headers={"Content-Type": None, "connection": "close", "server": "sintetico"})
        extra = next(e.dados for e in evs if e.metodo == "responseReceivedExtraInfo")
        extra["headersText"] = extra["headersText"].replace("HTTP/1.1", "HTTP/1.0")
        with pytest.raises(t.RespostaInvalida, match="^CONTENT_TYPE_ASSISTIDO_INVALIDO$"):
            fluxo(s, p, evs)
        assert s._admitidas == 0
    finally:
        s.encerrar()
    assert s._memoria == 0


@pytest.fixture
def con(tmp_path, monkeypatch):
    monkeypatch.setenv("FV_HOME", str(tmp_path))
    monkeypatch.setenv("FV_OFFLINE", "0")
    monkeypatch.delenv("FV_READ_ONLY", raising=False)
    n.config_gravar(tmp_path, True)
    c = PlanaltoConnector()
    c.home = tmp_path
    return c


@pytest.mark.parametrize("status", [404, 410])
def test_conector_avanca_so_ausencia(con, monkeypatch, status):
    pedidos = []
    def executar(url, **kw):
        pedidos.append(url)
        if len(pedidos) == 1:
            return resposta(status, url=url)
        return resposta(200, b"<html>Documento sintetico</html>", url=url,
                        campos={"content-type": "text/html; charset=utf-8"})
    monkeypatch.setattr(n, "executar", executar)
    obtida = con.fetch(con.resolve("LEI:10931:2004"))
    assert [u.rsplit("/", 1)[-1] for u in pedidos] == ["l10931.htm", "l10.931.htm"]
    assert obtida.final_url == pedidos[1] and obtida.status == 200


@pytest.mark.parametrize("status,robots,motivo", [
    (403, False, "http_403"), (429, False, "http_429"),
    (403, True, "STATUS_NAVEGADOR_RECUSADO"), (429, True, "STATUS_NAVEGADOR_RECUSADO"),
    (410, True, "STATUS_NAVEGADOR_RECUSADO"),
])
def test_conector_nao_avanca_recusa(con, monkeypatch, status, robots, motivo):
    pedidos = []
    def executar(url, **kw):
        pedidos.append(url)
        return resposta(status, url=ROBOTS if robots else url)
    monkeypatch.setattr(n, "executar", executar)
    with da_chamada() as guarda:
        with pytest.raises(Unavailable, match=f"^{motivo}$"):
            con.fetch(con.resolve("LEI:10931:2004"))
        assert len(pedidos) == 1
        if status in (403, 429):
            assert set(guarda.bloqueios) == {"www.planalto.gov.br"}
            with pytest.raises(Unavailable, match=f"^{motivo}$"):
                con.fetch(con.resolve("LEI:6404:1976"))
            assert len(pedidos) == 1


@pytest.mark.parametrize("status", [403, 429, 404])
def test_carga_recebe_status_conferido(con, monkeypatch, status):
    from freoa_verifica.carga import carregar
    from freoa_verifica.service import Verifica
    from tests.test_carga import semear0098

    pedidos = []
    def executar(url, **kw):
        pedidos.append(url)
        return resposta(status, url=url)
    monkeypatch.setattr(n, "executar", executar)
    with Verifica(home=con.home) as svc:
        semear0098(svc, "10931", ano=2004, data="2004-08-02")
        o = Orcamento(con.home / "orcamento.json")
        r = carregar(svc, svc.conn, o, "leis", dormir=lambda _: None)
        assert r.capturados == 0
        assert svc.conn.execute("SELECT count(*) FROM capture").fetchone()[0] == 0
        if status in (403, 429):
            assert r.interrompido == "disjuntor"
            assert o.permitir("carga").motivo == "disjuntor"
            assert len(pedidos) == 1
        else:
            assert r.interrompido is None and r.retidos == 1
            assert r.retencoes[0]["motivo"] == "ausente_na_fonte"
            assert [u.rsplit("/", 1)[-1] for u in pedidos] == ["l10931.htm", "l10.931.htm"]
