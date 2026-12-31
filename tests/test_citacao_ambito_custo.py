"""Crescimento do índice de âmbito em entradas sintéticas."""
import gc
import time

import pytest

from freoa_verifica import citation
from freoa_verifica.aliases import WorkKey


def medir(texto, spans):
    amostras = []
    for _ in range(5):
        cites = [citation.Citation("norma", texto[a:b], (a, b), WorkKey("federal", "lei", "1", 2001))
                 for a, b in spans]
        # sem a coleta de lixo: a completa custa o tamanho da memória da suíte (cerca de 0,6 s no CI), não o do texto medido
        ligada = gc.isenabled()
        gc.disable()
        try:
            inicio = time.process_time()
            citation._aplicar_ambito_normativo(texto, cites)
            amostras.append(time.process_time() - inicio)
        finally:
            if ligada:
                gc.enable()
        assert all(c.work is None and "norma_fora_do_ambito_federal" in c.flags for c in cites)
    return sum(amostras)


@pytest.mark.parametrize("familia", ["lexico", "siglas", "ocorrencias"])
def test_t6_crescimento_do_indice(familia):
    cs = citation.extract("Lei 1/2001 municipal")
    assert cs and cs[0].work is None
    blocos = {
        "lexico": "Lei 1/2001 municipal Estado de Aurora Lei Orgânica carioca Prefeitura; ",
        "siglas": "Lei 1/2001" + " " * 2000 + "SP; ",
        "ocorrencias": "Lei 1/2001 municipal; ",
    }
    bloco = blocos[familia]
    # siglas: 1000 e 2000 blocos ficam em lados opostos de um degrau de tempo medido no Windows; acima dele o custo dobra com a entrada
    n = 2000 if familia == "siglas" else 8000
    citation._aplicar_ambito_normativo(bloco, [])
    menor = medir(bloco * n, [(i * len(bloco), i * len(bloco) + 10) for i in range(n)])
    maior = medir(bloco * (2 * n), [(i * len(bloco), i * len(bloco) + 10) for i in range(2 * n)])
    assert maior < 3.2 * max(menor, 0.02), (familia, menor, maior)
