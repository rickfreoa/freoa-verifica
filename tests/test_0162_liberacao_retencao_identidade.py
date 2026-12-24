"""0162: dados sintéticos em home temporário; nenhuma requisição externa."""

import json
import sqlite3
from datetime import datetime, timezone

import pytest

from freoa_verifica import __version__, cli
from freoa_verifica.orcamento_planalto import Orcamento, Permissao
from freoa_verifica.verify import SourceUnavailable
from tests.test_carga import ambiente, carga  # noqa: F401
from tests.test_carga import capturar, executar, marcas, proibido, semear

ANTES = "2026-12-26T00:00:00+00:00"
CORTE = "2026-12-27T03:00:00+00:00"
AGORA = datetime(2026, 12, 28, tzinfo=timezone.utc)
MOTIVO = "identidade_nao_declarada"


@pytest.fixture(autouse=True)
def relogio(carga, monkeypatch):
    class Fixo(datetime):
        @classmethod
        def now(cls, tz=None):
            return AGORA
    monkeypatch.setattr(carga, "datetime", Fixo)


def reter(svc, motivo=MOTIVO, data=ANTES):
    semear(svc)
    with svc.conn:
        svc.conn.execute("INSERT INTO carga_retencao SELECT urn, ?, ?, 3 FROM indice_federal", (motivo, data))
    return [r[0] for r in svc.conn.execute("SELECT urn FROM carga_retencao ORDER BY urn")]


def registros(svc):
    p = svc.home / "carga-liberacoes.jsonl"
    return [json.loads(linha) for linha in p.read_text(encoding="utf-8").splitlines()] if p.exists() else []


def liberar(carga, svc, **kw):
    return executar(carga, svc, liberar_retencoes_de_identidade=True, decisao="0162: piloto", **kw)


def test_t1_t8_registro_e_idempotencia(carga, ambiente, monkeypatch):
    urns = reter(ambiente)
    monkeypatch.setattr(Orcamento, "permitir", proibido)
    monkeypatch.setattr(Orcamento, "registrar", proibido)
    monkeypatch.setattr(ambiente, "_capture_work", proibido)
    r = liberar(carga, ambiente, limite=0)
    assert list(r.retencoes_liberadas) == urns
    assert not ambiente.conn.execute("SELECT * FROM carga_retencao").fetchall()
    assert registros(ambiente) == [dict(urn=u, motivo=MOTIVO, data=ANTES, tentativas=3,
                                      decisao="0162: piloto", instante=AGORA.isoformat(), versao=__version__)
                                  for u in urns]
    assert marcas(ambiente) == 0
    antes = (ambiente.home / "carga-liberacoes.jsonl").read_bytes()
    assert not liberar(carga, ambiente, limite=0).retencoes_liberadas
    assert (ambiente.home / "carga-liberacoes.jsonl").read_bytes() == antes


def test_t2_captura_normal(carga, ambiente, monkeypatch):
    urns = reter(ambiente)
    chamadas = []
    permitir = Orcamento.permitir

    def reserva(self, finalidade):
        chamadas.append(finalidade)
        return permitir(self, finalidade)

    monkeypatch.setattr(Orcamento, "permitir", reserva)
    monkeypatch.setattr(ambiente, "_capture_work", lambda work, **kw: capturar(ambiente, work))
    r = liberar(carga, ambiente)
    assert list(r.retencoes_liberadas) == urns
    assert r.capturados == marcas(ambiente) == 2
    assert chamadas == ["carga", "carga"]


@pytest.mark.parametrize("data", [CORTE, "2026-12-28T00:00:00+00:00", "2026-12-27T00:00:00-03:00"])
def test_t3_corte(carga, ambiente, data):
    reter(ambiente, data=data)
    assert not liberar(carga, ambiente, limite=0).retencoes_liberadas
    assert len(ambiente.conn.execute("SELECT * FROM carga_retencao").fetchall()) == 2
    assert registros(ambiente) == []


@pytest.mark.parametrize("motivo", ["identidade_do_item_divergente", "resultado_ambiguo", "ausente_na_fonte",
                                   "pagina_base_sem_candidata", "sem_rota", "adct_ausente_na_captura"])
def test_t4_outros_motivos(carga, ambiente, motivo):
    reter(ambiente, motivo=motivo)
    assert not liberar(carga, ambiente, limite=0).retencoes_liberadas
    assert len(ambiente.conn.execute("SELECT * FROM carga_retencao").fetchall()) == 2
    assert registros(ambiente) == []


@pytest.mark.parametrize("decisao", ["", " \t "])
def test_t5_decisao_necessaria(carga, ambiente, decisao):
    reter(ambiente)
    with pytest.raises(ValueError, match="^decisao_necessaria$"):
        executar(carga, ambiente, liberar_retencoes_de_identidade=True, decisao=decisao, limite=0)
    assert len(ambiente.conn.execute("SELECT * FROM carga_retencao").fetchall()) == 2
    assert registros(ambiente) == []


