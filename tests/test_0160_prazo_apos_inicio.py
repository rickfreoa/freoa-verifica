"""0160: respostas sintéticas, relógio controlado, sem rede nem home real."""
import http.client
import io
import json
import ssl
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from freoa_verifica import transport as tr
from freoa_verifica.connectors import normas_leg as nl
from freoa_verifica.connectors.base import Unavailable
from freoa_verifica.connectors.challenge import map_transport_error
from freoa_verifica.connectors.guarda import da_chamada
from tests._camara_util import BUSCA, RelogioFalso, Transporte, portao, robots_resp
from tests.test_0093_ua_e_recursos_do_parser import API, API2


CASOS_CRUS = [
    pytest.param(OSError("fechado"), True, 100, tr.PrazoAposInicio, id="P1"),
    pytest.param(TimeoutError("prazo"), False, 100, tr.PrazoAposInicio, id="P2"),
    pytest.param(http.client.IncompleteRead(b"x"), True, 100, tr.PrazoAposInicio, id="P3"),
    pytest.param(ssl.SSLError("fechado"), True, 100, tr.PrazoAposInicio, id="P4"),
    pytest.param(OSError("fechado"), False, 161, tr.PrazoAposInicio, id="P5"),
    pytest.param(OSError("reset"), False, 100, tr.RespostaInvalida, id="P6"),
    *[
        pytest.param(erro, False, agora, tr.RespostaInvalida, id=f"P7-{nome}-{agora}")
        for nome, erro in [
            ("incompleto", http.client.IncompleteRead(b"x")),
            ("chunk", http.client.HTTPException("Tamanho ou extensão de chunk inválido")),
        ]
        for agora in (100, 161)
    ],
]


@pytest.mark.parametrize("erro,expirou,agora,esperado", CASOS_CRUS)
@pytest.mark.parametrize("lento", [False, True], ids=["normal", "P8-lento"])
def test_excecao_crua_apos_inicio(monkeypatch, erro, expirou, agora, esperado, lento):
    monkeypatch.setattr(tr.time, "monotonic", lambda: agora)
    estado = tr._EstadoChamada(
        prazo=160, resposta_iniciada=True, expirou=expirou, lento=lento,
        http=tr.HTTPMetadata(200),
    )
    falha, repetivel = tr._classificar(erro, estado)
    assert type(falha) is (tr.TransporteLento if lento else esperado)
    assert falha.http.status_code == 200
    assert falha.__cause__ is erro
    assert repetivel is False


@pytest.mark.parametrize("erro", [OSError("fechado"), TimeoutError("prazo")])
def test_p9_prazo_sem_inicio_continua_repetivel(monkeypatch, erro):
    monkeypatch.setattr(tr.time, "monotonic", lambda: 100)
    falha, repetivel = tr._classificar(erro, tr._EstadoChamada(prazo=160, expirou=True))
    assert type(falha) is tr.Timeout
    assert falha.http is None
    assert repetivel is True


def captura_interrompida(monkeypatch, url, status, *, etapa="corpo", expirar=True):
    """Dublês sintéticos de conexão/timer: executa o callback real sem threads ou rede."""
    timers = []
    estado = tr._EstadoChamada(prazo=160)
    cabecalho = f"HTTP/1.1 {status} Status\r\nContent-Type: text/plain\r\nContent-Length: 1000\r\n\r\n".encode()

    class Timer:
        def __init__(self, intervalo, callback):
            self.callback = callback
            timers.append(self)

        def start(self):
            pass

        def cancel(self):
            pass

    class Socket:
        def makefile(self, *args):
            return io.BytesIO(cabecalho + b"x")

    resposta = http.client.HTTPResponse(Socket())
    resposta.begin()

    def interromper():
        if expirar:
            timers[0].callback()

    def ler(n):
        interromper()
        raise OSError("soquete fechado durante read1")

    resposta.read1 = ler

    class Conn:
        def __init__(self, *args, **kwargs):
            pass

        def request(self, *args, **kwargs):
            pass

        def getresponse(self):
            estado.resposta_iniciada = True
            estado.cru = bytearray(cabecalho)
            if etapa == "status":
                interromper()
                raise http.client.BadStatusLine("HTTP/1.1 20")
            if etapa == "cabecalhos":
                estado.cru = bytearray(cabecalho[:-2])
                interromper()
            return resposta

        def close(self):
            pass

    monkeypatch.setattr(tr.time, "monotonic", lambda: 100)
    monkeypatch.setattr(tr.threading, "Timer", Timer)
    monkeypatch.setattr(tr, "validate_url", lambda *a, **kw: ("example.com", "/", "192.0.2.1"))
    monkeypatch.setattr(tr, "PinnedHTTPSConnection", Conn)
    with pytest.raises(tr.RespostaInvalida) as capturada:
        tr._fetch_once(
            url, estado=estado, method="GET", body=None, caller_headers={},
            allowed_hosts=frozenset({"example.com"}), allowed_path_prefixes=None,
            allowed_mimes=frozenset({"text/plain"}), max_bytes=2000,
            max_redirects=0, deadline=160,
        )
    return capturada.value, estado


