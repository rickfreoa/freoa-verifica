"""0166: capturas reais com o cabeçalho partido em parágrafos; sem rede.

Só confere proveniência, forma dos bytes e admissão offline. A regra de epígrafe é da 0167.
"""
import copy
import hashlib
import json
import re
import unicodedata
from pathlib import Path

import pytest
from lxml import html

from tests.test_importacao_navegador_0098 import importar

FIXTURES = Path(__file__).parent / "fixtures"
MANIFESTO = json.loads((FIXTURES / "FIXTURES.json").read_text("utf-8"))
CASOS = {
    "planalto_lei_12431_2011_0098": "lei n 12.431, de 24 de junho de 2011",
    "planalto_lei_12846_2013_0098": "lei n 12.846, de 1 de agosto de 2013",
    "planalto_lei_12973_2014_0098": "lei n 12.973, de 13 de maio de 2014",
}
PECAS = ["presidencia da republica", "casa civil", "subchefia para assuntos juridicos"]
ANTERIORES = {
    "planalto_cf_1988_compilada_0098": None,  # hash do recibo conferido por test_importacao_navegador_0098
    "planalto_lei_14711_2023_0098": "99f31296e5ad5e3af739b338ecfa4e3a91713939ae14867d6d237db47e85c31f",
    "planalto_lei_14801_2024_0098": "79105342cbacb9bae56459c6449aca9af623f6cd067b55cde87a954dd8e1a91c",
}


def norma(texto):
    texto = unicodedata.normalize("NFD", re.sub(r"\s+", " ", texto).strip().casefold())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = re.sub(r"\bn\s*[º°o]?\.?\s*(?=\d)", "n ", texto)
    return re.sub(r"(?<=\b1)[º°o](?= de )", "", texto).rstrip(".")


def par(chave):
    entrada = MANIFESTO[chave]
    return entrada, (FIXTURES / entrada["file"]).read_bytes()


@pytest.mark.parametrize("chave", CASOS)
def test_manifesto(chave):
    entrada, corpo = par(chave)
    recibo = entrada["importacao_offline"]["recibo_original"]
    assert entrada["categoria"] == "captura_real"
    assert recibo["formato"] == "navegador_0098_avulsa"
    assert hashlib.sha256(corpo).hexdigest() == recibo["sha256"] == entrada["sha256"]
    assert len(corpo) == recibo["bytes"] == entrada["bytes"]
    assert MANIFESTO[chave + "__captura"]["descreve"] == chave


@pytest.mark.parametrize("chave", CASOS)
def test_cabecalho_partido(chave):
    _, corpo = par(chave)
    body = html.fromstring(corpo).find("body")
    # Os pedaços vêm em <h1>/<h2>/<h3>, não em <p>: blocos na ordem do documento.
    blocos = [norma(e.text_content()) for e in body.iter("h1", "h2", "h3", "h4", "p")][:12]
    while blocos and not blocos[0]:
        blocos.pop(0)
    assert blocos[:4] == [*PECAS, CASOS[chave]]
    # Nenhum texto solto, fora desses blocos, antes ou entre eles.
    assert norma(body.text_content()).startswith(" ".join(blocos[:3]) + " lei n ")


@pytest.mark.parametrize("chave", CASOS)
def test_importacao_aceita(chave, tmp_path):
    entrada, corpo = par(chave)
    meta = entrada["importacao_offline"]["recibo_original"]
    assert importar(tmp_path, meta, corpo).sha256 == meta["sha256"]


@pytest.mark.parametrize("caso,motivo", [("url", "url_fora_da_lista_0148"), ("corpo", "recibo_corpo_divergente")])
@pytest.mark.parametrize("chave", CASOS)
def test_importacao_recusa(chave, caso, motivo, tmp_path):
    entrada, corpo = par(chave)
    meta = copy.deepcopy(entrada["importacao_offline"]["recibo_original"])
    if caso == "url":
        meta["url"] = meta["url_final"] = meta["url"].replace(".htm", "0.htm")
    else:
        corpo += b"x"
    with pytest.raises(ValueError, match=motivo):
        importar(tmp_path, meta, corpo)


@pytest.mark.parametrize("chave", ANTERIORES)
def test_fixtures_anteriores_inalteradas(chave):
    entrada, corpo = par(chave)
    assert hashlib.sha256(corpo).hexdigest() == entrada["sha256"]
    assert ANTERIORES[chave] in (None, entrada["sha256"])
