"""Regressão: a conferência aponta atas gravadas com o texto de outro item, sem escrever nada. Dado sintético."""

from __future__ import annotations

import hashlib
import importlib.util
import sqlite3
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urldefrag

import pytest

from freoa_verifica.connectors import cvm_colegiado as cvm
from freoa_verifica.connectors.base import Unavailable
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


AFETADA = (_numerado(1), CURTO, _numerado(3), _numerado(4), _numerado(5))


def _leitor_anterior(novo):
    """O leitor antes da correção: identificador e processo pela posição na lista, texto pela posição do parágrafo."""
    def ler(body, *, url):
        base, fragmento = urldefrag(url)
        if not fragmento:
            return novo(body, url=url)
        itens = novo(body, url=base).metadata["decisoes"]
        if int(fragmento) > len(itens):
            raise Unavailable("item_nao_encontrado")
        item = itens[int(fragmento) - 1]
        parsed = novo(body, url=url)
        return replace(parsed, official_id=item["official_id"],
                       metadata={**parsed.metadata, "processo": item["processo"]})
    return ler


def _coleta(home: Path, monkeypatch, *blocos: str, anterior: bool = False, cabecalho: str = "",
            codificacao: str = "utf-8") -> None:
    corpo = f"<article><h2>ATA SINTÉTICA</h2>{''.join(blocos)}</article>".encode(codificacao)
    headers = {"content-type": cabecalho} if cabecalho else {}

    def fetch(url, **kwargs):
        return Response(url, url, 200, headers, corpo, hashlib.sha256(corpo).hexdigest(),
                        datetime.now(timezone.utc).isoformat(), [], "text/html")

    with monkeypatch.context() as m:
        m.setattr(cvm, "connector_fetch", fetch)
        if anterior:
            m.setattr(cvm, "_parse_reuniao_html", _leitor_anterior(cvm._parse_reuniao_html))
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


def _arvore(home: Path) -> dict[str, bytes]:
    return {str(p.relative_to(home)): p.read_bytes() if p.is_file() else b"" for p in home.rglob("*")}


