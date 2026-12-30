"""Decisão 0112: a confirmação espera a listagem completa; sem ela a resposta é `unknown`.

Dado sintético, sem rede.
"""
import hashlib
import sqlite3
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from freoa_verifica.citation import extract
from freoa_verifica.connectors.base import Candidate, CandidateList, ParsedDecision, Unavailable
from freoa_verifica.service import Verifica
from freoa_verifica.transport import Response

CITACOES = {
    "tcu": ("Conforme o Acórdão 123/2020, j. 01/01/2020, decidiu-se.", "Conforme o Acórdão 123/2020, decidiu-se."),
    "stj": ("Conforme o REsp 123/SP, j. 01/01/2020, decidiu-se.", "Conforme o REsp 123/SP, decidiu-se."),
}
CASOS = [(c, cit) for c, cits in CITACOES.items() for cit in cits]
IDS = [f"{c}-{d}" for c in CITACOES for d in ("com_data", "sem_data")]


def _resposta(tribunal, cd):
    corpo = f"julgado {cd}".encode()
    url = f"https://example.org/{tribunal}/{cd}"
    return Response(url, url, 200, {}, corpo, hashlib.sha256(corpo).hexdigest(), "2026-10-18T00:00:00Z", [], "text/html")


def _fonte(tribunal, *, ao_resolver=None, ao_baixar=None, ao_ler=None, **campos):
    """Fonte com dois julgados (d1, d2) do identificador; os parâmetros ajustam a resposta de d2."""
    def cand(cd):
        return Candidate(tribunal, cd, cd, metadata={"uf": "SP"} if tribunal == "stj" else {})

    def falhar(cd, erro):
        if cd == "d2" and erro is not None:
            raise erro

    def resolve(chave, listagem=None):
        if isinstance(chave, dict) and "documento" in chave:
            if ao_resolver == "nada" and chave["documento"] == "d2":
                return None
            falhar(chave["documento"], ao_resolver)
            return cand(chave["documento"])
        if listagem is not None:
            itens = ["d1", "d2"]
            listagem.update(acertos=itens if tribunal == "stj" else [cand(c) for c in itens], completa=True)
        return None

    def fetch(c):
        falhar(c.key, ao_baixar)
        return _resposta(tribunal, c.key)

    def parse_candidate(resp, c):
        falhar(c.key, ao_ler)
        meta = {"numeroAcordao": "123"} if tribunal == "tcu" else {"processo": "123"}
        lido = ParsedDecision(tribunal, "acordao", tribunal.upper(), c.key, ementa=f"ementa {c.key}", text="",
                              judgment_date="2020-01-01", organ="Plenário" if c.key == "d1" else "Primeira Câmara",
                              class_name="Acordao" if tribunal == "tcu" else "REsp", metadata=meta, rapporteur="Relator")
        return replace(lido, **campos) if c.key == "d2" else lido

    return SimpleNamespace(id=tribunal, authority=tribunal.upper(), hosts={"example.org"}, resolve=resolve, fetch=fetch,
                           parse_candidate=parse_candidate)


@pytest.fixture
def svc(tmp_path, monkeypatch):
    monkeypatch.delenv("FV_OFFLINE", raising=False)
    with Verifica(tmp_path / "h") as s:
        yield s


def _identidade(svc, monkeypatch, fonte, citacao):
    monkeypatch.setattr(svc, "_get", lambda _: fonte)
    (c,) = svc.verificar_texto(citacao)["citacoes"]
    return c["identity"]


def _gravadas(svc):
    return max(svc.conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
               for t in ("decision", "decision_document", "capture"))


@pytest.mark.parametrize("tribunal,citacao", CASOS, ids=IDS)
@pytest.mark.parametrize("falha", [{"ao_ler": ValueError("ilegível")}, {"ao_ler": Unavailable("EVIDENCIA_AUSENTE")},
                                   {"ao_baixar": Unavailable("http_404")}, {"ao_baixar": OSError("conexão")}],
                         ids=["leitura", "leitura_indisponivel", "http_404", "conexao"])
def test_sem_obtencao_ou_leitura_de_um_item_e_unknown_sem_gravacao(svc, monkeypatch, tribunal, citacao, falha):
    fonte = _fonte(tribunal, **falha)
    for _ in range(2):
        ident = _identidade(svc, monkeypatch, fonte, citacao)
        assert (ident["status"], ident["reason_code"]) == ("unknown", "UNICIDADE_NAO_DEMONSTRADA")
        assert ident["evidence"] == [] and ident["julgados_locais"] == []
        assert _gravadas(svc) == 0


@pytest.mark.parametrize("ao_resolver", ["nada", Unavailable("stj_documento_ausente")], ids=["nada", "indisponivel"])
@pytest.mark.parametrize("citacao", CITACOES["stj"], ids=["com_data", "sem_data"])
def test_item_do_indice_do_stj_sem_resolucao(svc, monkeypatch, citacao, ao_resolver):
    ident = _identidade(svc, monkeypatch, _fonte("stj", ao_resolver=ao_resolver), citacao)
    assert (ident["status"], ident["reason_code"]) == ("unknown", "UNICIDADE_NAO_DEMONSTRADA")
    assert _gravadas(svc) == 0


@pytest.mark.parametrize("campos", [{"rapporteur": {"nome": "x"}}, {"publication_date": {"d": 1}}, {"kind": []},
                                    {"kind": "repercussao_geral"}, {"court": "TCU \ud800"}, {"organ": "Turma \ud800"}],
                         ids=["relator", "publicacao", "especie", "especie_recusada", "tribunal", "substituto"])
@pytest.mark.parametrize("tribunal,citacao", CASOS, ids=IDS)
def test_confirmacao_espera_todos_os_listados_gravados(svc, monkeypatch, tribunal, citacao, campos):
    """A confirmação espera a listagem completa, na mesma chamada, nas seguintes e offline."""
    fonte = _fonte(tribunal, **campos)
    for _ in range(2):
        ident = _identidade(svc, monkeypatch, fonte, citacao)
        assert (ident["status"], ident["reason_code"]) == ("unknown", "UNICIDADE_NAO_DEMONSTRADA")
    monkeypatch.setenv("FV_OFFLINE", "1")
    ident = _identidade(svc, monkeypatch, fonte, citacao)
    assert (ident["status"], ident["reason_code"]) == ("unknown", "UNICIDADE_NAO_DEMONSTRADA")
    monkeypatch.delenv("FV_OFFLINE")
    ident = _identidade(svc, monkeypatch, _fonte(tribunal), citacao)
    assert (ident["status"], ident["reason_code"]) == ("verified", "PROCESSO_CONFIRMADO_MAIS_DE_UM_REGISTRO")


@pytest.mark.parametrize("tribunal", list(CITACOES))
def test_lote_so_vale_inteiro(svc, monkeypatch, tribunal):
    fonte, gravar = _fonte(tribunal), svc._index_candidate_juris

    def interromper(conector, cand, **kw):
        if cand.key == "d2":
            raise KeyboardInterrupt
        return gravar(conector, cand, **kw)

    monkeypatch.setattr(svc, "_index_candidate_juris", interromper)
    with pytest.raises(KeyboardInterrupt):
        _identidade(svc, monkeypatch, fonte, CITACOES[tribunal][0])
    monkeypatch.setenv("FV_OFFLINE", "1")
    ident = _identidade(svc, monkeypatch, fonte, CITACOES[tribunal][0])
    assert (ident["status"], ident["reason_code"]) == ("unknown", "UNICIDADE_NAO_DEMONSTRADA")


