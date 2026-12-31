"""Respostas das fachadas para âmbito normativo declarado."""
import pytest

from freoa_verifica.service import Verifica

FLAG = "norma_fora_do_ambito_federal"
ENTRADA = "art. 5 da Lei 12345/2001 (Municipal)"


def dimensoes(resposta):
    for dim, status in [("identity", "unknown"), ("text", "not_assessed"), ("temporal", "not_assessed")]:
        assert resposta[dim]["status"] == status
        assert resposta[dim]["reason_code"] == FLAG


@pytest.mark.parametrize("fachada", ["resolver_citacao", "obter_dispositivo", "historico_dispositivo",
                                    "verificar_citacao", "verificar_texto"])
def test_t5_ambito_das_fachadas(tmp_path, monkeypatch, fachada):
    monkeypatch.setenv("FV_OFFLINE", "1")

    def sentinela(*args, **kwargs):
        pytest.fail("âmbito declarado dispensa resolução")

    with Verifica(home=tmp_path) as svc:
        monkeypatch.setattr(svc, "_resolve", sentinela)
        resposta = getattr(svc, fachada)(ENTRADA)
    if fachada == "verificar_texto":
        assert resposta["total"] == 1
        resposta = resposta["citacoes"][0]["verificacao"]
    dimensoes(resposta)


def test_t5_itens_com_ambitos_distintos(tmp_path, monkeypatch):
    monkeypatch.setenv("FV_OFFLINE", "1")
    chamadas = []
    isolada = "art. 5 da Lei 54321/2002"
    with Verifica(home=tmp_path) as svc:
        original = svc._resolve

        def contar(chave, *args, **kwargs):
            assert chave.number == "54321"
            chamadas.append(chave)
            return original(chave, *args, **kwargs)

        monkeypatch.setattr(svc, "_resolve", contar)
        controle = svc.verificar_texto(isolada)["citacoes"][0]["verificacao"]
        chamadas.clear()
        original_verificar = svc.verificar_citacao

        def verificar(texto, **kwargs):
            assert "12345" not in texto
            return original_verificar(texto, **kwargs)

        monkeypatch.setattr(svc, "verificar_citacao", verificar)
        itens = svc.verificar_texto(ENTRADA + " " * 400 + isolada)["citacoes"]
        assert len(itens) == 2
        dimensoes(itens[0]["verificacao"])
        assert chamadas
        for dim in ["identity", "text", "temporal"]:
            assert itens[1]["verificacao"][dim] == controle[dim]
