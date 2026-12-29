"""Regressão: a conferência aponta registros que não correspondem ao item da ata, sem escrever nada. Dado sintético."""

from __future__ import annotations

import hashlib
import importlib.util
import shlex
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

from freoa_verifica.connectors import cvm_colegiado as cvm
from freoa_verifica.semente import SementeSync
from freoa_verifica.service import Verifica
from freoa_verifica.transport import Response

pytestmark = pytest.mark.repositorio  # lê scripts/ do checkout

RAIZ = Path(__file__).resolve().parents[1]
ANO = datetime.now().year
URL = f"https://conteudo.cvm.gov.br/decisoes/{ANO}/{ANO}0107_R1/{ANO}0107_R1.html"
CURTO = '<p class="text-uppercase">OUTROS</p>'


@pytest.fixture(autouse=True)
def _offline(monkeypatch, proibir_rede):
    monkeypatch.setenv("FV_OFFLINE", "1")
    yield
    assert proibir_rede == []


def _numerado(n: int) -> str:
    return (f'<p class="text-uppercase">ASSUNTO {n} - PROC. 19957.00000{n}/2020-0{n}</p>'
            f"<p>Deliberação marca{n} da reunião, texto sintético longo que pertence somente ao item {n}.</p>")


ATA = (_numerado(1), CURTO, _numerado(3), _numerado(4), _numerado(5))


def _coleta(home: Path, monkeypatch, *blocos: str, cabecalho: str = "",
            codificacao: str = "utf-8") -> None:
    corpo = f"<article><h2>ATA SINTÉTICA</h2>{''.join(blocos)}</article>".encode(codificacao)
    headers = {"content-type": cabecalho} if cabecalho else {}

    def fetch(url, **kwargs):
        return Response(url, url, 200, headers, corpo, hashlib.sha256(corpo).hexdigest(),
                        datetime.now(timezone.utc).isoformat(), [], "text/html")

    with monkeypatch.context() as m:
        m.setattr(cvm, "connector_fetch", fetch)
        connector = cvm.CvmColegiadoConnector()
        connector.search = lambda q, **kw: [connector.resolve(URL)]
        with Verifica(home) as svc:
            svc._connectors["cvm_colegiado"] = connector
            engine = SementeSync(svc, rate_delay=0)
            engine.corpus["jurisprudencia"]["cvm_colegiado_desde"] = ANO
            engine.sync_cvm_colegiado()


def _sql(home: Path, *comandos: str) -> None:
    conn = sqlite3.connect(home / "verifica.sqlite3")
    for comando in comandos:
        conn.execute(comando)
    conn.commit()
    conn.close()


def _adultera_captura(home: Path, comando: str) -> None:
    """A captura é imutável no banco: o teste tira os gatilhos para simular um recibo diferente."""
    conn = sqlite3.connect(home / "verifica.sqlite3")
    gatilhos = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='trigger' AND tbl_name='capture'")]
    conn.close()
    _sql(home, *(f"DROP TRIGGER {nome}" for nome in gatilhos), comando)


def _diverge(home: Path) -> None:
    """Prepara registros sintéticos para conferir a cobertura da coleta e a concordância do texto."""
    tres = "(SELECT id FROM decision WHERE official_id LIKE '%#3')"
    _sql(home, f"DELETE FROM decision_document WHERE decision_id IN {tres}",
         f"DELETE FROM decision_document_historico WHERE decision_id IN {tres}",
         "DELETE FROM decision WHERE official_id LIKE '%#3'",
         "UPDATE decision_document SET text=text||' x' WHERE decision_id IN "
         "(SELECT id FROM decision WHERE official_id LIKE '%#4' OR official_id LIKE '%#5')",
         "DELETE FROM sync_state WHERE fonte='cvm_colegiado_doc' AND chave LIKE '%#5'")


