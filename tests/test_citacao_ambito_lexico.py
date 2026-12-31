"""Vocabulário e apresentações do âmbito declarado; entradas sintéticas."""
import pytest

from freoa_verifica.citation import extract, parse_one

FLAG = "norma_fora_do_ambito_federal"

LITERAIS = [
    "Lei 12345/2001 (municipal)", "Lei 12345/2001 -SP", "Lei 12345/2001/SP",
    "Lei 12345/2001 (SP)", "Decreto 12345/2001 (Municipal)",
    "Lei Complementar 12345/2001 (Estadual)", "Constituição do Estado de São Paulo (CF/88)",
    "Decreto 12345/2001, de competência municipal",
    "Lei Complementar 12345/2001, de âmbito exclusivamente estadual",
    "art. 5º do ADCT da Constituição do Estado de São Paulo",
    "Constituição do Estado de São Paulo, de 05.10.1989 (CF/88)",
    "Constituição do Estado de S. Paulo, de 05.10.1989 (CF/88)",
    "Decreto 12345/2001, de abrangência político-administrativa municipal",
    "Lei Complementar 12345/2001, de âmbito local (estadual)",
    "art. 5 do ADCT da própria Constituição Estadual",
    "art. 5 do ADCT integrante da Constituição do Estado de São Paulo",
    "art. 5 da Lei 12345/2001 (Municipal)",
    "Lei Estadual nº 8.078/1990", "Lei nº 8.078/1990 do Estado de São Paulo",
    "art. 6º da Lei nº 8.078/1990 do Município de São Paulo",
    "Constituição Estadual e art. 5 da CF/88",
]

L1 = "estadual estaduais municipal municipais distrital distritais".split()
L2 = [f"{ente} {prep} Aurora" for ente in ["Estado", "Município"]
      for prep in ["de", "do", "da", "dos", "das"]] + [
          f"{pronome} {ente}" for pronome in ["deste", "desse", "neste", "nesse", "este", "esse"]
          for ente in ["Estado", "Município"]] + ["Distrito Federal"]
L4 = ("paulista paulistano paulistana mineiro mineira fluminense carioca gaúcho gaúcha baiano baiana "
      "catarinense paranaense pernambucano pernambucana cearense goiano goiana capixaba paraibano paraibana "
      "potiguar alagoano alagoana sergipano sergipana maranhense piauiense paraense amazonense acreano acreana "
      "rondoniense roraimense amapaense tocantinense sul-mato-grossense mato-grossense brasiliense").split()
L3 = ["do Estado de A", "do Município de A", "de Município de A", "Constituições Estaduais",
      "CE/ZZ", "Lei Orgânica", "Lei Orgânica".replace("â", "a"),
      *[f"{nome} {qualificador}" for nome in ["Constituição", "Carta"]
        for qualificador in ["Estadual", "Municipal", "Distrital", "do Estado", "Paulista", "Mineira",
                            "Fluminense", "Gaúcha", "Gaucha", "Baiana", "Catarinense", "Paranaense",
                            "Pernambucana", "Cearense", "Goiana", "Capixaba", "Paraibana", "Potiguar",
                            "Alagoana", "Sergipana", "Maranhense", "Piauiense", "Paraense", "Amazonense",
                            "Acreana", "Rondoniense", "Roraimense", "Amapaense", "Tocantinense",
                            "Sul-Mato-Grossense", "Mato-Grossense", "Aurorense"]],
      *[f"{artigo} {qualificador}" for artigo in ["a", "da"]
        for qualificador in ["Estadual", "Municipal", "Distrital"]]]
L5 = ["Assembleia Legislativa", "Câmara Legislativa", "Câmara de Vereadores", "Prefeito", "Prefeita",
      "Prefeitura", "Governador", "Governadora", "Vereador", "Vereadora", "Vereadores"]
UFS = "AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split()


def citacoes(texto, metodo, novos=True):
    cs = (extract if metodo == "extract" else parse_one)(texto, apelidos_novos=novos)
    return cs if isinstance(cs, list) else [cs] if cs else []


@pytest.mark.parametrize("texto", LITERAIS)
@pytest.mark.parametrize("metodo", ["extract", "parse_one"])
@pytest.mark.parametrize("novos", [False, True])
def test_t2_apresentacoes_de_ambito(texto, metodo, novos):
    assert all(not (c.work and c.work.authority == "federal")
               and not (c.confidence == "exata" and FLAG not in c.flags)
               for c in citacoes(texto, metodo, novos))


@pytest.mark.parametrize("familia,marcador", [(f, m) for f, ms in enumerate([L1, L2, L3, L4, L5], 1) for m in ms])
@pytest.mark.parametrize("metodo", ["extract", "parse_one"])
def test_t7_alternativas(familia, marcador, metodo):
    separacao = ";" + " " * 298 if marcador == "CE/ZZ" else " " * 299
    cs = citacoes("Lei 12345/2001" + separacao + marcador, metodo)
    assert cs
    assert all(c.work is None and c.confidence == "provavel" and FLAG in c.flags for c in cs)


@pytest.mark.parametrize("uf", UFS)
@pytest.mark.parametrize("separador", [" ", " -", " –", " —", " /", " (", " - ", "\n(\t"])
@pytest.mark.parametrize("metodo", ["extract", "parse_one"])
def test_t7_siglas(uf, separador, metodo):
    cs = citacoes("Lei 12345/2001" + separador + uf + ")", metodo)
    assert len(cs) == 1
    assert cs[0].work is None and cs[0].confidence == "provavel" and FLAG in cs[0].flags