def test_t6_falha_registro(carga, ambiente):
    reter(ambiente)
    (ambiente.home / "carga-liberacoes.jsonl").mkdir()
    with pytest.raises(OSError):
        liberar(carga, ambiente, limite=0)
    assert len(ambiente.conn.execute("SELECT * FROM carga_retencao").fetchall()) == 2
    assert not ambiente.conn.in_transaction


def test_t7_sem_flag(carga, ambiente, monkeypatch):
    reter(ambiente)
    monkeypatch.setattr(ambiente, "_capture_work", proibido)
    monkeypatch.setattr(Orcamento, "permitir", proibido)
    r = executar(carga, ambiente)
    assert r.retidos == 2
    assert not r.retencoes_liberadas
    assert registros(ambiente) == []


def test_t9_nova_quarentena(carga, ambiente, monkeypatch):
    reter(ambiente)

    def falha(*a, **kw):
        raise SourceUnavailable("planalto:IDENTIDADE_NAO_DECLARADA")

    monkeypatch.setattr(ambiente, "_capture_work", falha)
    assert liberar(carga, ambiente).retidos == 2
    assert [tuple(r) for r in ambiente.conn.execute("SELECT data, tentativas FROM carga_retencao")] == [
        (AGORA.isoformat(), 1), (AGORA.isoformat(), 1)]
    monkeypatch.setattr(Orcamento, "permitir", proibido)
    monkeypatch.setattr(ambiente, "_capture_work", proibido)
    assert not liberar(carga, ambiente).retencoes_liberadas
    assert len(registros(ambiente)) == 2


def test_t10_offline(carga, ambiente, monkeypatch):
    urns = reter(ambiente)
    monkeypatch.setenv("FV_OFFLINE", "1")
    monkeypatch.setattr(Orcamento, "permitir", proibido)
    monkeypatch.setattr(Orcamento, "registrar", proibido)
    monkeypatch.setattr(ambiente, "_capture_work", proibido)
    r = liberar(carga, ambiente)
    assert list(r.retencoes_liberadas) == urns
    assert r.interrompido == "offline"
    assert len(registros(ambiente)) == 2
    assert marcas(ambiente) == 0


@pytest.mark.parametrize("decisao", ["", " ", "0162: piloto"])
def test_cli(carga, ambiente, capsys, decisao):
    urns = reter(ambiente)
    with pytest.raises(SystemExit) as exc:
        cli.main(["--home", str(ambiente.home), "acervo", "carregar", "--fase", "nucleo", "--limite", "0",
                  "--liberar-retencoes-de-identidade", "--decisao", decisao, "--json"])
    assert exc.value.code == 2
    saida = capsys.readouterr()
    if decisao.strip():
        assert json.loads(saida.out)["retencoes_liberadas"] == urns
    else:
        assert "decisao_necessaria" in saida.err
        assert len(ambiente.conn.execute("SELECT * FROM carga_retencao").fetchall()) == 2
        assert registros(ambiente) == []


def test_orcamento_negado(carga, ambiente, monkeypatch):
    urns = reter(ambiente)
    monkeypatch.setattr(Orcamento, "permitir", lambda *a: Permissao(False, "teto", 0))
    monkeypatch.setattr(Orcamento, "registrar", proibido)
    monkeypatch.setattr(ambiente, "_capture_work", proibido)
    r = liberar(carga, ambiente)
    assert list(r.retencoes_liberadas) == urns
    assert r.interrompido == "orcamento"
    assert marcas(ambiente) == 0


def test_falha_fsync_preserva_todas_as_retencoes(carga, ambiente, monkeypatch):
    reter(ambiente)
    caminho = ambiente.home / "carga-liberacoes.jsonl"
    caminho.write_text('{"anterior": true}\n', encoding="utf-8")
    antes = caminho.read_bytes()

    def falha(*a):
        raise OSError("fsync indisponivel")

    monkeypatch.setattr(carga.os, "fsync", falha)
    with pytest.raises(OSError, match="fsync indisponivel"):
        liberar(carga, ambiente, limite=0)
    assert len(ambiente.conn.execute("SELECT * FROM carga_retencao").fetchall()) == 2
    assert not ambiente.conn.execute("SELECT * FROM meta WHERE key LIKE 'carga_liberacao_0162:%'").fetchall()
    assert caminho.read_bytes() == antes


def test_falha_remocao_reverte_lote_e_recibos(carga, ambiente):
    reter(ambiente)
    ambiente.conn.execute("CREATE TEMP TRIGGER impedir_segunda BEFORE DELETE ON carga_retencao "
                         "WHEN OLD.urn LIKE '%;2' BEGIN SELECT RAISE(ABORT, 'falha_remocao'); END")
    with pytest.raises(sqlite3.IntegrityError, match="falha_remocao"):
        liberar(carga, ambiente, limite=0)
    assert len(ambiente.conn.execute("SELECT * FROM carga_retencao").fetchall()) == 2
    assert not ambiente.conn.execute("SELECT * FROM meta WHERE key LIKE 'carga_liberacao_0162:%'").fetchall()
    assert registros(ambiente) == []


