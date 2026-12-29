"""Leitura de texto das fontes: mesmo resultado das expressões anteriores, em entradas pequenas e sorteadas."""
import difflib
import random
import re
from itertools import chain
from types import SimpleNamespace

import pytest

from freoa_verifica import sanitizacao, situacao, textcmp, transport, verify
from freoa_verifica.connectors import (bcb, camara_atribuicao, camara_legin, cvm_colegiado, cvm_normas,
                                       tjdft, tjsp)


def test_trecho_e_normalizado_uma_vez_na_busca_por_outros_dispositivos(monkeypatch):
    doc = SimpleNamespace(provisions=[
        SimpleNamespace(path=f"art{i}", redactions=[SimpleNamespace(struck=False, text=f"texto {i}")])
        for i in range(20)])
    vistos = []
    original = textcmp.normalize
    contada = lambda s, mode="literal": vistos.append(s) or original(s, mode)  # noqa: E731
    monkeypatch.setattr(textcmp, "normalize", contada)
    monkeypatch.setattr(verify, "normalize", contada, raising=False)
    assert verify._search_text_in_work(doc, "Texto 7", "normalizado", None) == ("art7", "current")
    assert vistos.count("Texto 7") == 1


def test_comparador_so_roda_quando_o_resultado_pode_depender_dele(monkeypatch):
    """Sem 85% possível (nem em bloco, nem na razão global), a resposta não depende do comparador."""
    oficial, trecho = "prazo de trinta dias. ", "prazo de trinta dias. " * 3
    original = textcmp.difflib.SequenceMatcher

    def so_o_do_diff(*a, **k):  # `unified_diff` também usa a classe; só a comparação caractere a caractere é vedada
        assert k.get("autojunk", True), "comparador chamado"
        return original(*a, **k)

    monkeypatch.setattr(textcmp.difflib, "SequenceMatcher", so_o_do_diff)
    obtido = textcmp.compare(trecho, oficial, "literal")
    diff = "\n".join(["--- trecho", "+++ oficial", "@@ -1 +1 @@", "-" + trecho, "+" + oficial])
    assert obtido == textcmp.CmpResult("no_match", None, None, [], diff)


def _situacao_de_referencia(trecho, oficial):
    """O critério sem atalho: ocorrência com fronteiras, bloco comum de 85% do trecho ou razão global de 85%."""
    for i in range(len(oficial) - len(trecho) + 1):
        fim = i + len(trecho)
        if oficial[i:fim] == trecho and not oficial[i - 1:i].isalnum() and not oficial[fim:fim + 1].isalnum():
            return "match"
    comparador = difflib.SequenceMatcher(a=trecho, b=oficial, autojunk=False)
    maior = max(b.size for b in comparador.get_matching_blocks())
    return "partial" if (maior and maior >= 0.85 * len(trecho)) or comparador.ratio() >= 0.85 else "no_match"


def test_situacao_igual_a_do_criterio_sem_atalho():
    sorteio = random.Random(85)
    vistas = set()
    for _ in range(4000):
        oficial = "".join(sorteio.choice("ab.") for _ in range(sorteio.randint(0, 30)))
        sobra = "".join(sorteio.choice("ab.#") for _ in range(sorteio.randint(0, 14)))
        trecho = sorteio.choice([oficial + sobra, sobra + oficial, oficial[2:] + sobra, sobra])
        if not trecho:
            continue
        esperado = _situacao_de_referencia(trecho, oficial)
        assert textcmp.compare(trecho, oficial, "literal").status == esperado, (trecho, oficial)
        vistas.add(esperado)
    assert vistas == {"match", "partial", "no_match"}


