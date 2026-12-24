"""Com --json a saída padrão é só o documento; o aviso de limpeza pendente vai à saída de erro."""

import json

import pytest

from freoa_verifica import cli
from freoa_verifica.assistida import ambiente as a
from freoa_verifica.service import Verifica
from freoa_verifica.verify import SourceUnavailable
from tests.test_carga import ambiente, carga, semear  # noqa: F401


def _sessao(tmp_path):
    raiz = tmp_path / "staging"
    sessao = raiz / "sessao-0089-teste"
    sessao.mkdir(parents=True)
    return raiz, sessao


def test_t1_marca_aviso_so_na_saida_de_erro(tmp_path, capsys):
    _, sessao = _sessao(tmp_path)
    a._marcar_limpeza_pendente(sessao, "OSError")
    saida = capsys.readouterr()
    assert (sessao / ".limpeza-pendente").is_file()
    assert saida.out == ""
    assert saida.err == f"LIMPEZA_ASSISTIDA_PENDENTE: {sessao} | OSError\n"


def test_t2_limpar_diretorio_recusa_sem_saida_padrao(tmp_path, monkeypatch, capsys):
    raiz, sessao = _sessao(tmp_path)
    monkeypatch.setattr(a, "aguardar_saida_navegador", lambda *_: None)
    monkeypatch.setattr(a, "TENTATIVAS_LIMPEZA", 1)

    def falha(*_):
        raise OSError("preso")

    monkeypatch.setattr(a.shutil, "rmtree", falha)
    with pytest.raises(a.RecusaSessao, match="LIMPEZA_ASSISTIDA_PENDENTE"):
        a.limpar_diretorio(sessao, raiz)
    saida = capsys.readouterr()
    assert saida.out == "" and "LIMPEZA_ASSISTIDA_PENDENTE" in saida.err


def test_t3_cli_carregar_json_puro(carga, ambiente, monkeypatch, capsys, tmp_path):  # noqa: F811
    semear(ambiente, 2)
    _, sessao = _sessao(tmp_path)

    def captura(self, work, **kw):
        a._marcar_limpeza_pendente(sessao, "SAIDA_ASSISTIDA_NAO_CONFIRMADA")
        raise SourceUnavailable("planalto:SAIDA_ASSISTIDA_NAO_CONFIRMADA")

    monkeypatch.setattr(Verifica, "_capture_work", captura)
    original = carga.carregar
    monkeypatch.setattr(carga, "carregar", lambda *x, **kw: original(*x, **kw, dormir=lambda _: None))
    with pytest.raises(SystemExit):
        cli.main(["--home", str(ambiente.home), "acervo", "carregar",
                  "--fase", "nucleo", "--limite", "1", "--json"])
    saida = capsys.readouterr()
    assert json.loads(saida.out)["interrompido"] == "fonte_indisponivel"
    assert "LIMPEZA_ASSISTIDA_PENDENTE" in saida.err


@pytest.mark.parametrize("caso", ["marca_existente", "fora_do_staging"])
def test_t4_sem_excecao_nem_saida_padrao(tmp_path, capsys, caso):
    _, sessao = _sessao(tmp_path)
    if caso == "marca_existente":
        (sessao / ".limpeza-pendente").write_text("antiga\n", encoding="utf-8")
        alvo = sessao
    else:
        alvo = tmp_path / "fora"  # inexistente e fora de sessao-0089-*
    a._marcar_limpeza_pendente(alvo, "motivo")
    saida = capsys.readouterr()
    assert saida.out == "" and "LIMPEZA_ASSISTIDA_PENDENTE" in saida.err
    if caso == "marca_existente":
        assert (sessao / ".limpeza-pendente").read_text(encoding="utf-8") == "antiga\n"