@pytest.mark.parametrize("camara", [False, True], ids=["normas", "camara"])
@pytest.mark.parametrize("status", [200, 503], ids=["P10", "desafio"])
def test_prazo_read1_chega_ao_portao(tmp_path, monkeypatch, camara, status):
    url = BUSCA if camara else API
    erro, estado = captura_interrompida(monkeypatch, url, status)
    p, _, relogio, url, host = preparar(tmp_path, map_transport_error(erro, url), camara)
    with da_chamada(), pytest.raises(Unavailable):
        p.obter(url)
    registro = p.estado.bloqueio_do_host(host, relogio.agora())
    assert registro is not None
    assert registro["classe"] == "transitoria_1h"
    assert p.estado.recursos_bloqueados(host) == {}
    assert type(erro) is tr.PrazoAposInicio
    assert erro.http.status_code == status
    assert tr._classificar(erro, estado)[1] is False


def test_prazo_na_leitura_do_redirecionamento(monkeypatch):
    erro, estado = captura_interrompida(monkeypatch, API, 302)
    assert type(erro) is tr.PrazoAposInicio
    assert erro.http.status_code == 302
    assert erro.saltos == [{"url": API, "status": 302}]
    assert tr._classificar(erro, estado)[1] is False
    assert map_transport_error(erro, API).reason == "transporte_PrazoAposInicio"


@pytest.mark.parametrize("etapa", ["status", "cabecalhos"])
@pytest.mark.parametrize("expirar", [False, True])
def test_leitura_parcial_dos_cabecalhos(monkeypatch, etapa, expirar):
    erro, estado = captura_interrompida(monkeypatch, API, 200, etapa=etapa, expirar=expirar)
    assert type(erro) is (tr.PrazoAposInicio if expirar else tr.RespostaInvalida)
    assert tr._classificar(erro, estado)[1] is False


def prazo():
    tipo = getattr(tr, "PrazoAposInicio", None)
    assert tipo is not None, "falta o tipo próprio da decisão 0160"
    return tipo("prazo", http=tr.HTTPMetadata(200))