def test_busca_exata_igual_a_primeira_ocorrencia_com_fronteiras():
    sorteio = random.Random(12)
    achadas = 0
    for _ in range(20000):
        base = sorteio.choice(["a", "ab", " a", "a.", "aab"])
        texto = "".join(sorteio.choice([base, base, base, " ", "b", "é", "_", "1"]) for _ in range(sorteio.randint(0, 40)))
        trecho = base * sorteio.randint(1, 4) + sorteio.choice(["", "", "a", " "])
        esperado = next((i for i in range(len(texto) - len(trecho) + 1)
                         if texto.startswith(trecho, i) and not texto[i - 1:i].isalnum()
                         and not texto[i + len(trecho):i + len(trecho) + 1].isalnum()), -1)
        assert textcmp._find_with_boundaries(texto, trecho) == esperado, (trecho, texto)
        achadas += esperado >= 0
    assert achadas > 500


def test_trecho_normalizado_uma_vez_na_correspondencia_historica(monkeypatch):
    redacoes = [SimpleNamespace(order=i, struck=False, superseded_without_strike=False, text=f"texto {i}")
                for i in range(1, 20)]
    vistos = []
    original = textcmp.normalize
    contada = lambda s, mode="literal": vistos.append(s) or original(s, mode)  # noqa: E731
    monkeypatch.setattr(textcmp, "normalize", contada)
    monkeypatch.setattr(verify, "normalize", contada, raising=False)
    achado = verify._calcular_correspondencia_textual(
        SimpleNamespace(redactions=redacoes), "Texto 7", "normalizado", None, True, "verified")
    assert achado["redaction_id"] == "r7" and vistos.count("Texto 7") == 1


def test_resposta_parcial_na_fronteira_do_tamanho_continua_parcial():
    oficial = "abcdefghij" * 10
    for sobra in (1, 10, 17, 18, 35, 36):  # até 100 / 0,85 caracteres o bloco inteiro ainda dá 85%
        obtido = textcmp.compare(oficial + "#" * sobra, oficial, "literal")
        assert obtido.status == ("partial" if sobra <= 35 else "no_match"), (sobra, obtido.status)


# --- equivalência com as expressões anteriores ---------------------------------------------------------------------
def _sorteadas(semente, pedacos, quantas=20000, teto=9):
    sorteio = random.Random(semente)
    for _ in range(quantas):
        yield "".join(sorteio.choice(pedacos) for _ in range(sorteio.randint(0, teto)))


def _rotulos_de_publicacao():
    """Rótulos sintéticos de uma linha, como o texto compacto recebido pelo inventário."""
    sorteio = random.Random(120)
    for _ in range(512):
        veiculo = sorteio.choice(["Diário Oficial", "Diário Oficial da União", "Diário Oficial - Seção 1"])
        branco = sorteio.choice(["", " ", "  ", "\t", "\u2003"])
        dia, mes, ano = sorteio.choice(["1", "09", "28"]), sorteio.choice(["2", "12"]), "2000"
        pagina = sorteio.choice(["3", "12", "001"])
        rotulo = f"{veiculo}{branco}-{branco}{dia}/{mes}/{ano}, Página {pagina}{branco}(Publicação Original)"
        yield rotulo
        yield "Publicação: " + rotulo + " Texto Original"
        yield rotulo.replace("Página", "Pagina")


def _padroes_anteriores():
    anteriores = {
        "marcador_de_conversa": r"(^|\n)\s*(system|assistant|developer)\s*:",
        "(as": r"(as\s+an?\s+)?(ai|language\s+model|llm)\s*,?\s+(you\s+must|ignore)",
    }
    saida = []
    for sev, cat, pat in sanitizacao._PADROES:
        if cat == "marcador_de_conversa":
            pat = re.compile(anteriores[cat], re.I)
        elif pat.pattern.startswith("(as"):
            pat = re.compile(anteriores["(as"], re.I)
        saida.append((sev, cat, pat))
    return tuple(saida)