@pytest.mark.parametrize("tribunal,citacao", CASOS, ids=IDS)
def test_cada_item_se_le_uma_vez(svc, monkeypatch, tribunal, citacao):
    fonte, lidos = _fonte(tribunal), []
    ler = fonte.parse_candidate
    fonte.parse_candidate = lambda resp, c: (lidos.append(c.key), ler(resp, c))[1]
    assert _identidade(svc, monkeypatch, fonte, citacao)["status"] == "verified"
    assert lidos == ["d1", "d2"]


@pytest.mark.parametrize("tribunal,citacao", CASOS, ids=IDS)
def test_todos_lidos_conserva_a_confirmacao_multipla(svc, monkeypatch, tribunal, citacao):
    ident = _identidade(svc, monkeypatch, _fonte(tribunal), citacao)
    assert (ident["status"], ident["reason_code"]) == ("verified", "PROCESSO_CONFIRMADO_MAIS_DE_UM_REGISTRO")
    assert len(ident["evidence"]) == 2 and _gravadas(svc) == 2


@pytest.mark.parametrize("tribunal,citacao", CASOS, ids=IDS)
def test_entrada_por_pesquisa_nao_completa_a_listagem(svc, monkeypatch, tribunal, citacao):
    """Só a consulta da listagem a completa."""
    fonte = _fonte(tribunal, ao_ler=ValueError("ilegível"))
    _identidade(svc, monkeypatch, fonte, citacao)
    assert svc._index_candidate_juris(fonte, fonte.resolve({"documento": "d1"}))["capture_id"]
    for offline in ("", "1"):
        monkeypatch.setenv("FV_OFFLINE", offline)
        ident = _identidade(svc, monkeypatch, fonte, citacao)
        assert (ident["status"], ident["reason_code"]) == ("unknown", "UNICIDADE_NAO_DEMONSTRADA")


@pytest.mark.parametrize("tribunal", list(CITACOES))
def test_prova_cede_a_listagem_com_mais_de_um(svc, monkeypatch, tribunal):
    com_data, sem_data = CITACOES[tribunal]
    boa, unica = _fonte(tribunal), _so_um(tribunal)
    assert _identidade(svc, monkeypatch, unica, sem_data)["status"] == "verified"
    assert _identidade(svc, monkeypatch, _fonte(tribunal, ao_ler=ValueError("ilegível")),
                       com_data.replace("01/01/2020", "02/01/2020"))["status"] == "unknown"
    monkeypatch.setenv("FV_OFFLINE", "1")
    assert _identidade(svc, monkeypatch, boa, sem_data)["status"] == "unknown"


@pytest.mark.parametrize("tribunal,citacao", CASOS, ids=IDS)
def test_contagem_exige_identificadores_distintos(svc, monkeypatch, tribunal, citacao):
    fonte = _fonte(tribunal, official_id="d1")
    for _ in range(2):
        assert _identidade(svc, monkeypatch, fonte, citacao)["status"] == "unknown"


def test_mesmo_identificador_listado_duas_vezes(svc, monkeypatch):
    """TCU sem `key`: dois colegiados recebem o identificador número/ano."""
    fonte = _fonte("tcu")

    def resolve(chave, listagem=None):
        if listagem is not None:
            listagem.update(acertos=[Candidate("tcu", "d1", "d1")] * 2, completa=True)

    fonte.resolve = resolve
    for _ in range(2):
        assert _identidade(svc, monkeypatch, fonte, CITACOES["tcu"][0])["status"] == "unknown"


@pytest.mark.parametrize("grafia", ["123\t", "0123", "1-2-3"])
@pytest.mark.parametrize("tribunal", list(CITACOES))
def test_numero_do_segundo_com_outra_grafia_na_fonte(svc, monkeypatch, tribunal, grafia):
    """Os dois foram lidos: a citação datada confirma o da sua data; sem data, segue sem prova de unicidade."""
    campo = "numeroAcordao" if tribunal == "tcu" else "processo"
    fonte = _fonte(tribunal, judgment_date="2020-02-02", metadata={campo: grafia})
    for _ in range(2):
        assert _identidade(svc, monkeypatch, fonte, CITACOES[tribunal][0])["status"] == "verified"
        assert _identidade(svc, monkeypatch, fonte, CITACOES[tribunal][1])["status"] == "unknown"


@pytest.mark.parametrize("tribunal,citacao", CASOS, ids=IDS)
def test_listagem_so_conta_julgados_da_chave_citada(svc, monkeypatch, tribunal, citacao):
    svc._index_candidate_juris(_fonte(tribunal), Candidate(tribunal, "d2", "d2"))
    svc.conn.execute("UPDATE decision SET class='AREsp', number='999' WHERE official_id='d2'")
    svc.conn.commit()
    for falha in ({}, {"ao_ler": ValueError("ilegível")}):
        assert _identidade(svc, monkeypatch, _fonte(tribunal, **falha), citacao)["status"] == "unknown"


@pytest.mark.parametrize("tribunal,citacao", CASOS, ids=IDS)
def test_lote_completado_por_outra_chamada_entre_as_leituras(svc, monkeypatch, tribunal, citacao):
    fonte = _fonte(tribunal)
    _identidade(svc, monkeypatch, _fonte(tribunal, ao_ler=ValueError("ilegível")), citacao)
    svc._index_candidate_juris(fonte, fonte.resolve({"documento": "d1"}))
    ler, feito = svc._estado_listagem, []

    def completar(key):
        if not feito:
            feito.append(svc._index_candidate_juris(fonte, fonte.resolve({"documento": "d2"})))
            assert svc._fechar_listagem(key, ler(key)[0], ler(key)[0])
        return ler(key)

    monkeypatch.setattr(svc, "_estado_listagem", completar)
    assert _identidade(svc, monkeypatch, fonte, citacao)["reason_code"] == "PROCESSO_CONFIRMADO_MAIS_DE_UM_REGISTRO"


def _so_um(tribunal, ao_baixar=None):
    fonte = _fonte(tribunal)
    d1, baixar = fonte.resolve({"documento": "d1"}), fonte.fetch

    def resolve(chave, listagem=None):
        if listagem is not None:
            listagem.update(acertos=["d1"] if tribunal == "stj" else [d1], completa=True, documento="d1")
        return d1

    def fetch(cand):
        if ao_baixar:
            ao_baixar()
        return baixar(cand)

    fonte.resolve, fonte.fetch = resolve, fetch
    return fonte


@pytest.mark.parametrize("tribunal,citacao", CASOS, ids=IDS)
def test_listagem_simultanea_de_dois_prevalece(svc, monkeypatch, tribunal, citacao):
    with Verifica(svc.home) as outro:
        def concorrente():
            outro._get = lambda _: _fonte(tribunal, ao_ler=ValueError("ilegível"))
            assert outro.verificar_texto(citacao)["citacoes"][0]["identity"]["status"] == "unknown"

        assert _identidade(svc, monkeypatch, _so_um(tribunal, concorrente), citacao)["status"] == "unknown"
    monkeypatch.setenv("FV_OFFLINE", "1")
    assert _identidade(svc, monkeypatch, _so_um(tribunal), citacao)["status"] == "unknown"


