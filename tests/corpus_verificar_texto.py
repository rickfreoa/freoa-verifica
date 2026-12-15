"""Corpus sintético da task 76f: tabela fechada, semente fixa, sem rede."""

import hashlib
import json
import random

SEMENTE = 76
OBRAS = (
    "Lei 8.069/1990", "Lei 6.404/1976", "Lei 10.406/2002",
    "Resolução CVM 160/2022", "LC 105/2001", "DL 4.657/1942",
    "ECA", "CC", "LSA", "RCVM 160",
)
FORMAS = (
    "art. {n} da {obra}",
    "{obra}, art. {n}",
    "arts. {n} e {m} da {obra}",
    "art. {n} da {obra} e art. {n} da {outra}",
    "art. {n} da {outra} e art. {n} da {obra}",
    "Art. {n} da {obra}. Conforme a {obra}, aplica-se o art. {m}.",
    "art. {n} da {obra}; o referido art. 3",
    'art. {n} da {obra}: "Texto sintético para confronto."',
    "e do art. {n} da {obra}",
    "a do art. {n} da {obra}",
)


def gerar():
    textos = [
        forma.format(n=n, m=n + 1, obra=obra,
                     outra="Lei 8.069/1990" if "160" in obra else "Resolução CVM 160/2022")
        for obra in OBRAS for forma in FORMAS for n in range(1, 49)
    ]
    textos.extend(f"urn:lex:br:federal:lei:1976-12-15;6404!art{n}" for n in range(1, 49))
    textos.extend([
        "Art. 14 do CC. Conforme o CC, aplica-se o art. 5.",
        "Art. 5 do CC. Conforme o CC, aplica-se o art. 14.",
        "e do art. 121 da Lei 6.404/1976",
        "art. 3 do CC e art. 3 da Resolução CVM 160/2022",
    ])
    textos = list(dict.fromkeys(textos))
    random.Random(SEMENTE).shuffle(textos)
    return textos


def serializar():
    return (json.dumps(gerar(), ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


def hash_corpus():
    return hashlib.sha256(serializar()).hexdigest()
