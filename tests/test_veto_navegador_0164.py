"""0164: eventos CDP sintéticos; gerador local, sem rede ou Chromium real."""

import json

import pytest

from freoa_verifica.assistida import ambiente as a
from freoa_verifica.assistida import automatizada as n
from tests.assistida_0089_util import request as observar
from tests.test_navegador_0098 import BODY, URL, adapter, entregar, pausa_pedido, request


MOTIVO = "PEDIDO_NAVEGADOR_SEM_DECISAO_OBSERVADO_NAO_DECIDIDO"


@pytest.fixture
def ad():
    instancia = adapter()
    request(instancia)
    entregar(instancia)
    yield instancia
    instancia.descartar()


def evento(ad, metodo, rid="misto", sid="cdp", **dados):
    ad.processar({"method": "Network." + metodo, "sessionId": sid,
                  "params": {"requestId": rid, **dados}})


def misto(ad, rid="misto", sid="cdp", **dados):
    observar(ad, rid=rid, sid=sid, url="http://example.org/segredo.css", tipo="Stylesheet", **dados)


def falhar(ad, rid="misto", sid="cdp", motivo="mixed-content"):
    evento(ad, "loadingFailed", rid, sid, blockedReason=motivo, canceled=False)


def recusar(ad):
    with pytest.raises(a.RecusaSessao, match="^" + MOTIVO + "$"):
        ad.resultado()


def linhas(path, evento):
    return [l for l in map(json.loads, path.read_text(encoding="utf-8").splitlines())
            if l["evento"] == evento]


@pytest.mark.parametrize("quantidade", [1, 2])
def test_veto_estreito_admite_e_nao_altera_recibo(ad, quantidade):
    original = ad.resultado()
    for i in range(quantidade):
        misto(ad, rid=f"misto{i}")
        falhar(ad, rid=f"misto{i}")
    pausa_pedido(ad, rid="sub", resourceType="Image", request={"url": URL + ".png", "method": "GET"})
    assert ad.resultado() == original


@pytest.mark.parametrize("motivo", ["csp", "origin", "other", "inspector", None,
    "subresource-filter", "content-type", "coep-frame-resource-needs-coep-header",
    "coop-sandboxed-iframe-cannot-navigate-to-coop-page", "corp-not-same-origin",
    "corp-not-same-origin-after-defaulted-to-same-origin-by-coep", "corp-not-same-site",
    "sri-message-signature-mismatch", "Mixed-Content", "segredo"])
def test_outros_motivos_recusam(ad, motivo):
    misto(ad)
    falhar(ad, motivo=motivo)
    recusar(ad)


@pytest.mark.parametrize("caso", ["https", "sem_falha", "falha_antes", "repetido", "redirect",
                                  "extra_antes", "extra_depois"])
def test_condicoes_indispensaveis(ad, caso):
    if caso == "falha_antes":
        falhar(ad)
    if caso == "https":
        observar(ad, rid="misto", url=URL + ".css", tipo="Stylesheet")
    else:
        misto(ad, **({"redirectResponse": {}} if caso == "redirect" else {}))
    if caso == "repetido":
        misto(ad)
    if caso == "extra_antes":
        evento(ad, "requestWillBeSentExtraInfo", headers={})
    if caso not in {"sem_falha", "falha_antes"}:
        falhar(ad)
    if caso == "extra_depois":
        evento(ad, "requestWillBeSentExtraInfo", headers={})
    recusar(ad)


def test_documento_mantem_recusa(ad):
    with pytest.raises(a.RecusaSessao, match="MULTIPLOS_DOCUMENTOS_NAVEGADOR"):
        observar(ad, rid="misto", url="http://example.org/", tipo="Document")


@pytest.mark.parametrize("metodo", ["responseReceived", "responseReceivedExtraInfo",
    "responseReceivedEarlyHints", "dataReceived", "loadingFinished"])
def test_resposta_apos_veto_continua_fatal(ad, metodo):
    misto(ad)
    falhar(ad)
    with pytest.raises(a.RecusaSessao, match="RESPOSTA_ANTES_DA_DECISAO"):
        evento(ad, metodo)


@pytest.mark.parametrize("sid", ["secundario", "componente"])
def test_sessao_diferente_nao_recebe_excecao(ad, sid):
    # Sessão já contida: isola a guarda de pedido da guarda anterior de alvo.
    if sid == "secundario":
        ad.alvos_secundarios[sid] = "alvo"
        ad.alvos_contidos.add("alvo")
    else:
        ad.componentes_contidos.add(sid)
    misto(ad, sid=sid)
    falhar(ad, sid=sid)
    recusar(ad)