@pytest.mark.parametrize("tribunal,citacao", CASOS, ids=IDS)
@pytest.mark.parametrize("quando", ["leitura", "abertura", "fecho"])
def test_a_listagem_mais_nova_prevalece(svc, monkeypatch, tribunal, citacao, quando):
    """Chamadas simultâneas: vale a dúvida da mais nova."""
    fonte, feito = _fonte(tribunal, judgment_date="2020-02-02"), []

    with Verifica(svc.home) as outro:
        def antes(original):
            def chamada(*a, **k):
                if not feito:
                    feito.append(1)
                    outro._get = lambda _: _fonte(tribunal, ao_ler=ValueError("ilegível"))
                    outro.verificar_texto(CITACOES[tribunal][0])
                return original(*a, **k)
            return chamada

        alvo, nome = {"leitura": (fonte, "parse_candidate"), "abertura": (svc, "_abrir_listagem"),
                      "fecho": (svc, "_fechar_listagem")}[quando]
        monkeypatch.setattr(alvo, nome, antes(getattr(alvo, nome)))
        assert _identidade(svc, monkeypatch, fonte, citacao)["status"] == "unknown"
    assert feito
    monkeypatch.setenv("FV_OFFLINE", "1")
    ident = _identidade(svc, monkeypatch, fonte, CITACOES[tribunal][0])
    assert (ident["status"], ident["reason_code"]) == ("unknown", "UNICIDADE_NAO_DEMONSTRADA")


@pytest.mark.parametrize("tribunal,citacao", CASOS, ids=IDS)
def test_listagem_de_dois_no_mesmo_instante_prevalece(svc, monkeypatch, tribunal, citacao):
    _identidade(svc, monkeypatch, _fonte(tribunal, ao_ler=ValueError("ilegível")), citacao)
    abrir, feito = svc._abrir_listagem, []
    with Verifica(svc.home) as outro:
        def antes(*a, **k):
            if not feito:
                feito.append(1)
                outro._get = lambda _: _fonte(tribunal, ao_ler=ValueError("ilegível"))
                outro.verificar_texto(citacao)
            return abrir(*a, **k)

        monkeypatch.setattr(svc, "_abrir_listagem", antes)
        assert _identidade(svc, monkeypatch, _so_um(tribunal), citacao)["status"] == "unknown"
    assert feito
    monkeypatch.setenv("FV_OFFLINE", "1")
    assert _identidade(svc, monkeypatch, _so_um(tribunal), citacao)["status"] == "unknown"


@pytest.mark.parametrize("tribunal", list(CITACOES))
@pytest.mark.parametrize("outra_lista", ["dois", "um"])
def test_fecho_alheio_nao_completa_esta_listagem(svc, monkeypatch, tribunal, outra_lista):
    """Cada listagem responde pelos próprios itens."""
    com_data, feito = CITACOES[tribunal][0], []
    fonte = _fonte(tribunal)
    ler = fonte.parse_candidate
    with Verifica(svc.home) as outro:
        def parse_candidate(resp, c):
            if c.key != "d2":
                return ler(resp, c)
            feito.append(1)
            boa = _fonte(tribunal, judgment_date="2020-02-02") if outra_lista == "dois" else _so_um(tribunal)
            outro._get = lambda _: boa
            assert outro.verificar_texto(com_data)["citacoes"][0]["identity"]["status"] == "verified"
            raise ValueError("ilegível")

        fonte.parse_candidate = parse_candidate
        assert _identidade(svc, monkeypatch, fonte, com_data)["status"] == "unknown"
    assert feito
    with monkeypatch.context() as m:
        m.setenv("FV_OFFLINE", "1")
        ident = _identidade(svc, monkeypatch, fonte, com_data)
        assert (ident["status"], ident["reason_code"]) == ("unknown", "UNICIDADE_NAO_DEMONSTRADA")
    boa = _fonte(tribunal, judgment_date="2020-02-02")
    assert _identidade(svc, monkeypatch, boa, com_data)["status"] == "verified"


@pytest.mark.parametrize("tribunal", list(CITACOES))
@pytest.mark.parametrize("quando", ["antes", "durante"])
def test_lote_alheio_incompleto_suspende_a_confirmacao(svc, monkeypatch, tribunal, quando):
    """Listagens simultâneas da mesma chave: a confirmação espera ambas."""
    com_data, feito = CITACOES[tribunal][0], []

    def com(alteracoes, itens):
        fonte = _fonte(tribunal)
        ler, listar = fonte.parse_candidate, fonte.resolve
        cand = {c: Candidate(tribunal, c, c, metadata={"uf": "SP"} if tribunal == "stj" else {}) for c in itens}

        def resolve(chave, listagem=None):
            if listagem is None:
                return listar(chave)
            listagem.update(acertos=itens if tribunal == "stj" else list(cand.values()), completa=True)

        fonte.resolve = resolve
        fonte.parse_candidate = lambda resp, c: replace(ler(resp, c), **alteracoes.get(c.key, {}))
        return fonte

    nossa = com({"d1": {"judgment_date": "2020-03-03"}, "d2": {"judgment_date": "2020-02-02"}}, ["d1", "d2"])
    alheia = com({"d1": {"rapporteur": {"nome": "x"}}}, ["d3", "d1"])
    with Verifica(svc.home) as outro:
        outro._get = lambda _: alheia

        def intercalar():
            if not feito:
                feito.append(1)
                assert outro.verificar_texto(com_data)["citacoes"][0]["identity"]["status"] == "unknown"

        if quando == "antes":
            final = svc._evidencia_apos_listagem
            monkeypatch.setattr(svc, "_evidencia_apos_listagem", lambda *a: (intercalar(), final(*a))[1])
        else:
            ler_acervo = svc._decision_evidence
            monkeypatch.setattr(svc, "_decision_evidence", lambda *a, **k: (intercalar(), ler_acervo(*a, **k))[1])
        assert _identidade(svc, monkeypatch, nossa, com_data)["status"] != "verified"
    assert feito


@pytest.mark.parametrize("com_prova", [False, True], ids=["com_data", "sem_data_e_com_prova"])
@pytest.mark.parametrize("tribunal", list(CITACOES))
def test_lote_que_se_completa_durante_a_leitura_do_acervo(svc, monkeypatch, tribunal, com_prova):
    """A leitura do acervo se refaz quando a listagem muda no intervalo."""
    citacao, feito = CITACOES[tribunal][com_prova], []
    if com_prova:
        assert _identidade(svc, monkeypatch, _so_um(tribunal), citacao)["status"] == "verified"
        svc._abrir_listagem(extract(citacao)[0].decision)  # outra chamada listou dois e vai gravar o segundo
    else:  # abre, e só o primeiro se grava
        _identidade(svc, monkeypatch, _fonte(tribunal, rapporteur={"nome": "x"}), citacao)
    ler = svc._decision_evidence_rows
    with Verifica(svc.home) as outro:
        outro._get = lambda _: _fonte(tribunal)

        def lido(*a):
            if len(feito) < 2:
                feito.append(ler(*a))
                if len(feito) == 2:  # a releitura
                    outro.verificar_texto(citacao)
                return feito[-1]
            return ler(*a)

        monkeypatch.setattr(svc, "_decision_evidence_rows", lido)
        monkeypatch.setenv("FV_OFFLINE", "1")
        monkeypatch.setattr(outro, "_offline", lambda: False)
        ident = _identidade(svc, monkeypatch, _fonte(tribunal), citacao)
    assert len(feito) == 2 and ident["status"] == "unknown"


@pytest.mark.parametrize("tribunal", list(CITACOES))
def test_listagem_aberta_antes_de_gravar_a_prova(svc, monkeypatch, tribunal):
    sem_data, feito = CITACOES[tribunal][1], []
    final = svc._evidencia_apos_listagem
    with Verifica(svc.home) as outro:
        outro._get = lambda _: _fonte(tribunal, ao_ler=ValueError("ilegível"))

        def e_depois(*a):
            lida = final(*a)
            if not feito:
                feito.append(1)
                assert outro.verificar_texto(sem_data)["citacoes"][0]["identity"]["status"] == "unknown"
            return lida

        monkeypatch.setattr(svc, "_evidencia_apos_listagem", e_depois)
        assert _identidade(svc, monkeypatch, _so_um(tribunal), sem_data)["status"] == "unknown"
    assert feito
    monkeypatch.setenv("FV_OFFLINE", "1")
    assert _identidade(svc, monkeypatch, _so_um(tribunal), sem_data)["status"] == "unknown"


