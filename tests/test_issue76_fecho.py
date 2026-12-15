"""Exemplo reduzido de I1: a reextração isolada perde a restrição contextual."""

import inspect

from freoa_verifica.aliases import WorkKey
from freoa_verifica.service import Verifica


def test_i1_contexto_cc_nao_resolve_caminho_ausente(tmp_path, monkeypatch, proibir_rede):
    monkeypatch.setenv("FV_OFFLINE", "1")
    monkeypatch.setenv("FV_HOME", str(tmp_path))
    with Verifica(home=tmp_path) as svc:
        vistos = []
        original = svc._resolve

        def espia(work, *args, **kwargs):
            frame = inspect.currentframe().f_back
            while frame is not None and "cite" not in frame.f_locals:
                frame = frame.f_back
            assert frame is not None
            vistos.append((work, frame.f_locals["cite"].path))
            return original(work, *args, **kwargs)

        monkeypatch.setattr(svc, "_resolve", espia)
        out = svc.verificar_texto("art. 3 do CC e art. 3 da Resolução CVM 160/2022")
        cc = next(c for c in out["citacoes"] if c["parseada"]["work"]["number"] == "10406")
        assert cc["caminho"] is None
        assert cc["identity"]["status"] != "verified"
        resolucoes_cc = [path for work, path in vistos if work == WorkKey("federal", "lei", "10406", 2002)]
        assert resolucoes_cc
        assert all(path == cc["caminho"] for path in resolucoes_cc), (resolucoes_cc, cc)
        assert not proibir_rede
