"""0163: cada recusa assistida sai com o motivo específico. Sintético, sem rede."""

import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from freoa_verifica.assistida import ambiente as a
from freoa_verifica.assistida import automatizada as n
from tests.test_navegador_0098 import (
    BODY, adapter, entregar, request,
    test_ciclo_ativo_so_devolve_bytes_depois_de_saida_comprovada as ciclo,
)

INV = "INVENTARIO_ASSISTIDO_INDISPONIVEL_"
PED = "PEDIDO_NAVEGADOR_SEM_DECISAO_"


def recusa(funcao, *args):
    with pytest.raises(a.RecusaSessao) as exc:
        funcao(*args)
    codigo = str(exc.value)
    assert re.fullmatch(r"[A-Z][A-Z0-9_]{0,95}", codigo), codigo
    return codigo


SUBCONDICOES = [
    ("principal_nao_emitido", "PRINCIPAL_NAO_EMITIDO", lambda ad: setattr(ad, "pedido_principal_emitido", False)),
    ("continuacao_nao_confirmada", "CONTINUACAO_NAO_CONFIRMADA", lambda ad: setattr(ad, "pedido_confirmado", False)),
    ("network_id_divergente", "NETWORK_ID_DIVERGENTE", lambda ad: setattr(ad, "network_id_principal", "outro")),
    ("resposta_sem_decisao", "RESPOSTA_SEM_DECISAO", lambda ad: setattr(ad, "resposta_sem_decisao", True)),
    ("observado_nao_decidido", "OBSERVADO_NAO_DECIDIDO", lambda ad: ad.pedidos_observados.add(("cdp", "x"))),
]


@pytest.fixture
def capturado():
    ad = adapter()
    request(ad)
    entregar(ad)
    yield ad
    ad.descartar()


@pytest.mark.parametrize("campo,sufixo,quebrar", SUBCONDICOES)
def test_subcondicao_isolada_e_trilha_sem_ids(capturado, tmp_path, campo, sufixo, quebrar):
    trilha = tmp_path / "cdp.jsonl"
    capturado.diagnostico = n.DiagnosticoCDP(trilha)
    quebrar(capturado)
    assert recusa(capturado.resultado) == PED + sufixo
    linha, *detalhes = map(json.loads, trilha.read_text(encoding="utf-8").splitlines())
    if campo == "observado_nao_decidido":
        detalhe, = detalhes
        assert detalhe.pop("monotonic_s") >= 0
        assert detalhe == {
            "evento": "pedido.nao_decidido", "esquema": "desconhecido", "tipo": "desconhecido",
            "will_be_sent": False, "extra_info": False, "loading_failed": False,
            "canceled": False, "blocked_reason": None, "etapa": "desconhecido",
        }
    else:
        assert detalhes == []
    assert linha.pop("monotonic_s") >= 0
    assert linha == {
        "evento": "pedido.recusa",
        **{nome: nome == campo for nome, _, _ in SUBCONDICOES},
        "observados_nao_decididos": int(campo == "observado_nao_decidido"),
    }


@pytest.mark.parametrize("primeira", range(4))
def test_duas_subcondicoes_vale_a_primeira(capturado, primeira):
    SUBCONDICOES[primeira + 1][2](capturado)
    SUBCONDICOES[primeira][2](capturado)
    assert recusa(capturado.resultado) == PED + SUBCONDICOES[primeira][1]


def test_sem_subcondicao_segue(capturado):
    assert capturado.resultado().body == BODY


def preferencias(perfil, conteudo="{}"):
    (perfil / "Default" / "Extensions").mkdir(parents=True, exist_ok=True)
    for nome in ("Secure Preferences", "Preferences"):
        (perfil / "Default" / nome).write_text(conteudo, encoding="utf-8")


def negar_leitura(monkeypatch):
    def negar(*_, **__):
        raise PermissionError("sintético")
    monkeypatch.setattr(Path, "read_text", negar)


def test_ausente_antes_do_prazo_aguarda_e_no_prazo_recusa(tmp_path):
    relogio = [0.0]
    (tmp_path / "Default" / "Extensions").mkdir(parents=True)
    vigia = a.Vigilancia(tmp_path, tmp_path / "brave.exe", relogio=lambda: relogio[0])
    assert vigia.assentar() is None and vigia.erro is None
    relogio[0] = a.PRAZO_INVENTARIO_INICIAL_S
    assert recusa(vigia.assentar) == INV + "PRAZO" == vigia.erro


