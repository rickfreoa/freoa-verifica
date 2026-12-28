"""0165: falha de leitura do inventário antes da linha de base é reesperada. Sintético, sem rede."""

import json
from pathlib import Path

import pytest

from freoa_verifica.assistida import ambiente as a
from freoa_verifica.assistida import automatizada as n

INV = "INVENTARIO_ASSISTIDO_INDISPONIVEL_"
PRAZO = a.PRAZO_INVENTARIO_INICIAL_S


def gravar(perfil, settings=None):
    (perfil / "Default" / "Extensions").mkdir(parents=True, exist_ok=True)
    conteudo = json.dumps({"extensions": {"settings": settings or {}}})
    for nome in ("Secure Preferences", "Preferences"):
        (perfil / "Default" / nome).write_text(conteudo, encoding="utf-8")


def vigilancia(perfil, **kw):
    relogio = [0.0]
    vigia = a.Vigilancia(perfil, perfil / "app" / "brave.exe", relogio=lambda: relogio[0], **kw)
    return vigia, relogio


def negar(monkeypatch):
    original = Path.read_text
    ligado = [True]

    def ler(self, *args, **kw):
        if ligado[0]:
            raise PermissionError("sintético")
        return original(self, *args, **kw)

    monkeypatch.setattr(Path, "read_text", ler)
    return ligado


def pendente(vigia):
    assert vigia.assentar() is None
    assert vigia.erro is None and not vigia.inventario_lido
    assert vigia.linha_base is None and vigia.caminhos is None


def recusa(funcao, codigo):
    with pytest.raises(a.RecusaSessao, match=f"^{codigo}$"):
        funcao()


def test_permissao_negada_uma_vez_e_depois_le(tmp_path, monkeypatch):
    gravar(tmp_path)
    ligado = negar(monkeypatch)
    vigia, relogio = vigilancia(tmp_path)
    pendente(vigia)
    ligado[0] = False
    relogio[0] = 11
    assert vigia.assentar() == 11 and vigia.inventario_lido and vigia.erro is None


def test_manifesto_ausente_uma_vez_e_depois_presente(tmp_path):
    gravar(tmp_path, {"id": {"location": 1, "path": "e"}})
    vigia, relogio = vigilancia(tmp_path)
    pendente(vigia)
    extensao = tmp_path / "Default" / "Extensions" / "e"
    extensao.mkdir()
    (extensao / "manifest.json").write_text("{}", encoding="utf-8")
    relogio[0] = 11
    assert vigia.assentar() == 11 and vigia.erro is None


def test_leitura_falha_ate_o_prazo(tmp_path, monkeypatch):
    gravar(tmp_path)
    negar(monkeypatch)
    vigia, relogio = vigilancia(tmp_path)
    invalidacoes = []
    vigia.ao_invalidar = lambda: invalidacoes.append(True)
    for instante in (0, 11, PRAZO - 0.1):
        relogio[0] = instante
        pendente(vigia)
    relogio[0] = PRAZO
    recusa(vigia.assentar, INV + "LEITURA")
    assert vigia.erro == INV + "LEITURA" and invalidacoes == [True] and vigia.linha_base is None


def test_leitura_falha_e_so_conclui_depois_do_prazo(tmp_path, monkeypatch):
    gravar(tmp_path)
    ligado = negar(monkeypatch)
    vigia, relogio = vigilancia(tmp_path)
    pendente(vigia)
    ligado[0] = False
    relogio[0] = PRAZO
    recusa(vigia.assentar, INV + "LEITURA")
    assert vigia.linha_base is None


@pytest.mark.parametrize("primeiro_le", [False, True])
def test_vale_a_ultima_pendencia_de_preferencias(tmp_path, monkeypatch, primeiro_le):
    (tmp_path / "Default" / "Extensions").mkdir(parents=True)
    ligado = negar(monkeypatch)
    ligado[0] = not primeiro_le
    vigia, relogio = vigilancia(tmp_path)
    pendente(vigia)
    ligado[0] = False
    relogio[0] = PRAZO
    recusa(vigia.assentar, INV + "PRAZO")


@pytest.mark.parametrize("settings,codigo", [
    ({"x": {"location": 1, "path": "e"}}, "EXTENSAO_INTERCEPTADORA"),
    ({"x": {"location": 1}}, INV + "FORMATO"),
])
def test_falha_de_leitura_e_depois_recusa_imediata(tmp_path, monkeypatch, settings, codigo):
    gravar(tmp_path, settings)
    extensao = tmp_path / "Default" / "Extensions" / "e"
    extensao.mkdir()
    (extensao / "manifest.json").write_text('{"permissions": ["proxy"]}', encoding="utf-8")
    ligado = negar(monkeypatch)
    vigia, relogio = vigilancia(tmp_path)
    pendente(vigia)
    ligado[0] = False
    relogio[0] = 1
    recusa(vigia.assentar, codigo)
    assert vigia.erro == codigo and vigia.linha_base is None


