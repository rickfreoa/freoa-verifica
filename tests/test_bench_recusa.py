"""#188/#190: recusa da fachada não é acerto no bench; `fv bench` sai com código 1 quando não conclui."""
from __future__ import annotations

import json

import pytest

from freoa_verifica import cli, derivados
from freoa_verifica.bench import markdown_table, run_bench
from freoa_verifica.service import Verifica
from freoa_verifica.store import repo

CIT = "art. 1 da Lei 9.999/2000"


def _gold(path, casos):
    path.write_text("\n".join(json.dumps(c, ensure_ascii=False) for c in casos), encoding="utf-8")
    return path


class _Gravador:
    """Delega à fachada real e guarda cada resposta recebida pelo bench, na ordem."""

    def __init__(self, svc):
        self.svc = svc
        self.respostas = []

    def verificar_citacao(self, *a, **k):
        r = self.svc.verificar_citacao(*a, **k)
        self.respostas.append(r)
        return r

    def verificar_texto(self, *a, **k):
        r = self.svc.verificar_texto(*a, **k)
        self.respostas.append(r)
        return r


def test_fachada_com_derivados_rebaixados_nao_pontua(tmp_path, monkeypatch):
    monkeypatch.setenv("FV_OFFLINE", "1")
    with Verifica(tmp_path / "home") as svc:
        repo.upsert_work(svc.conn, jurisdiction="br", authority="federal", kind="lei", number="9999", year=2000,
                         label="Lei 9.999/2000")
        derivados.definir(svc.conn, derivados.DERIVED_VERSION - 1)
        svc.conn.commit()
        base = {"citacao": CIT, "fonte": "sintetica"}
        casos = [
            {"id": "m1", "tipo": "mutante", **base},
            {"id": "m2", "tipo": "mutante", "trecho": "inventado", **base},
            {"id": "m3", "tipo": "mutante", "expectativa": {"identity": "not_found"}, **base},
            {"id": "m4", "tipo": "mutante", "expectativa": {"temporal": "unknown"}, **base},
            {"id": "p1", "tipo": "positivo", **base},
            {"id": "p2", "tipo": "positivo", "trecho": "x", **base},
            {"id": "d1", "tipo": "decisao", "texto": CIT, "fonte": "sintetica"},
            {"id": "d2", "tipo": "decisao_falsa", "texto": "acórdão inventado STJ-ZZ-1/2099", "fonte": "sintetica"},
        ]
        gravador = _Gravador(svc)
        rel = run_bench(gravador, _gold(tmp_path / "g.jsonl", casos))
    n = len(casos)
    assert len(gravador.respostas) == n
    for c, bruta in zip(rel["casos"], gravador.respostas):  # bruto intacto, íntegro, citação e decisão
        assert c["resultado"] == bruta and bruta.get("motivo") == "ACERVO_DESATUALIZADO"
    assert rel["status"] == "ok"
    assert all(c["ok"] is False for c in rel["casos"]), rel["casos"]
    assert rel["metricas"]["mutantes"]["casos_ok"] == 0
    assert rel["metricas"]["mutantes"]["falsos_verified"] == 0
    assert rel["metricas"]["indisponibilidade_por_fonte"] == {"sintetica": n}
    assert rel["metricas"]["recusas_da_fachada"] == n
    for c in rel["casos"]:
        assert c["recusa"] == "ACERVO_DESATUALIZADO"
        assert c["resultado"]["status"] == "indisponivel"
    assert rel["gold_suspeitos"] == []


def test_controle_mutante_apurado_continua_ok(verifica_populada, tmp_path):
    svc, *_ = verifica_populada
    gold = _gold(tmp_path / "g.jsonl", [{"id": "m", "tipo": "mutante", "citacao": "art. 254-A da Lei 6.404/76",
                                         "trecho": "A alienação NÃO ocorre do controle de companhia aberta"}])
    rel = run_bench(svc, gold)
    c = rel["casos"][0]
    assert c["resultado"]["identity"]["status"]  # bloco presente
    assert c["ok"] is True and "recusa" not in c
    assert rel["metricas"]["recusas_da_fachada"] == 0