@pytest.mark.parametrize("passo", ["_gravar_prova_unicidade", "_ler_prova_unicidade"])
@pytest.mark.parametrize("tribunal", list(CITACOES))
def test_listagem_aberta_enquanto_se_grava_ou_se_le_a_prova(svc, monkeypatch, tribunal, passo):
    sem_data, feito = CITACOES[tribunal][1], []
    if passo == "_ler_prova_unicidade":
        assert _identidade(svc, monkeypatch, _so_um(tribunal), sem_data)["status"] == "verified"
        monkeypatch.setenv("FV_OFFLINE", "1")
    original = getattr(svc, passo)

    def com_outra(*a):
        feito.append(svc._abrir_listagem(a[0]))  # outra chamada listou dois
        return original(*a)

    monkeypatch.setattr(svc, passo, com_outra)
    assert _identidade(svc, monkeypatch, _so_um(tribunal), sem_data)["status"] == "unknown"
    assert feito


@pytest.mark.parametrize("tribunal,citacao", CASOS, ids=IDS)
def test_tres_listados_esperam_os_tres(svc, monkeypatch, tribunal, citacao):
    """Também a confirmação de mais de um registro espera a listagem completa."""
    def fonte(**campos):
        f = _fonte(tribunal, **campos)
        ler = f.parse_candidate
        cands = [Candidate(tribunal, c, c, metadata={"uf": "SP"} if tribunal == "stj" else {}) for c in ("d1", "d3", "d2")]

        def resolve(chave, listagem=None):
            if listagem is None:
                return next(c for c in cands if c.key == chave["documento"])
            listagem.update(acertos=[c.key for c in cands] if tribunal == "stj" else cands, completa=True)

        f.resolve, f.parse_candidate = resolve, lambda resp, c: replace(ler(resp, c), organ=f"Órgão {c.key}")
        return f

    falha = fonte(rapporteur={"nome": "x"})
    for offline in (False, False, True):
        if offline:
            monkeypatch.setenv("FV_OFFLINE", "1")
        ident = _identidade(svc, monkeypatch, falha, citacao)
        assert (ident["status"], ident["reason_code"]) == ("unknown", "UNICIDADE_NAO_DEMONSTRADA")
    assert _gravadas(svc) >= 2
    monkeypatch.delenv("FV_OFFLINE")
    ident = _identidade(svc, monkeypatch, fonte(), citacao)
    assert (ident["status"], len(ident["evidence"])) == ("verified", 3)


def test_colegiado_do_tcu_individualiza(svc, monkeypatch):
    assert _identidade(svc, monkeypatch, _fonte("tcu", ao_ler=ValueError("x")), CITACOES["tcu"][1])["status"] == "unknown"
    for citacao in ("Conforme o Acórdão 123/2020 - Plenário, decidiu-se.", "Conforme o Acórdão 123/2020 - TCU - Plenário."):
        assert _identidade(svc, monkeypatch, _so_um("tcu"), citacao)["status"] == "verified"
    monkeypatch.setenv("FV_OFFLINE", "1")
    assert _identidade(svc, monkeypatch, _so_um("tcu"), CITACOES["tcu"][0])["status"] == "unknown"


@pytest.mark.parametrize("tribunal", list(CITACOES))
def test_durante_a_gravacao_a_listagem_desta_e_a_ultima(svc, monkeypatch, tribunal):
    """Durante a gravação vale a listagem de quem grava."""
    com_data, vistos = CITACOES[tribunal][0], []
    fonte, gravar = _fonte(tribunal, rapporteur={"nome": "x"}), svc._index_candidate_juris
    ler = fonte.parse_candidate
    with Verifica(svc.home) as outro, Verifica(svc.home) as terceiro:
        monkeypatch.setattr(terceiro, "_offline", lambda: True)

        def parse_candidate(resp, c):
            if c.key == "d1":
                outro._get = lambda _: _so_um(tribunal)
                outro.verificar_texto(com_data)
            return ler(resp, c)

        def e_consultar(*a, **k):
            try:
                return gravar(*a, **k)
            finally:
                vistos.append(terceiro.verificar_texto(com_data)["citacoes"][0]["identity"]["status"])

        fonte.parse_candidate = parse_candidate
        monkeypatch.setattr(svc, "_index_candidate_juris", e_consultar)
        assert _identidade(svc, monkeypatch, fonte, com_data)["status"] == "unknown"
    assert vistos == ["unknown", "unknown"]


@pytest.mark.parametrize("tribunal", list(CITACOES))
def test_quem_listou_um_antes_da_gravacao_nao_fecha_por_cima_dela(svc, monkeypatch, tribunal):
    """Listagem registrada com visão anterior não abre nem fecha por cima da que grava."""
    com_data, vistos = CITACOES[tribunal][0], []
    key = extract(com_data)[0].decision
    fonte, gravar = _fonte(tribunal, rapporteur={"nome": "x"}), svc._index_candidate_juris
    ler, vista_da_outra = fonte.parse_candidate, []
    with Verifica(svc.home) as outro:
        monkeypatch.setattr(outro, "_offline", lambda: True)

        def parse_candidate(resp, c):
            vista_da_outra.append(outro._estado_listagem(key)[0])
            return ler(resp, c)

        def e_consultar(*a, **k):
            if not vistos:
                assert outro._abrir_listagem(key, se_a_ultima_for=vista_da_outra[0]) is None
            try:
                return gravar(*a, **k)
            finally:
                vistos.append(outro.verificar_texto(com_data)["citacoes"][0]["identity"]["status"])

        fonte.parse_candidate = parse_candidate
        monkeypatch.setattr(svc, "_index_candidate_juris", e_consultar)
        assert _identidade(svc, monkeypatch, fonte, com_data)["status"] == "unknown"
    assert vistos == ["unknown", "unknown"]


@pytest.mark.parametrize("fonte_nova", ["nada", "indisponivel"])
@pytest.mark.parametrize("tribunal,citacao", CASOS, ids=IDS)
def test_listagem_aberta_sem_nova_individualizacao(svc, monkeypatch, tribunal, citacao, fonte_nova):
    _identidade(svc, monkeypatch, _fonte(tribunal, rapporteur={"nome": "x"}), citacao)
    muda = _fonte(tribunal)

    def resolve(chave, listagem=None):
        if fonte_nova == "indisponivel":
            raise Unavailable("http_503")

    muda.resolve = resolve
    ident = _identidade(svc, monkeypatch, muda, citacao)
    assert ident["status"] == ("unavailable" if fonte_nova == "indisponivel" else "unknown")
    assert len(ident["julgados_locais"]) == 1
    if fonte_nova == "nada":
        assert ident["reason_code"] == "UNICIDADE_NAO_DEMONSTRADA"


@pytest.mark.parametrize("tribunal,citacao", CASOS, ids=IDS)
def test_obtencao_vetada_prevalece_na_listagem(svc, monkeypatch, tribunal, citacao):
    fonte = _fonte(tribunal)
    svc._index_candidate_juris(fonte, fonte.resolve({"documento": "d1"}))
    svc.conn.execute("INSERT INTO capture_marca(capture_id, marca) SELECT capture_id, 'api' FROM decision_document")
    svc.conn.commit()
    ident = _identidade(svc, monkeypatch, _fonte(tribunal, ao_ler=ValueError("ilegível")), citacao)
    assert (ident["status"], ident["reason_code"]) == ("unknown", "OBTENCAO_EM_CAMINHO_VETADO")


