"""Decisão XXXX: `indexar-federal --nucleo` confirma o progresso e a chamada seguinte retoma.

Home em tmp_path, resolvedor falso, sem rede. Contagens por conexão nova após cli.main.
"""

import json
import sqlite3

import pytest

from freoa_verifica import cli, indice_federal as indice
from freoa_verifica.connectors import normas_leg
from freoa_verifica.connectors.base import Candidate, Unavailable
from freoa_verifica.store.db import connect

TETO = 12


def entrada(numero, especie="lei", ano=2020):
    return dict(especie=especie, numero=numero, ano=ano, rotulo=f"ato {numero}", conferir=False)


def com_cf(entradas):
    """CF primeiro, como no arquivo real: o INSERT local abre a transação do chamador,
    de modo que o RELEASE dos savepoints seguintes não confirma nada sozinho."""
    return [dict(especie="constituicao", numero=None, ano=1988, rotulo="CF", conferir=False), *entradas]


def candidato(urn):
    return Candidate("normas_leg", "x", "x", metadata={"urn": urn})


def urn_de(key):
    return f"urn:lex:br:federal:{key['tipo'].replace('_', '.')}:{key['ano']}-03-17;{key['numero']}"


class Resolvedor:
    """Responde tudo; com `teto`, levanta teto_de_chamada após `teto` consultas por instância."""

    def __init__(self, teto=None, respostas=None):
        self.teto, self.respostas, self.chamadas = teto, respostas or {}, []

    def resolve(self, key):
        if self.teto is not None and len(self.chamadas) >= self.teto:
            raise Unavailable("teto_de_chamada")
        self.chamadas.append(key)
        if key["numero"] in self.respostas:
            r = self.respostas[key["numero"]]
            if isinstance(r, Exception):
                raise r
            return r
        return candidato(urn_de(key))


@pytest.fixture
def nucleo(tmp_path, monkeypatch):
    def gravar(entradas):
        p = tmp_path / "nucleo.json"
        p.write_text(json.dumps(entradas), encoding="utf-8")
        monkeypatch.setattr(indice, "NUCLEO_TITULAR", p)
    return gravar


@pytest.fixture
def rodar(tmp_path, monkeypatch, capsys):
    """Uma invocação do CLI; devolve (exit, saída JSON, resolvedor)."""

    def _rodar(**kw):
        r = Resolvedor(**kw)
        monkeypatch.setattr(normas_leg, "NormasLegConnector", lambda *, home: r)
        code = 0
        try:
            cli.main(["--home", str(tmp_path), "acervo", "indexar-federal", "--nucleo", "--json"])
        except SystemExit as exc:
            code = exc.code or 0
        return code, json.loads(capsys.readouterr().out), r
    return _rodar


@pytest.fixture
def linhas(tmp_path):
    def _linhas():
        c = connect(tmp_path / "verifica.sqlite3")
        try:
            return c.execute("SELECT count(*) FROM indice_federal").fetchone()[0]
        finally:
            c.close()
    return _linhas


def test_1_completo_persiste(nucleo, rodar, linhas):
    nucleo(com_cf([entrada(i) for i in (1, 2, 3)]))
    code, out, _ = rodar()
    assert code == 0 and out["status"] == "ok"
    assert linhas() == 4


def test_2_teto_parcial_persiste_12(nucleo, rodar, linhas):
    nucleo(com_cf([entrada(i) for i in range(1, 31)]))
    code, out, r = rodar(teto=TETO)
    assert code == 2 and out["status"] == "parcial"
    assert len(r.chamadas) == TETO
    assert linhas() == TETO + 1


def test_3_retoma_sem_reconsultar(nucleo, rodar, linhas):
    nucleo(com_cf([entrada(i) for i in range(1, 31)]))
    vistas = []
    for esperado_presentes, esperado_code, esperado_linhas in ((0, 2, 13), (13, 2, 25), (25, 0, 31)):
        code, out, r = rodar(teto=TETO)
        assert (out["presentes"], code, linhas()) == (esperado_presentes, esperado_code, esperado_linhas)
        vistas += [c["numero"] for c in r.chamadas]
    assert len(vistas) == len(set(vistas)) == 30