def _conferir(home: Path, capsys) -> tuple[int, dict[str, str]]:
    """(saída, número do item → motivo), conferindo que nada mudou no diretório e que o texto não vaza."""
    spec = importlib.util.spec_from_file_location("conferir_atas_cvm", RAIZ / "scripts" / "conferir_atas_cvm.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    antes = _arvore(home)
    capsys.readouterr()
    codigo = modulo.main(["--home", str(home)])
    saida = capsys.readouterr().out
    assert _arvore(home) == antes
    assert "marca" not in saida
    return codigo, {a.split()[0].rsplit("#", 1)[-1]: a.split()[-1]
                    for a in saida.splitlines() if a.startswith("reuniao=")}


DESLOCADO = {"3": "item_possivelmente_ausente", "4": "texto_diverge", "5": "texto_diverge"}
# depois da coleta comum com a correção: o pedido de #5 tinha falhado e é refeito; #3 e #4 constam como coletados
APOS_COLETA_COMUM = {"3": "item_possivelmente_ausente", "4": "texto_diverge"}
# até a 1.1, item de até 500 caracteres ficava só como 'ementa', com o texto integral do item
COMO_ATE_1_1 = ("DELETE FROM decision_document WHERE kind='ementa'",
                "UPDATE decision_document SET kind='ementa' WHERE kind='inteiro_teor'")


def test_banco_sao_nao_e_apontado(tmp_path, monkeypatch, capsys):
    _coleta(tmp_path, monkeypatch, *AFETADA)
    assert _conferir(tmp_path, capsys) == (0, {})
    _sql(tmp_path, *COMO_ATE_1_1)
    assert _conferir(tmp_path, capsys) == (0, {})


@pytest.mark.parametrize("formato", [(), COMO_ATE_1_1], ids=["atual", "so_ementa"])
def test_banco_gravado_pelo_leitor_anterior_e_apontado(formato, tmp_path, monkeypatch, capsys):
    _coleta(tmp_path, monkeypatch, *AFETADA, anterior=True)
    if not formato:
        assert _conferir(tmp_path, capsys) == (1, DESLOCADO)
    _coleta(tmp_path, monkeypatch, *AFETADA)
    _sql(tmp_path, *formato)
    assert _conferir(tmp_path, capsys) == (1, APOS_COLETA_COMUM)


@pytest.mark.parametrize("com_coluna", [True, False], ids=["atual", "antes_da_014"])
def test_cabecalho_guardado_decide_a_codificacao(com_coluna, tmp_path, monkeypatch, capsys):
    _coleta(tmp_path, monkeypatch, *AFETADA, cabecalho="text/html; charset=windows-1252", codificacao="cp1252")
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
    _coleta(tmp_path, monkeypatch, *AFETADA, anterior=True)
    _sql(tmp_path, "DELETE FROM decision_document WHERE decision_id IN "
                   "(SELECT id FROM decision WHERE official_id LIKE '%#1')")
    assert _conferir(tmp_path, capsys) == (3, {**DESLOCADO, "1": "nao_conferido"})


def test_recibo_de_outro_numero_e_apontado_mesmo_com_texto_igual(tmp_path, monkeypatch, capsys):
    _coleta(tmp_path, monkeypatch, _numerado(1), _numerado(2))
    _adultera_captura(tmp_path, "UPDATE capture SET url=replace(url,'#2','#1')")
    assert _conferir(tmp_path, capsys) == (1, {"2": "recibo_diverge"})


def test_recibo_com_digito_largo_e_o_mesmo_numero(tmp_path, monkeypatch, capsys):
    _coleta(tmp_path, monkeypatch, _numerado(1), _numerado(2))
    _adultera_captura(tmp_path, "UPDATE capture SET url=replace(url,'#2','#\uff12')")
    assert _conferir(tmp_path, capsys) == (0, {})


def test_ementa_de_outra_captura_e_conferida_mesmo_com_inteiro_teor_certo(tmp_path, monkeypatch, capsys):
    """Até a 1.1, a recaptura curta trocava só a 'ementa' e mantinha o inteiro teor anterior."""
    _coleta(tmp_path, monkeypatch, *AFETADA)
    _sql(tmp_path, "CREATE TABLE anterior AS SELECT * FROM decision_document WHERE kind='inteiro_teor'",
         "DELETE FROM sync_state")
    _coleta(tmp_path, monkeypatch, *AFETADA, anterior=True)
    trocados = "(SELECT id FROM decision WHERE official_id LIKE '%#4' OR official_id LIKE '%#5')"
    _sql(tmp_path, f"DELETE FROM decision_document WHERE kind='ementa' AND decision_id IN {trocados}",
         f"UPDATE decision_document SET kind='ementa' WHERE kind='inteiro_teor' AND decision_id IN {trocados}",
         f"INSERT INTO decision_document SELECT * FROM anterior WHERE decision_id IN {trocados}",
         "DROP TABLE anterior")
    assert _conferir(tmp_path, capsys) == (1, {"4": "texto_diverge", "5": "texto_diverge"})


def test_ata_afetada_so_com_captura_aponta_possiveis_ausentes(tmp_path, monkeypatch, capsys):
    _coleta(tmp_path, monkeypatch, *AFETADA)
    _sql(tmp_path, "DELETE FROM decision_document", "DELETE FROM decision_document_historico",
         "DELETE FROM decision")
    codigo, achados = _conferir(tmp_path, capsys)
    assert codigo == 1 and achados == dict.fromkeys("1345", "item_possivelmente_ausente")


def test_falha_ao_conferir_nao_se_confunde_com_divergencia(tmp_path, capsys):
    (tmp_path / "verifica.sqlite3").write_bytes(b"isto nao e um banco" * 100)
    assert _conferir(tmp_path, capsys) == (4, {})


@pytest.mark.parametrize("args", [[], ["--home", "nao-existe"]], ids=["sem_home", "sem_banco"])
def test_sem_home_ou_sem_banco_recusa(args, tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("conferir_atas_cvm", RAIZ / "scripts" / "conferir_atas_cvm.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as exc:
        modulo.main(args)
    assert exc.value.code == 2
    assert not list(tmp_path.iterdir())