def test_consulta_das_listagens_usa_o_indice(svc):
    key = extract(CITACOES["tcu"][0])[0].decision
    primeira = svc._abrir_listagem(key)
    assert svc._estado_listagem(key) == (primeira, True)
    assert svc._abrir_listagem(key, se_a_ultima_nao_for=primeira) is None
    assert svc._abrir_listagem(key, se_a_ultima_for="outra") is None
    assert svc._fechar_listagem(key, primeira, None) and svc._estado_listagem(key) == (primeira, False)
    outra = replace(key, number="1234")  # chave de que a primeira é prefixo
    assert svc._estado_listagem(outra) == (None, False)
    chave = svc._chave_listagem(key)
    plano = svc.conn.execute("EXPLAIN QUERY PLAN SELECT MAX(key) FROM meta WHERE key > ? AND key < ?",
                             (chave, chave + ":")).fetchall()
    assert all("SEARCH" in p["detail"] for p in plano)


@pytest.mark.parametrize("tribunal,citacao", CASOS, ids=IDS)
def test_listagem_corrigida_pela_fonte_volta_a_confirmar(svc, monkeypatch, tribunal, citacao):
    _identidade(svc, monkeypatch, _fonte(tribunal, ao_ler=ValueError("ilegível")), citacao)
    corrigida = _so_um(tribunal)
    for offline in ("", "1"):
        monkeypatch.setenv("FV_OFFLINE", offline)
        ident = _identidade(svc, monkeypatch, corrigida, citacao)
        assert ident["reason_code"] == "DECISAO_CONFIRMADA_NA_CAPTURA"


# ---- CVM: a busca do portal é a listagem; conta o processo inteiro, de qualquer data -----------------------------

PAS = "19957.001234/2020-11"
CVM = (f"Conforme o PAS CVM nº {PAS}, j. 01/01/2020, decidiu-se.", f"Conforme o PAS CVM nº {PAS}, decidiu-se.")
IDS_CVM = ["com_data", "sem_data"]


def _cvm(datas=None, *, falho=None, ao_ler=None, mencao=(), exato=True):
    """Busca com os julgados de `datas`; `falho` e `ao_ler` ajustam a resposta de um; `mencao` só cita o processo."""
    datas = datas or {"d1": "2020-01-01", "d2": "2020-01-01"}
    cands = [Candidate("cvm_colegiado", cd, cd, url=f"https://conteudo.cvm.gov.br/decisoes/2020/{cd}.html")
             for cd in datas]

    def fetch(c):
        return replace(_resposta("cvm", c.key), url=c.url, final_url=c.url)

    def parse(resp):
        cd = resp.url.rsplit("/", 1)[-1].removesuffix(".html")
        if cd == "d2" and ao_ler is not None:
            raise ao_ler
        return ParsedDecision("cvm_colegiado", "decisao_colegiado_cvm", "CVM", cd, ementa=f"ementa {cd}",
                              text=f"texto {cd} {PAS}", judgment_date=datas[cd], class_name="PAS", organ="Colegiado",
                              rapporteur={"nome": "x"} if cd == falho else "Relator",
                              metadata={"processo": "19957.009999/2019-99" if cd in mencao else PAS})

    return SimpleNamespace(id="cvm_colegiado", authority="CVM", hosts={"conteudo.cvm.gov.br"}, fetch=fetch, parse=parse,
                           search=lambda q, **k: CandidateList(list(cands), total=len(cands) if exato else None, total_exato=exato or None))


def _recusa(ident):
    assert (ident["status"], ident["reason_code"]) == ("unknown", "UNICIDADE_NAO_DEMONSTRADA")


@pytest.mark.parametrize("citacao", CVM, ids=IDS_CVM)
def test_cvm_confirmacao_espera_todos_os_listados_gravados(svc, monkeypatch, citacao):
    for offline in ("", "", "1"):
        monkeypatch.setenv("FV_OFFLINE", offline)
        _recusa(_identidade(svc, monkeypatch, _cvm(falho="d2"), citacao))
    monkeypatch.delenv("FV_OFFLINE")
    ident = _identidade(svc, monkeypatch, _cvm(), citacao)
    assert (ident["status"], ident["reason_code"]) == ("verified", "PROCESSO_CONFIRMADO_MAIS_DE_UM_REGISTRO")


@pytest.mark.parametrize("citacao", CVM, ids=IDS_CVM)
def test_cvm_lote_so_vale_inteiro(svc, monkeypatch, citacao):
    gravar = svc._index_candidate_juris

    def interromper(conector, cand, **kw):
        if cand.key == "d2":
            raise KeyboardInterrupt
        return gravar(conector, cand, **kw)

    monkeypatch.setattr(svc, "_index_candidate_juris", interromper)
    with pytest.raises(KeyboardInterrupt):
        _identidade(svc, monkeypatch, _cvm(), citacao)
    monkeypatch.setenv("FV_OFFLINE", "1")
    _recusa(_identidade(svc, monkeypatch, _cvm(), citacao))


@pytest.mark.parametrize("citacao", CVM, ids=IDS_CVM)
@pytest.mark.parametrize("erro", [ValueError("ilegível"), Unavailable("EVIDENCIA_AUSENTE")], ids=["erro", "indisponivel"])
def test_cvm_falha_de_leitura_continua_indisponivel(svc, monkeypatch, citacao, erro):
    assert _identidade(svc, monkeypatch, _cvm(ao_ler=erro), citacao)["status"] == "unavailable"
    assert _gravadas(svc) == 0


def test_cvm_listagem_conta_o_processo_de_qualquer_data(svc, monkeypatch):
    """A listagem é do processo, não da data."""
    _recusa(_identidade(svc, monkeypatch, _cvm(falho="d2"), CVM[0]))
    outra = _cvm({"d3": "2020-02-02", "d4": "2020-02-02", "d2": "2020-01-01"}, falho="d2")
    _recusa(_identidade(svc, monkeypatch, outra, CVM[0].replace("01/01", "02/02")))
    monkeypatch.setenv("FV_OFFLINE", "1")
    _recusa(_identidade(svc, monkeypatch, outra, CVM[0]))


def test_cvm_datada_espera_os_listados_de_outra_data(svc, monkeypatch):
    datas = {"d1": "2020-01-01", "d2": "2020-02-02"}
    for offline in ("", "1"):
        monkeypatch.setenv("FV_OFFLINE", offline)
        _recusa(_identidade(svc, monkeypatch, _cvm(datas, falho="d2"), CVM[0]))
    monkeypatch.delenv("FV_OFFLINE")
    ident = _identidade(svc, monkeypatch, _cvm(datas), CVM[0])
    assert (ident["status"], ident["reason_code"]) == ("verified", "DECISAO_CONFIRMADA_NA_CAPTURA")


@pytest.mark.parametrize("citacao", CVM, ids=IDS_CVM)
def test_cvm_listagem_corrigida_pela_fonte_volta_a_confirmar(svc, monkeypatch, citacao):
    _identidade(svc, monkeypatch, _cvm(falho="d2"), citacao)
    for offline in ("", "1"):
        monkeypatch.setenv("FV_OFFLINE", offline)
        ident = _identidade(svc, monkeypatch, _cvm({"d1": "2020-01-01"}), citacao)
        assert ident["reason_code"] == "DECISAO_CONFIRMADA_NA_CAPTURA"

# ---- A listagem com mais de um item abre antes de qualquer leitura, filtro de data ou exame de completude --------

