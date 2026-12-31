"""Crescimento do índice de âmbito em entradas sintéticas."""
import time

import pytest

from freoa_verifica import citation
from freoa_verifica.aliases import WorkKey


def medir(texto, spans):
    amostras = []
    for _ in range(5):
        cites = [citation.Citation("norma", texto[a:b], (a, b), WorkKey("federal", "lei", "1", 2001))
                 for a, b in spans]
        inicio = time.process_time()
        citation._aplicar_ambito_normativo(texto, cites)
        amostras.append(time.process_time() - inicio)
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
    n = 1000 if familia == "siglas" else 8000
    citation._aplicar_ambito_normativo(bloco, [])
    menor = medir(bloco * n, [(i * len(bloco), i * len(bloco) + 10) for i in range(n)])
    maior = medir(bloco * (2 * n), [(i * len(bloco), i * len(bloco) + 10) for i in range(2 * n)])
    assert maior < 3.2 * max(menor, 0.02), (familia, menor, maior)