@pytest.mark.parametrize("fim", [False, True])
def test_t1_corpo_parcial_prazo_sem_repeticao(monkeypatch, fim):
    agora = [100.0]
    pedidos = []
    class Socket:
        def makefile(self, *a):
            return io.BytesIO(b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: 1000\r\n\r\nx")
    resposta = http.client.HTTPResponse(Socket())
    resposta.begin()
    def ler(n):
        agora[0] = 161.0
        return b"" if fim else b"x"
    resposta.read1 = ler
    class Conn:
        def __init__(self, *a, **kw):
            pass
        def request(self, *a, **kw):
            pedidos.append(a)
        def getresponse(self):
            estado.cru = bytearray(b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: 1000\r\n\r\n")
            return resposta
        def close(self):
            pass
    monkeypatch.setattr(tr.time, "monotonic", lambda: agora[0])
    monkeypatch.setattr(tr, "validate_url", lambda *a, **kw: ("example.com", "/", "192.0.2.1"))
    monkeypatch.setattr(tr, "PinnedHTTPSConnection", Conn)
    estado = tr._EstadoChamada(prazo=160.0)
    with pytest.raises(tr.RespostaInvalida) as exc:
        tr._fetch_once("https://example.com/", estado=estado, method="GET", body=None,
                       caller_headers={}, allowed_hosts=frozenset({"example.com"}),
                       allowed_path_prefixes=None, allowed_mimes=frozenset({"text/plain"}),
                       max_bytes=2000, max_redirects=0, deadline=160.0)
    assert type(exc.value).__name__ == "PrazoAposInicio", str(exc.value)
    assert exc.value.http.status_code == 200
    assert len(pedidos) == 1
    assert tr._classificar(exc.value, estado)[1] is False


def test_t1_timeout_controlador_apos_inicio():
    estado = tr._EstadoChamada()
    estado.resposta_iniciada = True
    estado.http = tr.HTTPMetadata(200)
    erro, repetivel = tr._classificar(tr.Timeout("prazo"), estado)
    assert type(erro).__name__ == "PrazoAposInicio"
    assert isinstance(erro, tr.RespostaInvalida)
    assert erro.http.status_code == 200 and not repetivel


def test_t2_mapeamento():
    erro = map_transport_error(prazo(), API)
    assert erro.reason == "transporte_PrazoAposInicio"
    assert erro.categoria == "resposta_inesperada"
    assert erro.evidencia == {"marcador": "transporte:PrazoAposInicio", "status": 200, "url": API}


def preparar(tmp_path, erro, camara=False):
    relogio = RelogioFalso()
    if camara:
        p, t, _, _ = portao(tmp_path, {BUSCA: erro}, relogio=relogio, exigir_ativacao=False)
        return p, t, relogio, BUSCA, "www.camara.leg.br"
    robots = "https://normas.leg.br/robots.txt"
    t = Transporte(relogio, {robots: robots_resp(robots, "User-agent: *\nDisallow:\n"), API: erro})
    p = nl.NormasPortao(t, home=tmp_path, relogio=relogio)
    return p, t, relogio, API, nl.HOST


@pytest.mark.parametrize("camara", [False, True], ids=["T3-normas", "T4-camara"])
def test_t3_t4_bloqueia_host_uma_hora_e_retoma(tmp_path, camara):
    erro = map_transport_error(prazo(), API)
    p, t, relogio, url, host = preparar(tmp_path, erro, camara)
    with da_chamada(), pytest.raises(Unavailable):
        p.obter(url)
    registro = p.estado.bloqueio_do_host(host, relogio.agora())
    assert registro["classe"] == "transitoria_1h"
    assert datetime.fromisoformat(registro["ate"]) - datetime.fromisoformat(registro["desde"]) == timedelta(hours=1)
    assert url not in p.estado.recursos_bloqueados(host)
    with da_chamada(), pytest.raises(Unavailable):
        p.obter(url)
    assert t.urls.count(url) == 1
    relogio.avancar(3600)
    with da_chamada(), pytest.raises(Unavailable):
        p.obter(url)
    assert t.urls.count(url) == 2


@pytest.mark.parametrize("tipo,mensagem", [
    (tr.RespostaInvalida, "MIME não permitido"),
    (tr.RespostaInvalida, "Content-Type ambíguo"),
    (tr.RespostaInvalida, "Content-Length difere dos bytes recebidos"),
    (tr.RespostaInvalida, "Content-Encoding"),
    (tr.RespostaInvalida, "framing"),
    (tr.TooLarge, "grande"), (tr.TransporteLento, "lento"),
])
def test_t5_demais_erros_preservam_bloqueio(tmp_path, tipo, mensagem):
    erro = map_transport_error(tipo(mensagem, http=tr.HTTPMetadata(200)), API)
    p, t, relogio, url, host = preparar(tmp_path, erro)
    with da_chamada(), pytest.raises(Unavailable):
        p.obter(url)
    registro = p.estado.bloqueio_do_recurso(host, url)
    assert registro["classe"] == "corpo_ou_mime"
    assert registro["motivo"] == "transporte_" + tipo.__name__
    assert registro["ate"] is None
    relogio.avancar(7200)
    with da_chamada(), pytest.raises(Unavailable):
        p.obter(url)
    assert t.urls.count(url) == 1


def registro(**extra):
    return dict(motivo="transporte_RespostaInvalida", classe="corpo_ou_mime",
                categoria="resposta_inesperada", desde="2026-12-21T02:53:31Z", ate=None,
                evidencia={"status": 200, "url": API}) | extra


def portao_vazio(tmp_path):
    return nl.NormasPortao(lambda *a, **kw: pytest.fail("rede proibida"),
                          home=tmp_path, relogio=RelogioFalso())


def test_t6_libera_registra_e_nao_repete(tmp_path):
    p = portao_vazio(tmp_path)
    anterior = registro()
    p.estado.bloquear_recurso(nl.HOST, API, anterior)
    assert p.liberar_recursos_de_prazo("0160, Fable") == [API]
    assert p.estado.recursos_bloqueados(nl.HOST) == {}
    reab = p.estado.reaberturas(nl.HOST)
    assert len(reab) == 1 and reab[0]["anterior"] == anterior
    assert "0160" in reab[0]["revisao"] and "causa não reconstituída" in reab[0]["revisao"]
    assert p.liberar_recursos_de_prazo("0160, Fable") == []


@pytest.mark.parametrize("url,extra", [
    (API, {"desde": "2026-12-23T03:00:00+00:00"}),
    (API, {"desde": "2026-12-24T03:00:00+00:00"}),
    (API, {"motivo": "resposta_inesperada", "evidencia": {"status": 200, "sha256": "a" * 64}}),
    ("https://normas.leg.br/api/public/binario/abc/texto", {}),
    ("https://normas.leg.br/main.9e54abd8eff4fac4.js", {}),
    (API, {"evidencia": {}}), (API, {"evidencia": {"status": 404}}),
    (API, {"classe": "residual"}),
])
def test_t7_nao_libera_fora_do_recorte(tmp_path, url, extra):
    p = portao_vazio(tmp_path)
    anterior = registro(**extra)
    p.estado.bloquear_recurso(nl.HOST, url, anterior)
    assert p.liberar_recursos_de_prazo("0160, Fable") == []
    assert p.estado.recursos_bloqueados(nl.HOST) == {url: anterior}
    assert p.estado.reaberturas(nl.HOST) == []


@pytest.mark.parametrize("decisao", ["", "   ", None])
def test_t8_decisao_necessaria(tmp_path, decisao):
    with pytest.raises(ValueError, match="^decisao_necessaria$"):
        portao_vazio(tmp_path).liberar_recursos_de_prazo(decisao)


@pytest.mark.parametrize("flags,esperado", [
    ([], []), (["--liberar-recursos-de-prazo"], [API]),
    (["--liberar-recursos-de-prazo", "--liberar-recursos-do-parser"], [API, API2]),
])
def test_t9_cli_servico_json(tmp_path, monkeypatch, capsys, flags, esperado):
    from freoa_verifica.cli import main
    from freoa_verifica.service import Verifica
    p = portao_vazio(tmp_path)
    p.estado.bloquear_recurso(nl.HOST, API, registro())
    p.estado.bloquear_recurso(nl.HOST, API2, registro(motivo="resposta_inesperada", desde="2026-11-20T00:00:00Z"))
    p.estado.bloquear_host(nl.HOST, registro(classe="host_persistente"))
    monkeypatch.setattr(Verifica, "_get", lambda *a: SimpleNamespace(portao=lambda: p))
    with pytest.raises(SystemExit) as exc:
        main(["--home", str(tmp_path), "acervo", "abrir-normas-leg", "--decisao", "0160, Fable", *flags, "--json"])
    assert exc.value.code == 0
    saida = json.loads(capsys.readouterr().out)
    assert sorted(saida["recursos_liberados"]) == sorted(esperado)
    assert saida["host_liberado"] and saida["host"]["bloqueio"] is None
    assert set(p.estado.recursos_bloqueados(nl.HOST)) == {API, API2} - set(esperado)


def test_t10_semeadura_preserva_parcial_e_retoma(tmp_path, monkeypatch):
    from freoa_verifica import indice_federal as indice
    from freoa_verifica.store.db import connect
    from tests.test_indice_nucleo import Resolvedor, candidato, entrada
    nucleo = tmp_path / "nucleo.json"
    nucleo.write_text(json.dumps([entrada(i) for i in (1, 2, 3)]), encoding="utf-8")
    monkeypatch.setattr(indice, "NUCLEO_TITULAR", nucleo)
    erro = map_transport_error(prazo(), API)
    conn = connect(tmp_path / "indice.sqlite3")
    try:
        r = Resolvedor([candidato("urn:lex:br:federal:lei:2020-01-01;1"), erro])
        resumo = indice.semear_nucleo(conn, r)
        assert resumo.falhas == (("ato 2", "unavailable:transporte_PrazoAposInicio"), ("ato 3", "nao_tentado"))
        assert resumo.semeados == 1 and not resumo.completo
    finally:
        conn.close()
    conn = connect(tmp_path / "indice.sqlite3")
    try:
        assert [i.numero for i in indice.proximos(conn, 10)] == ["1"]
        r = Resolvedor()
        resumo = indice.semear_nucleo(conn, r)
        assert resumo.completo and resumo.presentes == 1 and resumo.semeados == 2
        assert [c["numero"] for c in r.chamadas] == [2, 3]
    finally:
        conn.close()