TRES = ["tcu", "stj", "cvm"]
FALHAS = [{"ao_ler": ValueError("ilegível")}, {"ao_ler": Unavailable("EVIDENCIA_AUSENTE")}, {"ao_ler": OSError("disco")}]
IDS_FALHAS = ["leitura", "indisponivel", "sistema"]


def _par(tribunal):
    return CVM if tribunal == "cvm" else CITACOES[tribunal]


def _um(tribunal):
    return _cvm({"d1": "2020-01-01"}) if tribunal == "cvm" else _so_um(tribunal)


def _dois(tribunal, **falha):
    return _cvm(**falha) if tribunal == "cvm" else _fonte(tribunal, **falha)


def _parcial(tribunal):
    """Os mesmos dois itens, sem a fonte afirmar que a lista está completa."""
    if tribunal == "cvm":
        return _cvm(exato=False)
    fonte = _fonte(tribunal)
    resolver = fonte.resolve

    def resolve(chave, listagem=None):
        cand = resolver(chave, listagem)
        if listagem is not None:
            listagem.update(completa=False)
        return cand

    fonte.resolve = resolve
    return fonte


def _esperam(svc, monkeypatch, fonte, citacoes):
    for offline in ("1", ""):
        monkeypatch.setenv("FV_OFFLINE", offline)
        for citacao in citacoes:
            assert _identidade(svc, monkeypatch, fonte, citacao)["status"] != "verified", (offline, citacao)


@pytest.mark.parametrize("com_data_antes", [False, True], ids=["prova_sem_data", "prova_com_data"])
@pytest.mark.parametrize("falha", FALHAS, ids=IDS_FALHAS)
@pytest.mark.parametrize("tribunal", TRES)
def test_listagem_nova_suspende_a_confirmacao_anterior(svc, monkeypatch, tribunal, falha, com_data_antes):
    com_data, sem_data = _par(tribunal)
    for citacao in ([com_data, sem_data] if com_data_antes else [sem_data]):
        assert _identidade(svc, monkeypatch, _um(tribunal), citacao)["status"] == "verified"
    outra_data = com_data.replace("01/01/2020", "02/01/2020")
    assert _identidade(svc, monkeypatch, _dois(tribunal, **falha), outra_data)["status"] != "verified"
    monkeypatch.setenv("FV_OFFLINE", "1")
    for citacao in (com_data, sem_data):
        assert _identidade(svc, monkeypatch, _um(tribunal), citacao)["status"] == "unknown", citacao


@pytest.mark.parametrize("tribunal", TRES)
def test_listagem_parcial_com_mais_de_um_fica_aberta(svc, monkeypatch, tribunal):
    com_data, sem_data = _par(tribunal)
    assert _identidade(svc, monkeypatch, _um(tribunal), sem_data)["status"] == "verified"
    outra_data = com_data.replace("01/01/2020", "02/01/2020")
    assert _identidade(svc, monkeypatch, _parcial(tribunal), outra_data)["status"] != "verified"
    _esperam(svc, monkeypatch, _parcial(tribunal), (com_data, sem_data))


@pytest.mark.parametrize("citacao", CVM, ids=IDS_CVM)
def test_cvm_mencao_listada_se_le_para_completar(svc, monkeypatch, citacao):
    """O item que só menciona o processo se lê, sem se gravar como julgado dele."""
    ident = _identidade(svc, monkeypatch, _cvm(mencao=("d2",)), citacao)
    assert svc.conn.execute("SELECT COUNT(*) FROM decision").fetchone()[0] == 1
    assert ident["status"] == ("verified" if "j." in citacao else "unknown")
    assert svc._estado_listagem(extract(citacao)[0].decision)[1] is False


def test_cvm_so_mencoes_completa_a_listagem(svc, monkeypatch):
    _identidade(svc, monkeypatch, _cvm(mencao=("d1", "d2")), CVM[0])
    assert _gravadas(svc) == 0 and svc._estado_listagem(extract(CVM[0])[0].decision)[1] is False


@pytest.mark.parametrize("citacao", CVM, ids=IDS_CVM)
def test_cvm_mencao_sem_leitura_mantem_a_listagem_aberta(svc, monkeypatch, citacao):
    assert _identidade(svc, monkeypatch, _cvm({"d1": "2020-01-01"}), CVM[1])["status"] == "verified"
    outra_data = CVM[0].replace("01/01/2020", "02/01/2020")
    _identidade(svc, monkeypatch, _cvm(mencao=("d2",), ao_ler=ValueError("ilegível")), outra_data)
    monkeypatch.setenv("FV_OFFLINE", "1")
    _recusa(_identidade(svc, monkeypatch, _cvm(), citacao))


# ---- Banco indisponível na listagem: recusa -----------------------------------------------------------------------

@pytest.mark.parametrize("onde", ["_abrir_listagem", "_index_candidate_juris", "_fechar_listagem"])
@pytest.mark.parametrize("tribunal", TRES)
def test_banco_travado_na_listagem_nao_confirma(svc, monkeypatch, tribunal, onde):
    def travado(*a, **k):
        raise sqlite3.OperationalError("database is locked")

    with monkeypatch.context() as m:
        m.setattr(svc, onde, travado)
        for citacao in _par(tribunal):
            assert _identidade(svc, m, _dois(tribunal), citacao)["status"] != "verified"
    monkeypatch.setenv("FV_OFFLINE", "1")
    if onde == "_fechar_listagem":  # gravados e sem fecho: o acervo também espera
        for citacao in _par(tribunal):
            _recusa(_identidade(svc, monkeypatch, _dois(tribunal), citacao))
    else:
        for citacao in _par(tribunal):
            assert _identidade(svc, monkeypatch, _dois(tribunal), citacao)["status"] != "verified"


@pytest.mark.parametrize("tribunal", TRES)
def test_listagem_de_um_so_completa_depois_de_gravado(svc, monkeypatch, tribunal):
    com_data, sem_data = _par(tribunal)
    assert _identidade(svc, monkeypatch, _um(tribunal), sem_data)["status"] == "verified"
    _identidade(svc, monkeypatch, _dois(tribunal, ao_ler=ValueError("ilegível")), com_data.replace("01/01", "02/01"))
    with monkeypatch.context() as m:
        m.setattr(svc, "_index_candidate_juris", lambda *a, **k: None)
        assert _identidade(svc, m, _um(tribunal), com_data.replace("01/01", "02/01"))["status"] != "verified"
        _identidade(svc, m, _um(tribunal), sem_data)
    monkeypatch.setenv("FV_OFFLINE", "1")
    for citacao in (com_data, sem_data):
        assert _identidade(svc, monkeypatch, _um(tribunal), citacao)["status"] == "unknown", citacao


@pytest.mark.parametrize("resolucao", [None, Unavailable("stj_indice_ilegivel")], ids=["resolve", "indisponivel"])
def test_stj_item_oculto_conta_como_listado(svc, monkeypatch, resolucao):
    com_data, sem_data = CITACOES["stj"]
    assert _identidade(svc, monkeypatch, _so_um("stj"), sem_data)["status"] == "verified"
    fonte = _so_um("stj")
    resolver = fonte.resolve

    def resolve(chave, listagem=None):
        cand = resolver(chave, listagem)
        if listagem is not None:
            listagem.update(ocultos=1, completa=False)
            if resolucao is not None:
                raise resolucao
        return cand

    fonte.resolve = resolve
    _identidade(svc, monkeypatch, fonte, com_data.replace("01/01/2020", "02/01/2020"))
    monkeypatch.setenv("FV_OFFLINE", "1")
    for citacao in (com_data, sem_data):
        assert _identidade(svc, monkeypatch, _so_um("stj"), citacao)["status"] == "unknown", citacao