@pytest.mark.parametrize("outro_pendente", [False, True])
def test_estado_cumulativo_robots_documento(outro_pendente):
    ad = adapter()
    try:
        ad.abrir_navegacao("https://www.planalto.gov.br/robots.txt", "cdp")
        misto(ad)
        falhar(ad)
        ad.abrir_navegacao(URL, "cdp")
        request(ad)
        entregar(ad)
        if outro_pendente:
            misto(ad, rid="outro")
            recusar(ad)
        else:
            assert ad.resultado().body == BODY
    finally:
        ad.descartar()


@pytest.mark.parametrize("quantidade", [1, 40])
def test_diagnostico_recusa_limitado_sem_identificadores(ad, tmp_path, quantidade):
    path = tmp_path / "cdp.jsonl"
    for i in range(quantidade):
        misto(ad, rid=f"segredo{i}")
        falhar(ad, rid=f"segredo{i}", motivo="csp")
    ad.diagnostico = n.DiagnosticoCDP(path)
    recusar(ad)
    detalhes = linhas(path, "pedido.nao_decidido")
    assert len(detalhes) == min(quantidade, 32)
    for linha in detalhes:
        assert linha.pop("monotonic_s") >= 0
        assert linha == {"evento": "pedido.nao_decidido", "esquema": "http", "tipo": "Stylesheet",
                         "will_be_sent": True, "extra_info": False, "loading_failed": True,
                         "canceled": False, "blocked_reason": "csp", "etapa": "documento"}
    assert "segredo" not in path.read_text(encoding="utf-8")


def test_diagnostico_sucesso(ad, tmp_path):
    misto(ad)
    falhar(ad)
    path = tmp_path / "cdp.jsonl"
    ad.diagnostico = n.DiagnosticoCDP(path)
    assert ad.resultado().body == BODY
    detalhe, = linhas(path, "pedido.vetado_pelo_navegador")
    assert detalhe.pop("monotonic_s") >= 0
    assert detalhe == {"evento": "pedido.vetado_pelo_navegador", "contagem": 1}


@pytest.mark.parametrize("sucesso", [False, True])
def test_erro_gravacao_nao_altera_desfecho(ad, tmp_path, sucesso):
    misto(ad)
    falhar(ad, motivo="mixed-content" if sucesso else "csp")
    ad.diagnostico = n.DiagnosticoCDP(tmp_path / "ausente" / "cdp.jsonl")
    if sucesso:
        assert ad.resultado().body == BODY
    else:
        recusar(ad)


@pytest.mark.parametrize("antes", [False, True])
def test_fetch_nao_e_contado_como_veto_do_navegador(ad, tmp_path, antes):
    def pausar():
        pausa_pedido(ad, rid="pausa", networkId="misto", resourceType="Stylesheet",
                     request={"url": "http://example.org/segredo.css", "method": "GET"})
    if antes:
        pausar()
    misto(ad)
    falhar(ad)
    if not antes:
        pausar()
    path = tmp_path / "cdp.jsonl"
    ad.diagnostico = n.DiagnosticoCDP(path)
    assert ad.resultado().body == BODY
    assert not path.exists()


@pytest.mark.parametrize("esquema", ["https", "data", "blob", "file", "about", "segredo", ""])
def test_esquemas_diagnosticos_enumerados(ad, tmp_path, esquema):
    observar(ad, rid="privado", url=esquema + ":segredo" if esquema else "segredo", tipo="segredo")
    falhar(ad, rid="privado", motivo="segredo")
    path = tmp_path / "cdp.jsonl"
    ad.diagnostico = n.DiagnosticoCDP(path)
    recusar(ad)
    linha, = linhas(path, "pedido.nao_decidido")
    assert linha["esquema"] == ({"segredo": "outro", "": "desconhecido"}.get(esquema, esquema))
    assert linha["tipo"] == "outro"
    assert linha["blocked_reason"] == "outro"
    assert "segredo" not in path.read_text(encoding="utf-8")
    assert "privado" not in path.read_text(encoding="utf-8")


def test_extra_sem_will_e_cancelamento_diagnosticados(ad, tmp_path):
    evento(ad, "requestWillBeSentExtraInfo", headers={})
    evento(ad, "loadingFailed", canceled=True)
    path = tmp_path / "cdp.jsonl"
    ad.diagnostico = n.DiagnosticoCDP(path)
    recusar(ad)
    linha, = linhas(path, "pedido.nao_decidido")
    assert linha["esquema"] == linha["tipo"] == "desconhecido"
    assert linha["will_be_sent"] is False
    assert linha["extra_info"] is linha["loading_failed"] is linha["canceled"] is True
    assert linha["blocked_reason"] is None