class _Svc:
    def __init__(self, resp):
        self.resp = resp

    def verificar_citacao(self, citacao, trecho=None, data=None):
        return self.resp

    def verificar_texto(self, texto):
        return self.resp


@pytest.mark.parametrize("resp,rotulo", [
    ({"status": "indisponivel", "motivo": "X"}, "X"),
    ({"status": "indisponivel", "reason_code": "R"}, "R"),
    ({"status": "indisponivel"}, "indisponivel"),
    ({}, "resposta_sem_dimensoes"),
    ({"identity": None}, "resposta_sem_dimensoes"),
])
@pytest.mark.parametrize("caso", [
    {"tipo": "mutante"}, {"tipo": "mutante", "trecho": "x"}, {"tipo": "positivo"}, {"tipo": "positivo", "trecho": "x"},
    {"tipo": "mutante", "expectativa": {"temporal": "unknown"}},
    {"tipo": "decisao", "texto": "t"}, {"tipo": "decisao_falsa", "texto": "t"},
])
def test_stub_resposta_sem_dimensoes_e_recusa(tmp_path, resp, rotulo, caso):
    p = _gold(tmp_path / "g.jsonl", [{"id": "c", "citacao": CIT, **caso}])
    rel = run_bench(_Svc(resp), p)
    c = rel["casos"][0]
    assert c["ok"] is False and c["recusa"] == rotulo
    assert c["resultado"] == resp
    assert rel["metricas"]["recusas_da_fachada"] == 1
    assert rel["metricas"]["mutantes"]["casos_ok"] == 0


def test_markdown_traz_recusas_e_diagnostico_de_erro():
    md = markdown_table({"status": "ok", "gold": "g", "total": 0, "metricas": {"recusas_da_fachada": 3}})
    assert "recusas da fachada" in md.lower() and "| 3 |" in md
    md = markdown_table({"status": "erro", "motivo": "gold_ausente", "caminho": "C:/x/g.jsonl"})
    assert "gold_ausente" in md and "C:/x/g.jsonl" in md and "None" not in md


@pytest.mark.parametrize("json_", [False, True])
@pytest.mark.parametrize("com_saida", [False, True])
def test_cli_gold_ausente_sai_1(tmp_path, capsys, monkeypatch, json_, com_saida):
    monkeypatch.setenv("FV_OFFLINE", "1")
    gold = tmp_path / "nao-existe.jsonl"
    saida = tmp_path / "out"
    argv = ["--home", str(tmp_path / "home"), "bench", "--gold", str(gold)]
    if json_:
        argv.append("--json")
    if com_saida:
        argv += ["--saida", str(saida)]
    with pytest.raises(SystemExit) as exc:
        cli.main(argv)
    assert exc.value.code == 1
    out = capsys.readouterr().out
    if json_:
        data = json.loads(out)
        assert data["status"] == "erro" and data["motivo"] == "gold_ausente"
        assert "relatorios" not in data
    else:
        assert "gold_ausente" in out and "nao-existe.jsonl" in out and "None" not in out
    if com_saida:
        assert not saida.exists()


@pytest.mark.parametrize("json_", [False, True])
@pytest.mark.parametrize("com_saida", [False, True])
def test_cli_execucao_concluida_com_caso_divergente_sai_0(tmp_path, capsys, monkeypatch, json_, com_saida):
    monkeypatch.setenv("FV_OFFLINE", "1")
    gold = _gold(tmp_path / "g.jsonl", [{"id": "p", "tipo": "positivo", "citacao": CIT}])
    saida = tmp_path / "out"
    argv = ["--home", str(tmp_path / "home"), "bench", "--gold", str(gold)]
    if json_:
        argv.append("--json")
    if com_saida:
        argv += ["--saida", str(saida)]
    with pytest.raises(SystemExit) as exc:
        cli.main(argv)
    assert exc.value.code == 0
    assert '"ok": false' in capsys.readouterr().out or not json_
    if com_saida:
        assert (saida / "bench-report.json").is_file() and (saida / "bench-report.md").is_file()