def _linhas_listagem(conn):
    return [tuple(r) for r in conn.execute(
        "SELECT key,value FROM meta WHERE key GLOB 'listagem_multipla:*' "
        "OR key GLOB 'fecho_listagem_multipla:*' ORDER BY key")]


@pytest.mark.parametrize("tribunal", TRES)
@pytest.mark.parametrize("etapa", ["obtencao", "leitura", "gravacao", "parcial"])
@pytest.mark.parametrize("estado_destino", ["novo", "fechado", "aberto"])
def test_listagem_aberta_acompanha_snapshot(svc, monkeypatch, tmp_path, tribunal, etapa, estado_destino):
    from freoa_verifica import snapshot

    com_data, sem_data = _par(tribunal)
    key = extract(com_data)[0].decision
    assert _identidade(svc, monkeypatch, _um(tribunal), sem_data)["status"] == "verified"
    fonte = _parcial(tribunal) if etapa == "parcial" else _dois(tribunal)
    with monkeypatch.context() as m:
        if etapa == "obtencao":
            baixar = fonte.fetch

            def obter(c):
                if c.key == "d2":
                    raise Unavailable("EVIDENCIA_AUSENTE")
                return baixar(c)

            m.setattr(fonte, "fetch", obter)
        elif etapa == "leitura":
            fonte = _dois(tribunal, ao_ler=ValueError("ilegível"))
        elif etapa == "gravacao":
            gravar = svc._index_candidate_juris

            def registrar(conector, cand, **kw):
                return None if cand.key == "d2" else gravar(conector, cand, **kw)

            m.setattr(svc, "_index_candidate_juris", registrar)
        assert _identidade(svc, m, fonte, com_data.replace("01/01", "02/01"))["status"] != "verified"
    aberta, pendente = svc._estado_listagem(key)
    assert pendente
    with monkeypatch.context() as m:
        m.setenv("FV_OFFLINE", "1")
        for citacao in (com_data, sem_data):
            _recusa(_identidade(svc, m, fonte, citacao))
    pacote = tmp_path / "pacote"
    assert svc.snapshot_export(pacote)["status"] == "ok"
    with closing(sqlite3.connect(pacote / "verifica.sqlite3")) as banco:
        assert _linhas_listagem(banco) == [(aberta, svc.conn.execute(
            "SELECT value FROM meta WHERE key=?", (aberta,)).fetchone()[0])]
    with Verifica(tmp_path / "destino") as destino:
        if estado_destino != "novo":
            for _ in range(3):
                anterior = destino._abrir_listagem(key)
                assert destino._fechar_listagem(key, anterior, anterior)
            if estado_destino == "aberto":
                destino._abrir_listagem(key)
        anterior = destino._estado_listagem(key)[0]
        fechos = [r for r in _linhas_listagem(destino.conn) if r[0].startswith("fecho_")]
        publicar, vistos = snapshot.os.replace, []

        def acompanhar(origem, alvo):
            if Path(origem).name == "merged.sqlite3":
                with closing(sqlite3.connect(origem)) as banco:
                    linhas = _linhas_listagem(banco)
                    ultima = max(k for k, v in linhas if k.startswith("listagem_multipla:"))
                    assert "fecho_" + ultima not in dict(linhas)
                    assert anterior is None or ultima > anterior
                    assert banco.execute("SELECT count(*) FROM decision").fetchone()[0] > 0
                    vistos.append(ultima)
            return publicar(origem, alvo)

        with monkeypatch.context() as m:
            m.setattr(snapshot.os, "replace", acompanhar)
            instalado = destino.snapshot_install(pacote, aceitar_nao_vinculado=True)
        assert instalado["status"] == "ok", instalado
        atual, pendente = destino._estado_listagem(key)
        assert pendente and vistos == [atual]
        assert int(atual.rsplit("@", 1)[1]) == (int(anterior.rsplit("@", 1)[1]) if anterior else 0) + 1
        assert [r for r in _linhas_listagem(destino.conn) if r[0].startswith("fecho_")] == fechos
        with monkeypatch.context() as m:
            m.setenv("FV_OFFLINE", "1")
            for citacao in (com_data, sem_data):
                _recusa(_identidade(destino, m, fonte, citacao))
        _esperam(destino, monkeypatch, _parcial(tribunal), (com_data, sem_data))
        monkeypatch.delenv("FV_OFFLINE", raising=False)
        for citacao in (com_data, sem_data):
            ident = _identidade(destino, monkeypatch, _dois(tribunal), citacao)
            assert (ident["status"], ident["reason_code"]) == ("verified", "PROCESSO_CONFIRMADO_MAIS_DE_UM_REGISTRO")
        assert destino._estado_listagem(key)[1] is False


@pytest.mark.parametrize("tribunal", TRES)
@pytest.mark.parametrize("com_fecho", [False, True])
@pytest.mark.parametrize("destino_aberto", [False, True])
def test_snapshot_conserva_listagens_do_destino(svc, monkeypatch, tmp_path, tribunal, com_fecho, destino_aberto):
    com_data, sem_data = _par(tribunal)
    key = extract(com_data)[0].decision
    assert _identidade(svc, monkeypatch, _um(tribunal), com_data)["status"] == "verified"
    if com_fecho:
        svc._abrir_listagem(key)
        aberta = svc._abrir_listagem(key)
        assert svc._fechar_listagem(key, aberta, aberta)
    pacote = tmp_path / "pacote"
    assert svc.snapshot_export(pacote)["status"] == "ok"
    with closing(sqlite3.connect(pacote / "verifica.sqlite3")) as banco:
        assert _linhas_listagem(banco) == []
    with Verifica(tmp_path / "destino") as destino:
        if destino_aberto:
            destino._abrir_listagem(key)
        antes = _linhas_listagem(destino.conn)
        resultado = destino.snapshot_install(pacote, aceitar_nao_vinculado=True)
        assert resultado["status"] == "ok", resultado
        assert _linhas_listagem(destino.conn) == antes
        monkeypatch.setenv("FV_OFFLINE", "1")
        ident = _identidade(destino, monkeypatch, _um(tribunal), com_data)
        assert ident["status"] == ("unknown" if destino_aberto else "verified")
        assert _identidade(destino, monkeypatch, _um(tribunal), sem_data)["status"] == "unknown"


@pytest.mark.parametrize("tribunal", TRES)
def test_mesclagem_abre_listagem_do_pacote(svc, monkeypatch, tmp_path, tribunal):
    from freoa_verifica.snapshot import _merge_attach

    com_data, _ = _par(tribunal)
    key = extract(com_data)[0].decision
    assert _identidade(svc, monkeypatch, _um(tribunal), com_data)["status"] == "verified"
    aberta = svc._abrir_listagem(key)
    assert svc._fechar_listagem(key, aberta, aberta)
    with Verifica(tmp_path / "destino") as destino:
        anterior = destino._abrir_listagem(key)
        _merge_attach(destino.home / "verifica.sqlite3", svc.home / "verifica.sqlite3")
        atual, pendente = destino._estado_listagem(key)
        assert pendente and atual > anterior
        assert not any(k.startswith("fecho_") for k, v in _linhas_listagem(destino.conn))
        assert destino.conn.execute("SELECT count(*) FROM decision").fetchone()[0] == 1