def test_diario_preparado_sem_commit_reaplicavel(carga, ambiente):
    urns = reter(ambiente)
    preparados = [dict(urn=u, motivo=MOTIVO, data=ANTES, tentativas=3,
                       decisao="0162: piloto", instante=AGORA.isoformat(), versao=__version__) for u in urns]
    caminho = ambiente.home / "carga-liberacoes.jsonl"
    caminho.write_text("".join(json.dumps(r) + "\n" for r in preparados), encoding="utf-8")
    antes = caminho.read_bytes()
    assert list(liberar(carga, ambiente, limite=0).retencoes_liberadas) == urns
    assert caminho.read_bytes() == antes
    recibos = ambiente.conn.execute("SELECT value FROM meta WHERE key LIKE 'carga_liberacao_0162:%'").fetchall()
    assert sorted(json.loads(r[0])["urn"] for r in recibos) == urns


def test_cli_sem_flag_campo_vazio(carga, ambiente, capsys):
    reter(ambiente)
    with pytest.raises(SystemExit):
        cli.main(["--home", str(ambiente.home), "acervo", "carregar", "--fase", "nucleo", "--limite", "0", "--json"])
    assert json.loads(capsys.readouterr().out)["retencoes_liberadas"] == []


def test_rollback_nao_apaga_escrita_posterior_ao_lock(carga, ambiente, monkeypatch):
    reter(ambiente)
    caminho = ambiente.home / "carga-liberacoes.jsonl"
    concorrente = b'{"outro_escritor": true}\n'

    class Conexao:
        def __getattr__(self, nome):
            return getattr(ambiente.conn, nome)

        def rollback(self):
            ambiente.conn.rollback()
            # Outro escritor pode adquirir BEGIN IMMEDIATE assim que sai o lock.
            with caminho.open("ab") as arquivo:
                arquivo.write(concorrente)

    original = carga.os.fsync
    chamadas = []

    def falha_primeira(fd):
        chamadas.append(fd)
        if len(chamadas) == 1:
            raise OSError("primeiro fsync")
        return original(fd)

    monkeypatch.setattr(carga.os, "fsync", falha_primeira)
    with pytest.raises(OSError, match="primeiro fsync"):
        carga.liberar_retencoes_identidade(Conexao(), ambiente.home, "0162: piloto", agora=AGORA)
    assert caminho.read_bytes() == concorrente


def test_liberacao_preserva_pre_voo_real(carga, ambiente, monkeypatch):
    from freoa_verifica.politica_captura import exigir_planalto_0098

    urns = reter(ambiente)
    monkeypatch.setattr(carga, "exigir_planalto_0098", exigir_planalto_0098)
    monkeypatch.setattr(Orcamento, "permitir", proibido)
    monkeypatch.setattr(Orcamento, "registrar", proibido)
    monkeypatch.setattr(ambiente, "_capture_work", proibido)
    r = liberar(carga, ambiente)
    assert list(r.retencoes_liberadas) == urns
    assert r.interrompido == "fonte_indisponivel"
    assert marcas(ambiente) == 0


def test_interrupcao_depois_do_commit_preserva_diario(carga, ambiente):
    reter(ambiente)

    class Conexao:
        def __getattr__(self, nome):
            return getattr(ambiente.conn, nome)

        def commit(self):
            ambiente.conn.commit()
            raise KeyboardInterrupt("interrupcao depois do commit")

    with pytest.raises(KeyboardInterrupt):
        carga.liberar_retencoes_identidade(Conexao(), ambiente.home, "0162: piloto", agora=AGORA)
    assert not ambiente.conn.execute("SELECT * FROM carga_retencao").fetchall()
    assert len(ambiente.conn.execute("SELECT * FROM meta WHERE key LIKE 'carga_liberacao_0162:%'").fetchall()) == 2
    assert len(registros(ambiente)) == 2


def test_outra_liberacao_apos_rollback_preservada(carga, ambiente):
    reter(ambiente)

    class Conexao:
        def __getattr__(self, nome):
            return getattr(ambiente.conn, nome)

        def commit(self):
            raise OSError("commit recusado")

        def rollback(self):
            ambiente.conn.rollback()
            carga.liberar_retencoes_identidade(ambiente.conn, ambiente.home, "0162: segunda", agora=AGORA)

    with pytest.raises(OSError, match="commit recusado"):
        carga.liberar_retencoes_identidade(Conexao(), ambiente.home, "0162: primeira", agora=AGORA)
    assert not ambiente.conn.execute("SELECT * FROM carga_retencao").fetchall()
    assert len(registros(ambiente)) == 2
    assert all(r["decisao"] == "0162: segunda" for r in registros(ambiente))