def _modulo():
    spec = importlib.util.spec_from_file_location("conferir_atas_cvm", RAIZ / "scripts" / "conferir_atas_cvm.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def _arvore(home: Path) -> dict[str, bytes]:
    return {str(p.relative_to(home)): p.read_bytes() if p.is_file() else b"" for p in home.rglob("*")}


def _conferir(home: Path, capsys) -> tuple[int, dict[str, str]]:
    """(saída, número do item → motivo), conferindo que nada mudou no diretório e que o texto não vaza."""
    modulo = _modulo()
    antes = _arvore(home)
    capsys.readouterr()
    codigo = modulo.main(["--home", str(home)])
    saida = capsys.readouterr().out
    assert _arvore(home) == antes
    assert "marca" not in saida
    return codigo, {a.split()[0].rsplit("#", 1)[-1]: a.split()[-1]
                    for a in saida.splitlines() if a.startswith("reuniao=")}


DIVERGENTE = {"3": "item_possivelmente_ausente", "4": "texto_diverge", "5": "texto_diverge"}
# a coleta comum refaz só o que não tem marco (#5)
APOS_COLETA_COMUM = {"3": "item_possivelmente_ausente", "4": "texto_diverge"}
# formato de acervo anterior: o texto integral do item só como 'ementa'
COMO_ATE_1_1 = ("DELETE FROM decision_document WHERE kind='ementa'",
                "UPDATE decision_document SET kind='ementa' WHERE kind='inteiro_teor'")


def test_banco_sao_nao_e_apontado(tmp_path, monkeypatch, capsys):
    _coleta(tmp_path, monkeypatch, *ATA)
    assert _conferir(tmp_path, capsys) == (0, {})
    _sql(tmp_path, *COMO_ATE_1_1)
    assert _conferir(tmp_path, capsys) == (0, {})


@pytest.mark.parametrize("formato", [(), COMO_ATE_1_1], ids=["atual", "so_ementa"])
def test_registro_que_nao_corresponde_ao_item_e_apontado(formato, tmp_path, monkeypatch, capsys):
    _coleta(tmp_path, monkeypatch, *ATA)
    _diverge(tmp_path)
    if not formato:
        assert _conferir(tmp_path, capsys) == (1, DIVERGENTE)
    _coleta(tmp_path, monkeypatch, *ATA)
    _sql(tmp_path, *formato)
    assert _conferir(tmp_path, capsys) == (1, APOS_COLETA_COMUM)


@pytest.mark.parametrize("com_coluna", [True, False], ids=["atual", "antes_da_014"])
def test_cabecalho_guardado_decide_a_codificacao(com_coluna, tmp_path, monkeypatch, capsys):
    _coleta(tmp_path, monkeypatch, *ATA, cabecalho="text/html; charset=windows-1252", codificacao="cp1252")
    if not com_coluna:
        _sql(tmp_path, "ALTER TABLE capture DROP COLUMN content_type")
    assert _conferir(tmp_path, capsys) == (0, {})


def test_charset_ilegivel_e_nao_conferido(tmp_path, monkeypatch, capsys):
    _coleta(tmp_path, monkeypatch, _numerado(1), _numerado(2))
    _adultera_captura(tmp_path, "UPDATE capture SET content_type='text/html; charset=inexistente'")
    codigo, achados = _conferir(tmp_path, capsys)
    assert codigo == 3 and set(achados.values()) == {"nao_conferido"}


def test_sem_blobs_e_nao_conferido_e_nao_recria_a_pasta(tmp_path, monkeypatch, capsys):
    _coleta(tmp_path, monkeypatch, _numerado(1), _numerado(2))
    (tmp_path / "blobs").rename(tmp_path / "guardados")
    codigo, achados = _conferir(tmp_path, capsys)
    assert codigo == 3  # os dois registros e a própria ata, cujos ausentes não puderam ser procurados
    assert achados == dict.fromkeys(["1", "2", f"reuniao={ANO}0107-R1"], "nao_conferido")
    assert not (tmp_path / "blobs").exists()


def test_sem_documento_e_nao_conferido_e_prevalece_sobre_divergencia(tmp_path, monkeypatch, capsys):
    _coleta(tmp_path, monkeypatch, *ATA)
    _diverge(tmp_path)
    _sql(tmp_path, "DELETE FROM decision_document WHERE decision_id IN "
                   "(SELECT id FROM decision WHERE official_id LIKE '%#1')")
    assert _conferir(tmp_path, capsys) == (3, {**DIVERGENTE, "1": "nao_conferido"})


def test_recibo_de_outro_numero_e_apontado_mesmo_com_texto_igual(tmp_path, monkeypatch, capsys):
    _coleta(tmp_path, monkeypatch, _numerado(1), _numerado(2))
    _adultera_captura(tmp_path, "UPDATE capture SET url=replace(url,'#2','#1')")
    assert _conferir(tmp_path, capsys) == (1, {"2": "recibo_diverge"})


def test_recibo_com_digito_largo_e_o_mesmo_numero(tmp_path, monkeypatch, capsys):
    _coleta(tmp_path, monkeypatch, _numerado(1), _numerado(2))
    _adultera_captura(tmp_path, "UPDATE capture SET url=replace(url,'#2','#\uff12')")
    assert _conferir(tmp_path, capsys) == (0, {})


def test_ementa_de_outra_captura_e_conferida_mesmo_com_inteiro_teor_certo(tmp_path, monkeypatch, capsys):
    _coleta(tmp_path, monkeypatch, *ATA)
    de_outra = "(SELECT capture_id FROM decision_document d JOIN decision x ON x.id=d.decision_id "\
               "WHERE x.official_id LIKE '%#1' LIMIT 1)"
    _sql(tmp_path, f"UPDATE decision_document SET text=text||' x', capture_id={de_outra} WHERE kind='ementa' AND "
                   "decision_id IN (SELECT id FROM decision WHERE official_id LIKE '%#4' OR official_id LIKE '%#5')")
    assert _conferir(tmp_path, capsys) == (1, {"4": "texto_diverge", "5": "texto_diverge"})


def test_ata_so_com_captura_aponta_possiveis_ausentes(tmp_path, monkeypatch, capsys):
    _coleta(tmp_path, monkeypatch, *ATA)
    _sql(tmp_path, "DELETE FROM decision_document", "DELETE FROM decision_document_historico",
         "DELETE FROM decision")
    codigo, achados = _conferir(tmp_path, capsys)
    assert codigo == 1 and achados == dict.fromkeys("1345", "item_possivelmente_ausente")


def test_orientacao_impressa_refaz_as_atas(tmp_path, monkeypatch, capsys):
    _coleta(tmp_path, monkeypatch, *ATA)
    _diverge(tmp_path)
    modulo = _modulo()
    capsys.readouterr()
    assert modulo.main(["--home", str(tmp_path)]) == 1
    saida = capsys.readouterr().out
    assert "sync --semente --fontes cvm_colegiado" in saida
    comando = next(l.strip() for l in saida.splitlines() if l.strip().startswith("python -c "))
    codigo, banco = shlex.split(comando)[2:]
    assert banco == "DIR/verifica.sqlite3"
    subprocess.run([sys.executable, "-c", codigo, str(tmp_path / "verifica.sqlite3")], check=True)
    _coleta(tmp_path, monkeypatch, *ATA)
    assert _conferir(tmp_path, capsys) == (0, {})
    # o número de processo gravado não é reescrito pela coleta, como a orientação avisa
    _sql(tmp_path, "UPDATE decision SET number='456' WHERE official_id LIKE '%#1'",
         "DELETE FROM sync_state WHERE fonte='cvm_colegiado_doc'")
    _coleta(tmp_path, monkeypatch, *ATA)
    assert _conferir(tmp_path, capsys) == (1, {"1": "processo_diverge"})


def test_falha_ao_conferir_nao_se_confunde_com_divergencia(tmp_path, capsys):
    (tmp_path / "verifica.sqlite3").write_bytes(b"isto nao e um banco" * 100)
    assert _conferir(tmp_path, capsys) == (4, {})


@pytest.mark.parametrize("args", [[], ["--home", "nao-existe"]], ids=["sem_home", "sem_banco"])
def test_sem_home_ou_sem_banco_recusa(args, tmp_path, monkeypatch):
    modulo = _modulo()
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as exc:
        modulo.main(args)
    assert exc.value.code == 2
    assert not list(tmp_path.iterdir())


def test_ajuda_orienta_conferencia_dos_registros_anteriores(capsys):
    with pytest.raises(SystemExit) as exc:
        _modulo().main(["--help"])
    assert exc.value.code == 0
    ajuda = capsys.readouterr().out
    assert "Confira os registros anteriores antes de utilizá-los" in ajuda
    assert "A sincronização comum preserva os marcos de coleta" in ajuda
    assert "A recoleta não substitui o número de processo já gravado" in ajuda
    assert "anos do corpus semente e às atas ainda listadas pela fonte" in ajuda
    assert "Não use registros que continuem apontados ou não conferidos" in ajuda