def test_reuso_id_entre_etapas_nao_apaga_historico(ad):
    misto(ad)
    falhar(ad)
    ad.abrir_navegacao(URL, "cdp")
    # Recomeçar navegação não pode apagar ExtraInfo ou a repetição do ID.
    misto(ad)
    falhar(ad)
    request(ad, rid="documento2")
    entregar(ad, rid="documento2")
    recusar(ad)


@pytest.mark.parametrize("repeticoes", [1, 2])
def test_repeticao_apos_veto_elegivel_sem_nova_falha_recusa(ad, repeticoes):
    misto(ad)
    falhar(ad)
    assert ad.resultado().body == BODY
    # Sem nova falha: somente a unicidade pode invalidar este veto elegível.
    for _ in range(repeticoes):
        misto(ad)
    recusar(ad)


@pytest.mark.parametrize("repeticoes", [1, 2])
def test_repeticao_apos_veto_robots_sem_nova_falha_recusa(repeticoes):
    ad = adapter()
    try:
        ad.abrir_navegacao("https://www.planalto.gov.br/robots.txt", "cdp")
        misto(ad)
        falhar(ad)
        ad.abrir_navegacao(URL, "cdp")
        request(ad)
        entregar(ad)
        assert ad.resultado().body == BODY
        # A repetição no documento invalida o veto de robots, sem outra falha.
        for _ in range(repeticoes):
            misto(ad)
        recusar(ad)
    finally:
        ad.descartar()


def test_trilha_desligada_sem_arquivo(ad, tmp_path, monkeypatch):
    monkeypatch.delenv("FV_0098_DIAGNOSTICO_CDP", raising=False)
    monkeypatch.chdir(tmp_path)
    misto(ad)
    falhar(ad)
    assert ad.resultado().body == BODY
    assert list(tmp_path.iterdir()) == []


def test_estado_reservado_e_liberado(ad):
    retido = ad.retido
    misto(ad)
    # Observado (512) e histórico CDP (1024) já existiam; estado novo tem reserva própria.
    assert ad.retido > retido + 512 + 1024
    falhar(ad)
    assert ad.resultado().body == BODY
    ad.descartar()
    assert ad.retido == 0


@pytest.mark.parametrize("tipo", [None, [], {}, 1, ""])
def test_tipo_ausente_ou_malformado_nao_prova_subrecurso(ad, tipo):
    observar(ad, rid="misto", url="http://example.org/a", tipo=tipo)
    falhar(ad)
    recusar(ad)


@pytest.mark.parametrize("caso", ["extra_antes_pedido", "falha_antes_e_depois", "falha_incompativel",
                                  "outro_sid", "outro_id"])
def test_veto_nao_apaga_historico_nem_cruza_correlacao(ad, caso):
    if caso == "extra_antes_pedido":
        evento(ad, "requestWillBeSentExtraInfo", headers={})
    if caso == "falha_antes_e_depois":
        falhar(ad)
    misto(ad)
    if caso == "falha_incompativel":
        falhar(ad, motivo="csp")
    if caso == "outro_sid":
        ad.componentes_contidos.add("componente")
        falhar(ad, sid="componente")
    elif caso == "outro_id":
        falhar(ad, rid="outro")
    else:
        falhar(ad)
    recusar(ad)


@pytest.mark.parametrize("campo,valor,sufixo", [
    ("pedido_principal_emitido", False, "PRINCIPAL_NAO_EMITIDO"),
    ("pedido_confirmado", False, "CONTINUACAO_NAO_CONFIRMADA"),
    ("network_id_principal", "outro", "NETWORK_ID_DIVERGENTE"),
    ("resposta_sem_decisao", True, "RESPOSTA_SEM_DECISAO"),
])
def test_veto_nao_libera_subcondicoes_anteriores(ad, campo, valor, sufixo):
    misto(ad)
    falhar(ad)
    setattr(ad, campo, valor)
    with pytest.raises(a.RecusaSessao, match="^PEDIDO_NAVEGADOR_SEM_DECISAO_" + sufixo + "$"):
        ad.resultado()


def test_diagnostico_preserva_etapa_robots(ad, tmp_path):
    ad.abrir_navegacao("https://www.planalto.gov.br/robots.txt", "cdp")
    misto(ad)
    falhar(ad, motivo="csp")
    ad.abrir_navegacao(URL, "cdp")
    request(ad, rid="novo")
    entregar(ad, rid="novo")
    path = tmp_path / "cdp.jsonl"
    ad.diagnostico = n.DiagnosticoCDP(path)
    recusar(ad)
    detalhe, = linhas(path, "pedido.nao_decidido")
    assert detalhe["etapa"] == "robots"