def _costura_visao(monkeypatch, momento, acao):
    from freoa_verifica import snapshot

    conectar = snapshot.connect
    definir = snapshot.derivados.definir
    restaurar = snapshot._restore_stj_ementas

    class ConexaoExportada:
        def __init__(self, conn):
            self.conn = conn
            self.commits = 0

        def __getattr__(self, nome):
            return getattr(self.conn, nome)

        def commit(self):
            self.conn.commit()
            self.commits += 1
            if momento == "registro" and self.commits == 1:
                acao()

        def executemany(self, sql, parametros):
            if momento == "erro" and sql.startswith("INSERT OR IGNORE INTO decision("):
                acao()
                raise sqlite3.OperationalError("copia_interrompida")
            return self.conn.executemany(sql, parametros)

    def definir_versao(conn, versao):
        definir(conn, versao)
        if momento == "versao" and isinstance(conn, ConexaoExportada):
            acao()

    def restaurar_tabelas(conn, home):
        if momento == "tabelas":
            acao()
        return restaurar(conn, home)

    monkeypatch.setattr(snapshot, "connect", lambda *a, **kw: ConexaoExportada(conectar(*a, **kw)))
    monkeypatch.setattr(snapshot.derivados, "definir", definir_versao)
    monkeypatch.setattr(snapshot, "_restore_stj_ementas", restaurar_tabelas)


@pytest.mark.parametrize("tribunal", TRES)
@pytest.mark.parametrize("formato", ["diretorio", "tar"])
@pytest.mark.parametrize("momento", ["versao", "registro", "tabelas"])
@pytest.mark.parametrize("limite", [False, True], ids=["padrao", "limite"])
def test_snapshot_le_origem_numa_so_visao(svc, monkeypatch, tmp_path, tribunal, formato, momento, limite):
    from freoa_verifica import snapshot

    com_data, sem_data = _par(tribunal)
    key = extract(com_data)[0].decision
    assert _identidade(svc, monkeypatch, _um(tribunal), sem_data)["status"] == "verified"
    limite_original = snapshot.BLOB_SIZE_LIMIT
    if limite:
        tamanho = svc.conn.execute("SELECT sum(size) FROM capture").fetchone()[0]
        monkeypatch.setattr(snapshot, "BLOB_SIZE_LIMIT", tamanho)
    controle = tmp_path / "controle"
    assert svc.snapshot_export(controle)["status"] == "ok"
    respostas = []
    with Verifica(tmp_path / "controle_home") as destino:
        assert destino.snapshot_install(controle, aceitar_nao_vinculado=True)["status"] == "ok"
        with monkeypatch.context() as m:
            m.setenv("FV_OFFLINE", "1")
            for citacao in (com_data, sem_data):
                ident = _identidade(destino, m, _um(tribunal), citacao)
                respostas.append((ident["status"], ident["reason_code"]))
    pacote = tmp_path / ("pacote.tar.gz" if formato == "tar" else "pacote")
    vistos = []
    comandos = []
    svc.conn.set_trace_callback(comandos.append)
    with Verifica(svc.home) as escritor:
        escritor.conn.execute("PRAGMA busy_timeout=0")

        def escrever():
            vistos.append(svc.conn.in_transaction)
            if tribunal == "tcu":
                _identidade(escritor, monkeypatch, _dois(tribunal), com_data.replace("01/01", "02/01"))
            assert _identidade(escritor, monkeypatch, _parcial(tribunal),
                               com_data.replace("01/01", "02/01"))["status"] != "verified"
            assert escritor.conn.execute("SELECT count(*) FROM decision").fetchone()[0] == 2
            assert escritor._estado_listagem(key)[1]

        with monkeypatch.context() as m:
            _costura_visao(m, momento, escrever)
            assert svc.snapshot_export(pacote)["status"] == "ok"
        assert len(vistos) == 1
        assert not svc.conn.in_transaction
        escritor.conn.execute("INSERT INTO meta(key,value) VALUES ('visao_teste','ok')")
        escritor.conn.commit()
    assert svc.conn.execute("SELECT count(*) FROM decision").fetchone()[0] == 2
    assert svc._estado_listagem(key)[1]
    if formato == "diretorio":
        with closing(sqlite3.connect(pacote / "verifica.sqlite3")) as banco:
            assert banco.execute("SELECT count(*) FROM decision").fetchone()[0] == 1
            assert _linhas_listagem(banco) == []
    with Verifica(tmp_path / "destino") as destino:
        assert destino.snapshot_install(pacote, aceitar_nao_vinculado=True)["status"] == "ok"
        assert destino.conn.execute("SELECT count(*) FROM decision").fetchone()[0] == 1
        assert _linhas_listagem(destino.conn) == []
        with monkeypatch.context() as m:
            m.setenv("FV_OFFLINE", "1")
            for citacao, esperado in zip((com_data, sem_data), respostas, strict=True):
                ident = _identidade(destino, m, _dois(tribunal), citacao)
                assert (ident["status"], ident["reason_code"]) == esperado
                assert ident["reason_code"] != "PROCESSO_CONFIRMADO_MAIS_DE_UM_REGISTRO"
    assert "BEGIN" in comandos
    svc.conn.set_trace_callback(None)
    assert vistos == [True]
    monkeypatch.setattr(snapshot, "BLOB_SIZE_LIMIT", limite_original)
    seguinte = tmp_path / "seguinte"
    assert svc.snapshot_export(seguinte)["status"] == "ok"
    assert not svc.conn.in_transaction
    with closing(sqlite3.connect(seguinte / "verifica.sqlite3")) as banco:
        assert banco.execute("SELECT count(*) FROM decision").fetchone()[0] == 2
        assert len(_linhas_listagem(banco)) == 1
    with Verifica(tmp_path / "seguinte_home") as destino:
        assert destino.snapshot_install(seguinte, aceitar_nao_vinculado=True)["status"] == "ok"
        monkeypatch.setenv("FV_OFFLINE", "1")
        for citacao in (com_data, sem_data):
            _recusa(_identidade(destino, monkeypatch, _dois(tribunal), citacao))


@pytest.mark.parametrize("tribunal", TRES)
@pytest.mark.parametrize("erro", [False, True], ids=["concluida", "interrompida"])
def test_snapshot_encerra_sua_visao(svc, monkeypatch, tmp_path, tribunal, erro):
    assert _identidade(svc, monkeypatch, _um(tribunal), _par(tribunal)[1])["status"] == "verified"
    vistos = []
    with monkeypatch.context() as m:
        _costura_visao(m, "erro" if erro else "registro", lambda: vistos.append(svc.conn.in_transaction))
        if erro:
            with pytest.raises(sqlite3.OperationalError, match="copia_interrompida"):
                svc.snapshot_export(tmp_path / "pacote")
        else:
            assert svc.snapshot_export(tmp_path / "pacote")["status"] == "ok"
    assert not svc.conn.in_transaction
    assert vistos == [True]
    with Verifica(svc.home) as escritor:
        escritor.conn.execute("PRAGMA busy_timeout=0")
        escritor.conn.execute("INSERT INTO meta(key,value) VALUES ('visao_teste','ok')")
        escritor.conn.commit()

    from freoa_verifica import snapshot

    comandos = []
    svc.conn.execute("BEGIN")
    svc.conn.execute("SELECT count(*) FROM decision").fetchone()
    svc.conn.set_trace_callback(comandos.append)
    try:
        with monkeypatch.context() as m:
            _costura_visao(m, "erro" if erro else "registro", lambda: None)
            if erro:
                with pytest.raises(sqlite3.OperationalError, match="copia_interrompida"):
                    snapshot.export_snapshot(svc.conn, svc.home, tmp_path / "em_curso")
            else:
                assert snapshot.export_snapshot(svc.conn, svc.home, tmp_path / "em_curso")["status"] == "ok"
        assert svc.conn.in_transaction
        assert not any(sql in ("BEGIN", "COMMIT", "ROLLBACK") for sql in comandos)
    finally:
        svc.conn.set_trace_callback(None)
        svc.conn.rollback()