def test_desempacotada_na_primeira_leitura(tmp_path):
    gravar(tmp_path, {"x": {"location": 4, "path": "e"}})
    vigia, _ = vigilancia(tmp_path)
    recusa(vigia.assentar, "EXTENSAO_DESEMPACOTADA")


def test_dez_segundos_seguem_contados_como_antes(tmp_path, monkeypatch):
    gravar(tmp_path)
    ligado = negar(monkeypatch)
    vigia, relogio = vigilancia(tmp_path)
    relogio[0] = 5
    vigia.notificar("Default/Extensions/nova", 1)
    relogio[0] = 12
    pendente(vigia)
    ligado[0] = False
    relogio[0] = 14.9
    assert vigia.assentar() is None and vigia.linha_base is None
    relogio[0] = 16
    assert vigia.assentar() == 16


def test_falha_durante_o_assentamento_nao_forma_linha_de_base(tmp_path, monkeypatch):
    gravar(tmp_path)
    ligado = negar(monkeypatch)
    ligado[0] = False
    vigia, relogio = vigilancia(tmp_path)
    assert vigia.assentar() is None and vigia.inventario_lido
    ligado[0] = True
    relogio[0] = 11
    assert vigia.assentar() is None and vigia.linha_base is None and vigia.erro is None
    ligado[0] = False
    assert vigia.assentar() == 11


def test_leitura_apos_assentamento_continua_imediata(tmp_path, monkeypatch):
    negar(monkeypatch)
    recusa(lambda: n.componentes_admitidos(tmp_path, tmp_path / "brave.exe"),
           INV + "LEITURA_APOS_ASSENTAMENTO")


def test_leitura_boa_na_primeira_chamada(tmp_path):
    gravar(tmp_path)
    vigia, relogio = vigilancia(tmp_path)
    assert vigia.assentar() is None and vigia.inventario_lido
    relogio[0] = 10
    assert vigia.assentar() == 10


@pytest.mark.parametrize("alvo", ["Secure Preferences", "Preferences", "manifest.json"])
@pytest.mark.parametrize("instante", [PRAZO, 600])
def test_falha_apos_leitura_boa_nao_se_recupera_depois_do_prazo(
    tmp_path, monkeypatch, alvo, instante
):
    gravar(tmp_path, {"id": {"location": 1, "path": "e"}})
    extensao = tmp_path / "Default" / "Extensions" / "e"
    extensao.mkdir()
    (extensao / "manifest.json").write_text("{}", encoding="utf-8")
    original, ligado = Path.read_text, [False]

    def ler(self, *args, **kw):
        if ligado[0] and self.name == alvo:
            raise PermissionError("sintético")
        return original(self, *args, **kw)

    monkeypatch.setattr(Path, "read_text", ler)
    vigia, relogio = vigilancia(tmp_path)
    assert vigia.assentar() is None and vigia.inventario_lido
    for t in (9, 18, 27, 36, 45, 54):
        relogio[0] = t
        vigia.notificar("Default/Extensions/nova", 1)
        assert vigia.assentar() is None
    ligado[0] = True
    relogio[0] = 59
    assert vigia.assentar() is None and vigia.erro is None
    ligado[0] = False
    relogio[0] = instante
    recusa(vigia.assentar, INV + "LEITURA")
    assert vigia.erro == INV + "LEITURA" and vigia.linha_base is None


def test_preferencias_ausentes_apos_leitura_boa_nao_se_recuperam_depois_do_prazo(tmp_path):
    gravar(tmp_path)
    vigia, relogio = vigilancia(tmp_path)
    assert vigia.assentar() is None and vigia.inventario_lido
    for nome in ("Secure Preferences", "Preferences"):
        (tmp_path / "Default" / nome).unlink()
    relogio[0] = 9
    assert vigia.assentar() is None and vigia.erro is None
    gravar(tmp_path)
    relogio[0] = PRAZO
    recusa(vigia.assentar, INV + "PRAZO")
    assert vigia.linha_base is None


def test_pendencia_resolvida_no_prazo_nao_recusa_linha_de_base_tardia(tmp_path, monkeypatch):
    gravar(tmp_path)
    ligado = negar(monkeypatch)
    vigia, relogio = vigilancia(tmp_path)
    pendente(vigia)
    ligado[0] = False
    relogio[0] = PRAZO - 1
    vigia.notificar("Default/Extensions/nova", 1)
    assert vigia.assentar() is None
    relogio[0] = PRAZO + 20
    assert vigia.assentar() == PRAZO + 20 and vigia.erro is None