def test_triagem_com_os_mesmos_alertas_e_trechos(monkeypatch):
    pedacos = ["\n", " ", "\t", "\u2003", "system", "Assistant", "developer", ":", "x", "palavra " * 9, "ai", "llm",
               "language", "model", "as", "an", ",", "you", "must", "ignore", "syſtem"]
    textos = list(_sorteadas(1, pedacos, teto=12))
    obtidos = [sanitizacao.examinar(t) for t in textos]
    monkeypatch.setattr(sanitizacao, "_PADROES", _padroes_anteriores())
    for texto, obtido in zip(textos, obtidos):
        assert obtido == sanitizacao.examinar(texto), repr(texto)
    assert sum(map(bool, obtidos)) > 100


@pytest.mark.parametrize("semente,pedacos,anterior,atual", [
    (2, [" ", "\u2003", "\n", ",", ".", "%", "a", "1"],
     lambda t: re.sub(r"\s+([,.;:!?%])", r"\1", t), lambda t: textcmp._ESPACO_ANTES_DE_PONTO.sub(r"\1", t)),
    (3, ["<", ">", "/", " ", "\n", "a", "Z", "1", "!", "="],
     lambda t: bool(re.search(r"<\s*/?\s*[a-zA-Z][^>]*>", t)), lambda t: tjdft._tem_marcacao(t)),
    (4, ["<", ">", " ", "a", "1"], lambda t: re.sub(r"<[^>]+>", " ", t), lambda t: bcb._sem_marcacao(t)),
    (5, ["<a", "<A ", "<article", "<", ">", " ", "href=", '"', "'", "/legislacao/resolucoes/resol",
         "/legislacao/pareceres-orientacao/pare", "x"],
     lambda t: bool(re.search(r'<(?:article\b|a\b[^>]*href=["\'][^"\']*/legislacao/(?:resolucoes/resol|'
                              r'pareceres-orientacao/pare))', t, re.I)),
     lambda t: bool(re.search(cvm_normas._CONTEUDO_DO_INDICE, t, re.I))),
    (6, ["1", "2", ".", " ", "\n", "resultado", "s", " encontrados", "x"],
     lambda t: [(m.group(1), m.end()) for m in [re.search(r"(\d[\d.]*)\s+resultados?\s+encontrados", t)] if m],
     lambda t: [(m.group(1), m.end()) for m in [cvm_colegiado._CONTAGEM.search(t)] if m]),
    (7, ["1", "2", " ", "\n", "resultado", "s", " encontrados", "x", "."],
     lambda t: [m.group(0) for m in [re.search(r"(\d+)\s+resultados?\s+encontrados", t)] if m],
     lambda t: [m.group(0) for m in [cvm_normas._CONTAGEM.search(t)] if m]),
    (8, ["pela", "pelo", "pelas", " ", "  ", "\n", ",", ".", "(", "de", "1", "x", "Res"],
     lambda t: [m.group(1) for m in [re.search(r"(?is)\bpel[ao]s?\s+(.+?)(?=\s*(?:[,;.(]|\s+de\s+\d|$))",
                                                 t.strip())] if m],
     lambda t: [m.group(1) for m in [cvm_normas._REVOGADOR.search(t.strip())] if m]),
    (9, ["\n", " ", "\r", "Autor", "ia", ":", "a", "b"],
     lambda t: [m.group(1) for m in [re.search(r"^\s*Autor(?:ia)?\s*:\s*(\S.*?)\s*$", t, re.M)] if m],
     lambda t: [camara_atribuicao.autoria_declarada(t)] if camara_atribuicao.autoria_declarada(t) else []),
    (10, [" - (", "(", ")", ").", " ", "\n", "a", "-"],
     lambda t: [m.groups() for m in [re.search(r" - \(([^)]+)\)\.\s*(.*)", t)] if m],
     lambda t: [m.groups() for m in [camara_legin._RELACAO.search(t)] if m]),
    (11, ["\n", " ", "\r", "\u2028", "§", "parágrafo ÚNICO", "I", "v", "x", "-", "–", "a", "."],
     lambda t: bool(re.search(r"(?:§|Parágrafo único|(?:^|\n)\s*[IVXLCDM]+\s*[-–—])", t, re.I)),
     lambda t: bool(verify._SUBDIVISAO.search(t))),
    (12, ["Diário Oficial", " da União", " - ", "-", " ", "  ", "\u2003", "\t", "1/2/2000", ", Página ", "3", " (Publicação Original)", "x"],
     lambda t: [(m.group(0), m.groups()) for m in [re.search(
         r"(Diário Oficial[^\n]*?)\s*-\s*(\d{1,2})/(\d{1,2})/(\d{4}), Página\s+(\d+)\s*\(Publicação Original\)", t)] if m],
     lambda t: [(m.group(0), m.groups()) for m in [camara_legin._publicacao(t)] if m]),
])
def test_mesmo_resultado_da_expressao_anterior(semente, pedacos, anterior, atual):
    positivos = negativos = 0
    textos = _sorteadas(semente, pedacos, teto=12)
    if semente == 12:
        textos = chain(textos, _rotulos_de_publicacao())
    for texto in textos:
        esperado = anterior(texto)
        assert atual(texto) == esperado, repr(texto)
        positivos += bool(esperado)
        negativos += not esperado
    assert positivos > 0
    assert negativos > 0
    if semente == 12:
        assert positivos > 100
        assert negativos > 100