def test_inventariar_ausente(tmp_path):
    assert recusa(a.inventariar, tmp_path, tmp_path / "brave.exe") == INV + "PREFERENCIAS_AUSENTES"


def test_inventariar_leitura(tmp_path, monkeypatch):
    negar_leitura(monkeypatch)
    assert recusa(a.inventariar, tmp_path, tmp_path / "brave.exe") == INV + "LEITURA"


@pytest.mark.parametrize("conteudo", ["{", '{"extensions": {"settings": {"x": {"location": 1}}}}'],
                         ids=["json", "sem_path"])
def test_inventariar_formato(tmp_path, conteudo):
    preferencias(tmp_path, conteudo)
    assert recusa(a.inventariar, tmp_path, tmp_path / "brave.exe") == INV + "FORMATO"


def test_componentes_ausente(tmp_path):
    assert recusa(n.componentes_admitidos, tmp_path, tmp_path / "brave.exe") == (
        INV + "PREFERENCIAS_AUSENTES_APOS_ASSENTAMENTO")


def test_componentes_leitura_em_inventariar(tmp_path, monkeypatch):
    negar_leitura(monkeypatch)
    assert recusa(n.componentes_admitidos, tmp_path, tmp_path / "brave.exe") == INV + "LEITURA_APOS_ASSENTAMENTO"


def test_componentes_leitura_propria(tmp_path, monkeypatch):
    monkeypatch.setattr(a, "inventariar", lambda *_: None)
    assert recusa(n.componentes_admitidos, tmp_path, tmp_path / "brave.exe") == INV + "COMPONENTES_LEITURA"


def test_componentes_formato_proprio(tmp_path, monkeypatch):
    monkeypatch.setattr(a, "inventariar", lambda *_: None)
    preferencias(tmp_path, "{")
    assert recusa(n.componentes_admitidos, tmp_path, tmp_path / "brave.exe") == INV + "COMPONENTES_FORMATO"


@pytest.mark.parametrize("codigo,location", [("EXTENSAO_DESEMPACOTADA", 4), ("EXTENSAO_INTERCEPTADORA", 1)])
def test_extensao_inalterada_nos_dois_caminhos(tmp_path, codigo, location):
    preferencias(tmp_path, json.dumps({"extensions": {"settings": {"x": {"location": location, "path": "e"}}}}))
    extensao = tmp_path / "Default" / "Extensions" / "e"
    extensao.mkdir()
    (extensao / "manifest.json").write_text('{"permissions": ["proxy"]}', encoding="utf-8")
    exe = tmp_path / "app" / "brave.exe"
    assert recusa(a.Vigilancia(tmp_path, exe).assentar) == codigo
    assert recusa(n.componentes_admitidos, tmp_path, exe) == codigo


def trilhas(tmp_path):
    return list(tmp_path.glob("*-cdp.jsonl"))


def test_trilha_ligada_marca_inicio_e_recusa(tmp_path, monkeypatch):
    monkeypatch.setenv("FV_0098_DIAGNOSTICO_CDP", "1")
    ciclo(tmp_path, monkeypatch, "captura", True)
    (trilha,) = trilhas(tmp_path)
    linhas = {l["evento"]: l for l in map(json.loads, trilha.read_text(encoding="utf-8").splitlines())}
    assert linhas["sessao.inicio"]["monotonic_s"] <= linhas["sessao.recusa"]["monotonic_s"]
    assert linhas["sessao.recusa"]["codigo"] == "CAPTURA_SINTETICA_RECUSADA"


def test_trilha_desligada_nao_cria_arquivo(tmp_path, monkeypatch):
    monkeypatch.delenv("FV_0098_DIAGNOSTICO_CDP", raising=False)
    ciclo(tmp_path, monkeypatch, "captura", True)
    assert not trilhas(tmp_path)


