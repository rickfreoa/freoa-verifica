"""Custo das expressões de citação: crescimento proporcional ao tamanho do texto, nunca limite absoluto de relógio.

Entradas sintéticas.
"""

import gc
import time

import pytest

from freoa_verifica.citation import extract, parse_one
from freoa_verifica.service import _dispositivo_posposto

E = " "

# nome: (função, montagem da entrada, tamanho inteiro)
FAMILIAS = {
    "posposto_inciso": (_dispositivo_posposto, lambda n: "Lei 8078/1990 art. 1 " + "I" * n + "!", 24),
    "posposto_artigo": (_dispositivo_posposto, lambda n: "Lei 8078/1990 art. 1" + E * n + "!", 800),
    "posposto_cadeia": (_dispositivo_posposto, lambda n: "Lei 8078/1990 art. 1 " + "inc. II" * n + "!", 20),
    "posposto_norma": (_dispositivo_posposto, lambda n: E * n + "L" + "1990 art. 1 " * n + "\n!", 240),
    "decisao": (extract, lambda n: "EDcl no " * n + "!", 6000),
    "posposto_separacao": (_dispositivo_posposto, lambda n: "Lei 8078/1990 art. 1 x" + "\t" * n + "!", 16000),
    "processo_cvm": (extract, lambda n: "CVM" + E * n + "!", 32000),
    "acordao": (extract, lambda n: "Acórdão 1/2020" + E * n + "!", 800),
    "dispositivo_antes_da_norma": (extract, lambda n: "I," * n + "! Lei 1/1990", 24),
    "constituicao": (extract, lambda n: "Constituição" + E * n + "!", 2000),
    "constituicao_avulsa": (parse_one, lambda n: "Constituição" + E * n + "x", 2000),
    "lei": (extract, lambda n: "Lei 1" + E * n + "x", 12000),
    "lei_complementar": (extract, lambda n: "LC 1" + E * n + "x", 12000),
    "anexo": (extract, lambda n: "Lei 1/1990 (anexo I" + E * n + "!", 12000),
    "dispositivo_posposto": (extract, lambda n: "Lei 1/1990," + E * n + "!", 12000),
    "pertenca": (extract, lambda n: "Lei 1/1990" + E * n + "!", 12000),
    "complemento_em_linha": (extract, lambda n: "Lei 1/1990 x" + "\n" * n + "!", 12000),
    "dispositivo_provavel": (extract, lambda n: "Lei 1/1990" + "\no" * n + " !", 12000),
    "numero_de_julgado": (extract, lambda n: "REsp " + "1" * n + "a", 32000),
    "endereco": (extract, lambda n: "http://x/" + "CF/88," * n, 8000),
    "gentilico": (extract, lambda n: "CF/88 " + "a" * n, 24000),
    "coordenacao": (extract, lambda n: "CF/88 x" + E * n + "x", 12000),
}


def _custo(funcao, monta, n, copias):
    """Medida a frio: texto novo em cada chamada e uma só passagem, sem repetir a mesma entrada."""
    textos = [monta(n) for _ in range(copias)]
    # sem a coleta de lixo: a completa custa o tamanho da memória da suíte (cerca de 0,6 s no CI), não o do texto medido
    ligada = gc.isenabled()
    gc.disable()
    try:
        inicio = time.process_time()
        for texto in textos:
            funcao(texto)
        return time.process_time() - inicio
    finally:
        if ligada:
            gc.enable()


@pytest.mark.parametrize("nome", FAMILIAS)
def test_custo_cresce_com_o_tamanho(nome):
    funcao, monta, n = FAMILIAS[nome]
    funcao(monta(4))  # só a importação tardia e a compilação das expressões
    quarto = _custo(funcao, monta, n // 4, 4)
    inteira = _custo(funcao, monta, n, 1)
    # o piso de 20 ms só cobre a resolução do relógio do processo; os tamanhos foram escolhidos para a base passar dele com folga
    assert inteira < 2.5 * max(quarto, 0.02), (nome, inteira, quarto)
