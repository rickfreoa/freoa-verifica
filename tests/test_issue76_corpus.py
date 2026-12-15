"""I1/I3: observar a resolução real, sem substituir resultado nem evidência."""

import inspect
from dataclasses import asdict

import pytest

from freoa_verifica.service import Verifica
from tests.corpus_verificar_texto import gerar, hash_corpus


def test_hash_e_contagem():
    assert len(gerar()) == len(set(gerar())) == 4756
    assert hash_corpus() == "084292cf5c2f40d73d8ac41ddde97c89afd91103b1ef31c6b9c05431b8edc8ac"


@pytest.mark.parametrize("cenario", ["A", "B", "C"])
def test_invariantes(tmp_path, monkeypatch, proibir_rede, cenario):
    monkeypatch.setenv("FV_OFFLINE", "1")
    monkeypatch.setenv("FV_HOME", str(tmp_path))
    with Verifica(home=tmp_path) as svc:
        if cenario != "A":
            semear(svc)
        chamadas = []
        original = svc._resolve
        publico = svc.verificar_citacao
        lotes = []

        def observar_citacao(*args, **kwargs):
            inicio = len(chamadas)
            resultado = publico(*args, **kwargs)
            lotes.append(chamadas[inicio:])
            return resultado

        def espia(work, *args, **kwargs):
            frame = inspect.currentframe().f_back
            while frame is not None and "cite" not in frame.f_locals:
                frame = frame.f_back
            assert frame is not None, "resolução sem citação observável"
            cite = frame.f_locals["cite"]
            chamadas.append((asdict(work), cite.path))
            return original(work, *args, **kwargs)

        monkeypatch.setattr(svc, "_resolve", espia)
        monkeypatch.setattr(svc, "verificar_citacao", observar_citacao)
        for texto in gerar():
            chamadas.clear()
            lotes.clear()
            saida = svc.verificar_texto(texto, data="2026-12-01" if cenario == "C" else None)
            relatadas = [c for c in saida["citacoes"] if c["parseada"]["work"]]
            assert len(lotes) == len(relatadas), (cenario, texto)
            for lote, c in zip(lotes, relatadas):
                esperado = (c["parseada"]["work"], c["caminho"])
                for par in lote:
                    assert par == esperado, (cenario, texto, par, esperado)
            for c in saida["citacoes"]:
                if c["identity"]["status"] == "verified":
                    assert cenario != "A", (texto, c)
                    for ev in c["identity"]["evidence"]:
                        if ev.get("capture_id"):
                            row = svc.conn.execute(
                                "SELECT w.authority,w.kind,w.number,w.year FROM work w "
                                "JOIN parsed_document p ON p.work_id=w.id WHERE p.capture_id=?",
                                (ev["capture_id"],),
                            ).fetchone()
                            assert row is not None
                            assert dict(zip(("authority", "kind", "number", "year"), row)) == c["parseada"]["work"], (texto, c)
        assert not proibir_rede


def semear(svc):
    """Capturas reais LSA/RCVM usadas em test_verify; nenhuma alteração dos bytes."""
    from freoa_verifica.aliases import WorkKey
    from freoa_verifica.parsers.cvm_docx import parse_cvm_docx
    from freoa_verifica.parsers.planalto import parse_planalto
    from tests.fixture_util import load_fixture, load_meta

    for nome, key, parser, data in (
        ("planalto_lei_6404_1976", WorkKey("federal", "lei", "6404", 1976), parse_planalto, "1976-12-15"),
        ("cvm_resol_160_consolid_docx", WorkKey("cvm", "resolucao", "160", 2022), parse_cvm_docx, "2022-07-13"),
    ):
        body = load_fixture(nome)
        meta = load_meta()[nome]
        svc.indexar_obra(
            source_id="planalto" if key.authority == "federal" else "cvm_normas",
            work_key=key, document=parser(body), body=body, url=meta["url"],
            fetched_at=meta["capturado_em"], work_date=data,
            content_type="text/html; charset=windows-1252" if key.authority == "federal" else None,
        )
