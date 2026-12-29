"""Regressão: identidade, processo e texto de cada item da ata vêm do mesmo parágrafo. Dado sintético."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone

import pytest

from freoa_verifica.connectors import cvm_colegiado as cvm
from freoa_verifica.connectors.base import Unavailable
from freoa_verifica.semente import SementeSync
from freoa_verifica.service import Verifica
from freoa_verifica.transport import Response

URL = "https://conteudo.cvm.gov.br/decisoes/2020/20200107_R1.html"


def _item(titulo: str, marca: str) -> str:
    return f'<p class="text-uppercase">{titulo}</p><p>Deliberação {marca} da reunião, texto sintético do item.</p>'


def _ata(*blocos: str) -> bytes:
    return f"<article><h2>ATA SINTETICA</h2>{''.join(blocos)}</article>".encode("utf-8")


def _numerado(n: int) -> str:
    return _item(f"ASSUNTO {n} - PROC. 19957.00000{n}/2020-0{n}", f"marca{n}")


def _parse(corpo: bytes, fragmento: int | str | None = None):
    return cvm._parse_reuniao_html(corpo, url=URL if fragmento is None else f"{URL}#{fragmento}")


def _confere(parsed, n: int) -> None:
    assert parsed.official_id == f"reuniao=20200107-R1#{n}"
    assert parsed.metadata["processo"] == f"19957.00000{n}/2020-0{n}"
    assert [m for m in range(1, 6) if f"marca{m}" in parsed.text] == [n]


@pytest.mark.parametrize("curto", ['<p class="text-uppercase">OUTROS</p>', '<p class="text-uppercase"> </p>'])
def test_numeracao_segue_o_paragrafo(curto):
    corpo = _ata(_numerado(1), curto, _numerado(3), _numerado(4))
    for n in (1, 3, 4):
        parsed = _parse(corpo, n)
        _confere(parsed, n)
        assert [d["official_id"].rsplit("#", 1)[1] for d in parsed.metadata["decisoes"]] == ["1", "3", "4"]


@pytest.mark.parametrize("fragmento", [0, 2, 5])
def test_numero_sem_item_e_recusado(fragmento):
    corpo = _ata(_numerado(1), '<p class="text-uppercase">OUTROS</p>', _numerado(3), _numerado(4))
    with pytest.raises(Unavailable) as exc:
        _parse(corpo, fragmento)
    assert exc.value.reason == "item_nao_encontrado"


def test_sem_fragmento_vem_o_primeiro_item():
    _confere(_parse(_ata('<p class="text-uppercase">OUTROS</p>', _numerado(2), _numerado(3))), 2)


_CURTO = '<p class="text-uppercase">OUTROS</p>'


@pytest.mark.parametrize("blocos, numeros", [
    ((_numerado(1), _CURTO, _numerado(3), _numerado(4)), (4,)),
    ((_numerado(1), _CURTO, _CURTO, _numerado(4), _numerado(5)), (4, 5)),
    ((_CURTO, _numerado(2), _numerado(3)), (2, 3)),
])
def test_ultimo_item_e_entregue(blocos, numeros):
    corpo = _ata(*blocos)
    for n in numeros:
        _confere(_parse(corpo, n), n)


def test_ata_com_itens_completos_numera_em_sequencia():
    corpo = _ata(_numerado(1), _numerado(2), _numerado(3))
    _confere(_parse(corpo), 1)
    for n in (1, 2, 3):
        _confere(_parse(corpo, n), n)


def test_item_unico_usa_so_o_proprio_recorte():
    corpo = _ata('<p class="text-uppercase">PROC. 123</p>', "<p>Deliberação marca1 do primeiro.</p>",
                 '<p class="text-uppercase">PROC. 456</p>', "<p>Deliberação marca2 do segundo.</p>")
    for fragmento in (None, 1):
        parsed = _parse(corpo, fragmento)
        assert parsed.metadata["processo"] == "123"
        assert "marca1" in parsed.text and "marca2" not in parsed.text and "456" not in parsed.text


def test_item_sem_processo_no_recorte_fica_sem_processo():
    corpo = _ata('<p class="text-uppercase">OUTROS</p>', "<p>Deliberação marca1 do primeiro.</p>",
                 '<p class="text-uppercase">PROC. 456</p>', "<p>Deliberação marca2 do segundo.</p>")
    for fragmento in (None, 1):
        parsed = _parse(corpo, fragmento)
        assert parsed.metadata["processo"] is None
        assert [d["processo"] for d in parsed.metadata["decisoes"]] == [None]
        assert "marca1" in parsed.text and "marca2" not in parsed.text


@pytest.mark.parametrize("numero", ["0", "00", "\uff10", "\u00b2", "9" * 5000],
                         ids=["zero", "zeros", "zero-largo", "sobrescrito", "gigante"])
@pytest.mark.parametrize("forma", [URL + "#", "reuniao=20200107-R1#"], ids=["url", "reuniao"])
def test_fragmento_que_nao_e_item_e_recusado_pelo_conector(forma, numero, monkeypatch):
    corpo = _ata(_numerado(1), _numerado(2))
    monkeypatch.setattr(cvm, "connector_fetch", lambda url, **kw: _resposta(url, corpo))
    conector = cvm.CvmColegiadoConnector()
    with pytest.raises(Unavailable) as exc:
        conector.parse(conector.fetch(conector.resolve(forma + numero)))
    assert exc.value.reason == "item_nao_encontrado"


@pytest.mark.parametrize("fragmento", ["/20200107_D001.html", "abc"])
def test_fragmento_nao_numerico_nao_muda_a_especie(fragmento, monkeypatch):
    corpo = _ata(_numerado(1), _numerado(2))
    monkeypatch.setattr(cvm, "connector_fetch", lambda url, **kw: _resposta(url, corpo))
    conector = cvm.CvmColegiadoConnector()
    assert conector.resolve(f"reuniao=20200107-R1#{fragmento}") is None  # chave recusada, como antes
    with pytest.raises(Unavailable) as exc:
        conector.parse(conector.fetch(conector.resolve(f"{URL}#{fragmento}")))
    assert exc.value.reason == "item_nao_encontrado"


def _resposta(url: str, corpo: bytes) -> Response:
    return Response(url, url, 200, {}, corpo, hashlib.sha256(corpo).hexdigest(),
                    datetime.now(timezone.utc).isoformat(), [], "text/html")


ANO = datetime.now().year
PASTA = f"https://conteudo.cvm.gov.br/decisoes/{ANO}/{ANO}0107_R1/"


def _coleta(svc, monkeypatch, *, coletar_ata=True, data_individual=None):
    """Exercita semente, conector e banco com ata e transporte sintéticos.

    `data_individual` (AAAAMMDD) acrescenta a decisão individual do processo do item 3."""
    ata = PASTA + f"{ANO}0107_R1.html"
    individual = PASTA + f"{data_individual}_D001.html"
    corpo = _ata(_numerado(1), _CURTO, _numerado(3), _numerado(4), _numerado(5))

    def fetch(url, **kwargs):
        if "buscadoDecisao" in url:  # listagem da fonte: só a decisão individual
            return _resposta(url, f'1 resultados encontrados <a href="{individual}">d</a>'.encode())
        if "_D001" in url:
            return _resposta(url, "<article><h2>DECISAO - PROC. 19957.000003/2020-03</h2><p>Voto sintético.</p>"
                                  "</article>".encode())
        return _resposta(url, corpo)

    monkeypatch.setattr(cvm, "connector_fetch", fetch)
    connector = cvm.CvmColegiadoConnector()
    busca = connector.search
    connector.search = lambda q, **kw: [connector.resolve(ata)]
    svc._connectors["cvm_colegiado"] = connector
    if coletar_ata:
        engine = SementeSync(svc, rate_delay=0)
        engine.corpus["jurisprudencia"]["cvm_colegiado_desde"] = ANO
        engine.sync_cvm_colegiado()
    if data_individual:
        svc._index_candidate_juris(connector, connector.resolve(individual))
    connector.search = busca


@pytest.fixture
def offline(monkeypatch, proibir_rede):
    monkeypatch.setenv("FV_OFFLINE", "1")
    yield
    assert proibir_rede == []


def test_respostas_do_servico_trazem_o_texto_do_proprio_processo(tmp_path, monkeypatch, offline):
    with Verifica(tmp_path) as svc:
        _coleta(svc, monkeypatch)
        ids = [r[0] for r in svc.conn.execute("SELECT official_id FROM decision ORDER BY official_id")]
        assert [i.rsplit("#", 1)[1] for i in ids] == ["1", "3", "4", "5"]
        for oid in ids:
            n = int(oid.rsplit("#", 1)[1])
            resposta = svc.obter_decisao(oid, parte="inteiro_teor")
            assert resposta["numero"] == f"19957.00000{n}/2020-0{n}"
            assert [m for m in range(1, 6) if f"marca{m}" in resposta["texto"]] == [n]
        for n in (3, 4, 5):
            itens = svc.pesquisar_jurisprudencia(f"marca{n}")["itens"]
            assert [i["classe_numero"].strip() for i in itens] == [f"19957.00000{n}/2020-0{n}"]


def _confirmacoes(svc) -> list[dict]:
    """Citação do processo do item 3: avulsa, com e sem trecho, e em texto com a data da reunião."""
    citacao = "PAS CVM 19957.000003/2020-03"
    return [svc.verificar_citacao(citacao), svc.verificar_citacao(citacao, trecho="marca2"),
            svc.verificar_texto(f"Conforme o {citacao}, julgado em 07/01/{ANO}, decidiu-se.")["citacoes"][0]]


def test_registro_de_ata_sozinho_nao_sustenta_verified(tmp_path, monkeypatch, offline):
    with Verifica(tmp_path) as svc:
        _coleta(svc, monkeypatch)
        for resposta in _confirmacoes(svc):
            assert resposta["identity"]["status"] == "unknown"
            assert resposta["text"]["status"] == "not_assessed"


def test_item_da_ata_presente_impede_afirmar_unicidade_da_decisao_individual(tmp_path, monkeypatch, offline):
    """Com o item 3 da mesma reunião no acervo, a decisão individual do processo não é a única: `unknown`."""
    with Verifica(tmp_path) as svc:
        _coleta(svc, monkeypatch, data_individual=f"{ANO}0107")
        for resposta in _confirmacoes(svc):
            assert (resposta["identity"]["status"], resposta["identity"]["reason_code"]) == (
                "unknown", "UNICIDADE_NAO_DEMONSTRADA")
            assert resposta["text"]["status"] == "not_assessed"


def test_item_da_ata_presente_impede_verified_com_a_fonte_disponivel(tmp_path, monkeypatch, proibir_rede):
    """Com a fonte (sintética) listando só a decisão individual, o item no acervo ainda impede `verified`."""
    monkeypatch.delenv("FV_OFFLINE", raising=False)
    with Verifica(tmp_path) as svc:
        _coleta(svc, monkeypatch, data_individual=f"{ANO}0107")
        for resposta in _confirmacoes(svc):
            assert resposta["identity"]["status"] == "unknown"
    assert proibir_rede == []


def test_controle_so_a_decisao_individual_confirma(tmp_path, monkeypatch, offline):
    with Verifica(tmp_path) as svc:
        _coleta(svc, monkeypatch, coletar_ata=False, data_individual=f"{ANO}0107")
        assert [r["identity"]["status"] for r in _confirmacoes(svc)] == ["unknown", "unknown", "verified"]