def test_4_nucleo_completo_nao_consulta(nucleo, rodar, linhas):
    nucleo([entrada(i) for i in (1, 2, 3)])
    rodar()
    code, out, r = rodar()
    assert code == 0 and out["presentes"] == 3 and out["semeados"] == 0
    assert r.chamadas == [] and linhas() == 3


def test_5_arquivo_real_4_chamadas(rodar, linhas):
    vistas = []
    for esperado in (14, 26, 38, 50):
        _, _, r = rodar(teto=TETO)
        assert linhas() == esperado
        vistas += [c["numero"] for c in r.chamadas]
        assert all(c["tipo"] != "constituicao" for c in r.chamadas)
    assert len(vistas) == len(set(vistas)) == 48


def test_6_http_403_no_segundo_preserva_primeiro(nucleo, rodar, linhas):
    nucleo([entrada(i) for i in (1, 2, 3)])
    code, out, _ = rodar(respostas={2: Unavailable("http_403", "recusa_identificado", {"status": 403})})
    assert code == 2 and out["status"] == "parcial"
    assert out["falhas"] == [["ato 2", "unavailable:http_403"], ["ato 3", "nao_tentado"]]
    assert linhas() == 1


def test_7_identidade_divergente_nao_entra(nucleo, rodar, linhas):
    nucleo([entrada(i) for i in (1, 2, 3)])
    code, out, _ = rodar(respostas={2: candidato("urn:lex:br:federal:lei:2020-01-01;99")})
    assert code == 2 and out["falhas"] == [["ato 2", "identidade_divergente"]]
    assert linhas() == 2


def test_8_erro_sql_propaga_sem_confirmar(nucleo, tmp_path, monkeypatch):
    nucleo(com_cf([entrada(i) for i in (1, 2, 3)]))
    c = connect(tmp_path / "verifica.sqlite3")
    c.execute("CREATE TRIGGER recusa AFTER INSERT ON indice_federal "
              "WHEN NEW.numero='2' BEGIN SELECT RAISE(FAIL, 'teste'); END")
    c.commit()
    c.close()
    monkeypatch.setattr(normas_leg, "NormasLegConnector", lambda *, home: Resolvedor())
    with pytest.raises(sqlite3.IntegrityError):
        cli.main(["--home", str(tmp_path), "acervo", "indexar-federal", "--nucleo", "--json"])
    c = connect(tmp_path / "verifica.sqlite3")
    try:
        assert c.execute("SELECT count(*) FROM indice_federal").fetchone()[0] == 0
    finally:
        c.close()


def _conta(tmp_path):
    c = connect(tmp_path / "verifica.sqlite3")
    try:
        return c.execute("SELECT count(*) FROM indice_federal").fetchone()[0]
    finally:
        c.close()


@pytest.mark.parametrize("falha", ["sql", "runtime", "valor"])
def test_8b_excecao_na_retomada_nao_confirma_nada(nucleo, rodar, tmp_path, monkeypatch, falha):
    """Retomada com CF/ADCT presentes (nenhum INSERT abre transação): a exceção não confirma itens."""
    nucleo(com_cf([entrada(i) for i in range(1, 31)]))
    rodar(teto=TETO)
    antes = _conta(tmp_path)
    assert antes == TETO + 1
    if falha == "sql":
        c = connect(tmp_path / "verifica.sqlite3")
        c.execute("CREATE TRIGGER recusa AFTER INSERT ON indice_federal "
                  "WHEN NEW.numero='15' BEGIN SELECT RAISE(FAIL, 'teste'); END")
        c.commit()
        c.close()
        r, esperado = Resolvedor(), sqlite3.IntegrityError
    else:
        exc = RuntimeError("x") if falha == "runtime" else ValueError("x")
        r, esperado = Resolvedor(respostas={15: exc}), type(exc)
    monkeypatch.setattr(normas_leg, "NormasLegConnector", lambda *, home: r)
    with pytest.raises(esperado):
        cli.main(["--home", str(tmp_path), "acervo", "indexar-federal", "--nucleo", "--json"])
    assert _conta(tmp_path) == antes