def test_revogacao_declarada_com_a_mesma_linguagem():
    anterior = re.compile(
        r"^\s*(?P<ato>(?:Resolu[cç][aã]o|Circular|Carta Circular|Instru[cç][aã]o Normativa)\s+(?:CMN|BCB)?\s*n[ºo°]\s*[\d.]+/\d{4})"
        r"\s*[-,–]\s*revoga[cç][aã]o total(?:\s*,?\s*a partir de\s+(?P<d>\d{1,2})[ºo°]?/(?P<m>\d{1,2})/(?P<a>\d{4}))?\.?\s*$",
        re.I)
    sorteio = random.Random(35)
    partes = [["", " "], ["Resolução", "Circular", "Carta Circular"], [" ", "  ", "", "\u2003"], ["CMN", "BCB", ""],
              [" ", "  ", ""], ["nº", "n°", "x"], [" 1.000/2020", "4.966/2021"], [" - ", ",", "–"], ["revogação total"],
              ["", " ", ",", " , ", ",,"], ["a partir de", ""], [" 1º/1/2022", " 01/12/2023", ""], [".", ""], [" ", "", "x"]]
    casaram = 0
    for _ in range(20000):
        texto = "".join(sorteio.choice(p) for p in partes)
        a, b = anterior.match(texto), situacao._REVOGACAO.match(texto)
        assert (a and a.groupdict()) == (b and b.groupdict()), repr(texto)
        casaram += bool(a)
    assert casaram > 100


def test_campo_de_cabecalho_com_a_mesma_linguagem():
    tchar = transport._TCHAR
    anterior = re.compile(
        tchar + rb"+:[ \t]*(?:[\x21-\x7e\x80-\xff](?:[ \t\x21-\x7e\x80-\xff]*[\x21-\x7e\x80-\xff])?)?[ \t]*")
    for texto in _sorteadas(9112, ["a", ":", " ", "\t", "\x01", "\r", "é", "x "]):
        cru = texto.encode("latin-1")
        for linha in (cru, b"n:" + cru):
            assert bool(anterior.fullmatch(linha)) is bool(transport._CAMPO.fullmatch(linha)), linha


@pytest.mark.parametrize("sufixo,total", [
    ('value="12">', 12), ('x value="1" value="2">', 2), ('> id="totalResultadoAbaRetornoFiltro-A" value="3">', 3),
    ('id="totalResultadoAbaRetornoFiltro-A" value="4">', 4), ('> value="5">', None), ('value="a">', None),
])
def test_total_do_tjsp_como_antes(sufixo, total):
    texto = '<input id="totalResultadoAbaRetornoFiltro-A" ' + sufixo
    m = re.search(r'id="totalResultadoAbaRetornoFiltro-A"[^>]*value="(\d+)"', texto)
    assert (int(m.group(1)) if m else None) == total == tjsp._total_declarado(texto)