def test_trilha_sem_gravacao_mantem_a_recusa(tmp_path, monkeypatch):
    monkeypatch.setenv("FV_0098_DIAGNOSTICO_CDP", "1")
    abrir = Path.open
    def falhar(self, *args, **kw):
        if self.name.endswith("-cdp.jsonl"):
            raise OSError("sintético")
        return abrir(self, *args, **kw)
    monkeypatch.setattr(Path, "open", falhar)
    # O ciclo exige a mesma recusa (CAPTURA_SINTETICA_RECUSADA).
    ciclo(tmp_path, monkeypatch, "captura", True)
    assert not trilhas(tmp_path)


def test_recusa_de_pedido_sem_gravacao_mantem_o_motivo(capturado, tmp_path):
    capturado.diagnostico = n.DiagnosticoCDP(tmp_path / "ausente" / "cdp.jsonl")
    capturado.pedido_confirmado = False
    assert recusa(capturado.resultado) == PED + "CONTINUACAO_NAO_CONFIRMADA"


def levantar(codigo):
    def falhar(*_, **__):
        raise a.RecusaSessao(codigo)
    return falhar


@pytest.mark.parametrize("ponto", [
    "validar_url", "navegador_instalado", "conferir_politicas", "lock_sessao", "preparar_diretorio", "lancar_pipe",
    "motor",
])
@pytest.mark.parametrize("ligada", [True, False], ids=["ligada", "desligada"])
def test_recusa_antes_da_sessao_deixa_trilha(tmp_path, monkeypatch, ponto, ligada):
    from contextlib import nullcontext

    if ligada:
        monkeypatch.setenv("FV_0098_DIAGNOSTICO_CDP", "1")
    else:
        monkeypatch.delenv("FV_0098_DIAGNOSTICO_CDP", raising=False)
    home = tmp_path / "home"
    (tmp_path / "Default").mkdir()
    monkeypatch.setattr(a, "navegador_instalado", lambda _: ("brave", tmp_path / "brave.exe"))
    monkeypatch.setattr(a, "conferir_politicas", lambda _: None)
    monkeypatch.setattr(a, "proteger_diretorio", lambda _: None)
    monkeypatch.setattr(a, "lock_sessao", lambda _: nullcontext())
    monkeypatch.setattr(a, "preparar_diretorio", lambda _: tmp_path)
    monkeypatch.setattr(a, "limpar_diretorio", lambda *_: None)
    monkeypatch.setattr(a, "Vigilancia", lambda *_: None)
    monkeypatch.setattr(a, "ObservadorWindows", lambda *_: SimpleNamespace(fechar=lambda: None))
    codigo = f"RECUSA_SINTETICA_{ponto.upper()}"
    if ponto == "motor":
        codigo = "MOTOR_NAVEGADOR_RECUSADO"
        monkeypatch.setattr(a, "navegador_instalado", lambda _: ("chrome", tmp_path / "chrome.exe"))
    else:
        monkeypatch.setattr(n if ponto == "validar_url" else a, ponto, levantar(codigo))
    url = "https://portaldalegislacao.presidencia.gov.br/robots.txt"
    with pytest.raises(a.RecusaSessao, match=f"^{codigo}$"):
        n.executar(url, home=home)
    if not ligada:
        assert not list(home.glob("*.jsonl"))
        return
    (trilha,) = home.glob("sessao-0089-*-cdp.jsonl")
    linhas = [json.loads(l) for l in trilha.read_text(encoding="utf-8").splitlines()]
    assert [l["evento"] for l in linhas] == ["sessao.inicio", "sessao.recusa"]
    assert linhas[1]["codigo"] == codigo
    assert linhas[0]["monotonic_s"] <= linhas[1]["monotonic_s"]


def test_home_sem_criacao_mantem_a_recusa(tmp_path, monkeypatch):
    monkeypatch.setenv("FV_0098_DIAGNOSTICO_CDP", "1")
    monkeypatch.setattr(a, "navegador_instalado", levantar("NAVEGADOR_NAO_INSTALADO"))
    arquivo = tmp_path / "arquivo"
    arquivo.write_text("", encoding="utf-8")
    url = "https://portaldalegislacao.presidencia.gov.br/robots.txt"
    with pytest.raises(a.RecusaSessao, match="^NAVEGADOR_NAO_INSTALADO$"):
        n.executar(url, home=arquivo / "home")
