"""0166: capturas reais com o cabeçalho partido em parágrafos; sem rede.

Confere proveniência, bytes, admissão offline e identidade exata na estabilidade,
conforme a classificação da 0167, que substitui a cobertura transitória da 0166.
"""
import copy
import hashlib
import json
import re
import unicodedata
from pathlib import Path

import pytest
from lxml import html

from freoa_verifica import identity
from freoa_verifica.parsers.planalto import parse_planalto
from tests.test_importacao_navegador_0098 import importar

FIXTURES = Path(__file__).parent / "fixtures"
MANIFESTO = json.loads((FIXTURES / "FIXTURES.json").read_text("utf-8"))
CASOS = {
    "planalto_lei_12431_2011_0098": "lei n 12.431, de 24 de junho de 2011",
    "planalto_lei_12846_2013_0098": "lei n 12.846, de 1 de agosto de 2013",
    "planalto_lei_12973_2014_0098": "lei n 12.973, de 13 de maio de 2014",
}
PECAS = ["presidencia da republica", "casa civil", "subchefia para assuntos juridicos"]
IDENTIDADES = {
    "planalto_lei_12431_2011_0098": (identity.WorkKey("federal", "lei", "12431", 2011), "2011-06-24"),
    "planalto_lei_12846_2013_0098": (identity.WorkKey("federal", "lei", "12846", 2013), "2013-08-01"),
    "planalto_lei_12973_2014_0098": (identity.WorkKey("federal", "lei", "12973", 2014), "2014-05-13"),
}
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
def test_cabecalho_partido(chave, monkeypatch):
    conferir_cabecalho(par(chave)[1], chave, monkeypatch)


@pytest.mark.parametrize("chave", CASOS)
def test_captura_com_identidade_exata_na_estabilidade_normativa(chave):
    from tests.test_r3_regressions import NORMAS

    assert identity.declared_identity(parse_planalto(par(chave)[1])) == IDENTIDADES[chave]
    assert chave in NORMAS


def test_normas_comuns_preservadas_na_estabilidade():
    from tests.test_r3_regressions import NORMAS

    candidatas = {
        chave for chave, entrada in MANIFESTO.items()
        if entrada.get("categoria") != "metadados_captura"
        and (chave.startswith("planalto_") or chave.endswith("consolid_docx")
             or chave == "bcb_res_cmn_4966")
    }
    assert set(NORMAS) == candidatas
    assert set(ANTERIORES) <= set(NORMAS)


def conferir_cabecalho(corpo, chave, monkeypatch):
    # A sequência que o parser de fato entrega à epígrafe: inclui texto fora de <p> e de <h*>.
    consumidas = []
    original = identity.epigrafe_propria

    def espiao(linhas, **opcoes):
        consumidas.append(list(linhas))
        return original(consumidas[-1], **opcoes)

    with monkeypatch.context() as contexto:
        contexto.setattr(identity, "epigrafe_propria", espiao)
        parse_planalto(corpo)
    [linhas] = consumidas
    linhas = [norma(linha) for linha in linhas]
    while linhas and not linhas[0]:
        linhas.pop(0)
    assert linhas[:4] == [*PECAS, CASOS[chave]]
    body = html.fromstring(corpo).find("body")
    # Os pedaços vêm em <h1>/<h2>/<h3>, não em <p>: blocos na ordem do documento.
    blocos = [norma(e.text_content()) for e in body.iter("h1", "h2", "h3", "h4", "p")][:12]
    while blocos and not blocos[0]:
        blocos.pop(0)
    assert blocos[:4] == [*PECAS, CASOS[chave]]
    # Nenhum texto solto, fora desses blocos, antes ou entre eles.
    assert norma(body.text_content()).startswith(" ".join(blocos[:3]) + " lei n ")


def trocar(padrao, por):
    def mutar(corpo):
        novo, quantos = re.subn(padrao.encode("cp1252"), por.encode("cp1252"), corpo, count=1)
        assert quantos == 1
        return novo

    return mutar


MUTACOES = {
    "elemento_estranho_antes_do_ato": trocar("</header>", "</header><div>LEI N texto estranho</div>"),
    "pedaco_partido_por_marcacao": trocar("Casa Civil", "Casa <span>Civil</span>"),
    "pedaco_extra": trocar("</h2>", "</h2><div>Secretaria</div>"),
    "paragrafo_vazio": trocar("</h2>", "</h2><p> </p>"),
    "ordem_trocada": trocar(r"Casa Civil(\s*</h2>\s*<h3>\s*)(Subchefia para Assuntos Jurídicos)", r"\2\1Casa Civil"),
    "literal_num_paragrafo_so": trocar(
        r"(?s)<header>.*?</header>",
        "<p>Presidência da República Casa Civil Subchefia para Assuntos Jurídicos</p>",
    ),
    "texto_na_linha_do_ato": trocar(r"(DE 20\d\d\.)", r"\1 texto estranho"),
    "outro_numero_de_lei": trocar(r"(LEI Nº 12\.)\d", r"\g<1>0"),
}


@pytest.mark.parametrize("mutacao", MUTACOES)
@pytest.mark.parametrize("chave", CASOS)
def test_cabecalho_divergente_reprovado(chave, mutacao, monkeypatch):
    corpo = MUTACOES[mutacao](par(chave)[1])
    with pytest.raises(AssertionError):
        conferir_cabecalho(corpo, chave, monkeypatch)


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
