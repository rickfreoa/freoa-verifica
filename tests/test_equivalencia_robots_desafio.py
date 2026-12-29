"""Casamento de robots e poda de biblioteca lateral: comparação com um avaliador de referência em entradas pequenas."""
import random
import re

import pytest

from freoa_verifica.connectors import camara_robots as rb
from freoa_verifica.connectors import challenge


def _referencia_robots(padrao: str, caminho: str) -> bool:
    """RFC 9309 §2.2.2 por programação dinâmica: `*` casa qualquer sequência; `$` final ancora o fim."""
    ancorado = padrao.endswith("$")
    p = rb.normalizar((padrao[:-1] if ancorado else padrao).encode())
    s = rb.normalizar(caminho.encode())
    if not ancorado:
        p += b"*"  # regra sem `$` é prefixo
    alcance = {0}  # posições do caminho já cobertas
    for octeto in p:
        if not alcance:
            return False
        if octeto == ord("*"):
            alcance = set(range(min(alcance), len(s) + 1))
        else:
            alcance = {i + 1 for i in alcance if i < len(s) and s[i] == octeto}
    return len(s) in alcance


def test_casamento_do_robots_igual_ao_avaliador_de_referencia():
    sorteio = random.Random(9309)
    pedacos = ["a", "b", "/", ".", "?", "$", "%", "%2A", "%61", "é", "ab", "\n"]
    for _ in range(30000):
        padrao = sorteio.choice("/*") + "".join(sorteio.choice(pedacos + ["*", "*"]) for _ in range(sorteio.randint(0, 6)))
        padrao += sorteio.choice(["", "$"])
        caminho = "/" + "".join(sorteio.choice(pedacos + ["*"]) for _ in range(sorteio.randint(0, 9)))
        achado = rb._casa(padrao, rb.normalizar(caminho.encode()))
        assert (achado is not None) is _referencia_robots(padrao, caminho), (padrao, caminho)
        if achado is not None:  # a especificidade são os octetos do padrão normalizado, com `*` e `$` contados
            corpo = padrao[:-1] if padrao.endswith("$") else padrao
            assert achado == sum(len(rb.normalizar(x.encode())) for x in corpo.split("*")) + corpo.count("*") \
                + padrao.endswith("$"), padrao


def test_grupos_repetidos_entram_uma_vez_cada_na_ordem_do_primeiro_token():
    texto = "User-agent: *\nAllow: /a\nUser-agent: GPTBot\nDisallow: /b\nUser-agent: *\nAllow: /a\n"
    decisao = rb.decidir(rb.interpretar(texto), "/b")
    assert decisao.grupos_considerados == (("*",), ("*",), ("gptbot",))  # iguais no conteúdo, distintos no arquivo
    assert decisao.por_token["GPTBot"] == rb.PROIBIDO


@pytest.mark.parametrize("padrao,caminho,especificidade", [  # valores contados à mão, em octetos já codificados
    ("/a", "/ab", 2), ("/a$", "/a", 3), ("/a$", "/ab", None), ("*", "/", 1), ("/*$", "/qualquer", 3),
    ("/*.pdf$", "/x.pdf", 7), ("/a**b", "/axxb", 5), ("/%61b", "/ab", 3), ("/~", "/%7E", 2),
    ("/é", "/%c3%a9x", 7), ("/a%2fb", "/a%2Fb", 6), ("/a%2Fb", "/a/b", None),
    ("/á*é$", "/%C3%A1x%C3%A9", 15), ("/ab*ab$", "/abab", 7), ("/ab*ab$", "/ab", None),
])
def test_casamento_e_especificidade_do_robots(padrao, caminho, especificidade):
    assert rb._casa(padrao, rb.normalizar(caminho.encode())) == especificidade


# --- biblioteca lateral ----------------------------------------------------------------------------------------
_REFERENCIA_LATERAL = re.compile(
    r'''<script\b[^>]*\bsrc\s*=\s*(?:"[^"]*(?:recaptcha|hcaptcha)[^"]*"|'[^']*(?:recaptcha|hcaptcha)[^']*'|[^\s>]*(?:recaptcha|hcaptcha)[^\s>]*)[^>]*>\s*</script\s*>''',
    re.I)


def test_poda_de_biblioteca_lateral_igual_a_expressao_de_referencia():
    sorteio = random.Random(45)
    pedacos = ["<script", "<SCRIPT", "<scripts", "<ſcript", " ", "\n", "\u00a0", " src", "src", "data-src", "xsrc", "ſrc", "=", '"', "'",
               ">", "<", "</script", "</script>", "recaptcha", "hCaptcha", "captcha", "a", "/", "-", " x=1"]
    modelos = ["<script", " src=", '"', "recaptcha", '"', ">", "</script>"]
    for i in range(60000):
        partes = [sorteio.choice(pedacos) for _ in range(sorteio.randint(1, 14))]
        if i % 2:  # metade parte de um elemento bem formado e o perturba, para exercitar os casamentos
            partes = modelos * sorteio.randint(1, 2)
            for _ in range(sorteio.randint(0, 4)):
                k = sorteio.randrange(len(partes))
                partes[k:k + sorteio.randint(0, 1)] = [sorteio.choice(pedacos)]
        texto = "".join(partes)
        assert challenge._sem_biblioteca_lateral(texto) == _REFERENCIA_LATERAL.sub("", texto), repr(texto)


@pytest.mark.parametrize("texto", [
    '<script src="https://www.google.com/recaptcha/api.js" async></script>',
    "<SCRIPT defer SRC = https://js.hcaptcha.com/1/api.js >\n</script >",
    '<script src="a>b/recaptcha"></script><p>x</p>',
    '<script src=recaptcha src="outra"></script>',
    '<script <script src="recaptcha"></script>',
])
def test_biblioteca_lateral_continua_removida(texto):
    assert challenge._sem_biblioteca_lateral(texto) == _REFERENCIA_LATERAL.sub("", texto) != texto
