"""Decisão 0172: ausência atestada na fonte (CF, art. 195, § 18). Documentos sintéticos, sem rede."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from freoa_verifica import indice_federal
from freoa_verifica.aliases import WorkKey
from freoa_verifica.parsers.planalto import parse_planalto
from freoa_verifica.service import Verifica
from freoa_verifica.store import repo
from tests.test_carga import ambiente, carga, executar, resposta0098  # noqa: F401
from tests.test_renovacao_nucleo import renovar

CF = WorkKey("federal", "constituicao", "1988", 1988)
URL = "https://www.planalto.gov.br/ccivil_03/constituicao/constituicao.htm"
CITA = "art. 195, § 18, da Constituição Federal"
ADCT_CAB = "ATO DAS DISPOSIÇÕES CONSTITUCIONAIS TRANSITÓRIAS"
T0, T1, T2 = (datetime.now(timezone.utc) - timedelta(days=d) for d in (30, 22, 1))


@pytest.fixture(autouse=True)
def _offline(monkeypatch):
    monkeypatch.setenv("FV_OFFLINE", "1")


def _cf(pars=(17, 18, 19), artigos=(1, 195), marca=""):
    corpo = "".join(
        f"<p>Art. {a}. Artigo {a}{marca}.</p>"
        + ("".join(f"<p>§ {n}. Paragrafo {n}.</p>" for n in pars) if a == 195 else "")
        for a in artigos)
    return ("<html><h1>CONSTITUIÇÃO DA REPÚBLICA FEDERATIVA DO BRASIL DE 1988</h1>"
            f"{corpo}<p>{ADCT_CAB}</p><p>Art. 1º Transitório.</p></html>").encode()


def _idx(s, quando=T0, *, key=CF, url=URL, body=None, legado=False, **cf):
    body = body or _cf(**cf)
    rw = s.indexar_obra(source_id="planalto", work_key=key, document=parse_planalto(body), body=body, url=url,
                        fetched_at=quando.isoformat(), content_type="text/html; charset=utf-8",
                        resposta=None if legado else resposta0098(body, url, quando.isoformat()))
    s.conn.commit()
    return rw


def _marcadas(s):
    return [r[0] for r in s.conn.execute("SELECT capture_id FROM parsed_document WHERE candidato_ao_vivo=1")]


def _identidade(s, citacao=CITA, texto="Paragrafo 18."):
    r = s.verificar_citacao(citacao, texto)
    return r["identity"]["status"], r["identity"]["reason_code"]


DIVERGENTE = ("unknown", "ESTRUTURA_DIVERGENTE_ENTRE_CAPTURAS")


def test_parser_sintetico_produz_o_caminho_atestado():
    assert {("", "art195.par17"), ("", "art195.par18")} <= {
        (p.scope or "", p.path) for p in parse_planalto(_cf()).provisions}


def test_sem_par18_e_promovida_e_servida(tmp_path):
    with Verifica(tmp_path) as s:
        antiga = _idx(s)
        nova = _idx(s, T1, pars=(17, 19))
        assert nova.capture_id != antiga.capture_id and _marcadas(s) == []
    with Verifica(tmp_path) as s:
        assert s._rebuild_from_db(CF, _exact=True).capture_id == nova.capture_id


@pytest.mark.parametrize("cf", [{"pars": (19,)}, {"pars": (17, 19), "artigos": (195,)}, {"artigos": (195,)}])
def test_outra_perda_rebaixa_e_perdidos_so_traz_o_outro(tmp_path, cf):
    with Verifica(tmp_path) as s:
        antiga = _idx(s)
        assert _idx(s, T1, **cf).capture_id == antiga.capture_id
        assert len(_marcadas(s)) == 1
        _, perdas, _ = repo.avaliar_monotonia(s.conn, antiga.work_id)
        assert perdas == []  # já marcada: sai do percurso
        s.conn.execute("UPDATE parsed_document SET candidato_ao_vivo=0")
        _, perdas, _ = repo.avaliar_monotonia(s.conn, antiga.work_id)
        assert perdas[0]["perdidos"] == (["art195.par17"] if 19 in cf.get("pars", ()) and "artigos" not in cf
                                        else ["art1"])


@pytest.mark.parametrize("com_anterior", [True, False])
@pytest.mark.parametrize("reabrir", [True, False])
def test_consulta_ao_par18_nunca_e_not_found(tmp_path, com_anterior, reabrir):
    with Verifica(tmp_path) as s:
        if com_anterior:
            _idx(s)
        _idx(s, T1, pars=(17, 19))
        if not reabrir:
            assert _identidade(s) == DIVERGENTE
    if reabrir:
        with Verifica(tmp_path) as s:
            assert _identidade(s) == DIVERGENTE


def test_conhecidos_traz_o_atestado_so_na_cf(tmp_path):
    with Verifica(tmp_path) as s:
        cf = _idx(s, pars=(17, 19))
        assert "art195.par18" in repo.avaliar_monotonia(s.conn, cf.work_id)[2]
        lei = _idx(s, key=WorkKey("federal", "lei", "9999", 2000), url="https://www.planalto.gov.br/ccivil_03/leis/l9999.htm",
                   body=b"<html><h1>LEI N\xc2\xba 9.999, DE 1 DE JANEIRO DE 2000</h1><p>Art. 195. Um.</p></html>")
        assert "art195.par18" not in repo.avaliar_monotonia(s.conn, lei.work_id)[2]


def test_inexistente_na_cf_continua_not_found(tmp_path):
    with Verifica(tmp_path) as s:
        _idx(s, pars=(17, 19))
    with Verifica(tmp_path) as s:
        assert _identidade(s, "art. 195, § 40, da Constituição Federal", "x") == ("not_found", "DISPOSITIVO_INEXISTENTE")


def _lei(com_par18):
    ps = "".join(f"<p>§ {n}. P{n}.</p>" for n in ((17, 18, 19) if com_par18 else (17, 19)))
    return ("<html><h1>LEI Nº 9.999, DE 1 DE JANEIRO DE 2000</h1><p>Art. 195. Um.</p>" + ps + "</html>").encode()


def test_mesmo_caminho_em_outra_lei_rebaixa(tmp_path):
    key = WorkKey("federal", "lei", "9999", 2000)
    url = "https://www.planalto.gov.br/ccivil_03/leis/l9999.htm"
    with Verifica(tmp_path) as s:
        antiga = _idx(s, key=key, url=url, body=_lei(True))
        assert _idx(s, T1, key=key, url=url, body=_lei(False)).capture_id == antiga.capture_id
        assert len(_marcadas(s)) == 1


def test_adct_art195_par18_rebaixa(tmp_path):
    extra = "<p>Art. 195. Transitório.</p><p>§ 18. T18.</p></html>"
    com = _cf().replace(b"</html>", extra.encode())
    sem = _cf().replace(b"</html>", b"<p>Art. 195. Transit\xc3\xb3rio.</p></html>")
    assert "adct/art195.par18" in {p.path for p in parse_planalto(com).provisions}
    with Verifica(tmp_path) as s:
        antiga = _idx(s, body=com)
        assert _idx(s, T1, body=sem).capture_id == antiga.capture_id


def test_fonte_restitui_o_par18(tmp_path):
    with Verifica(tmp_path) as s:
        _idx(s)
        _idx(s, T1, pars=(17, 19))
        volta = _idx(s, T2, marca=" de novo")
        assert _marcadas(s) == []
    with Verifica(tmp_path) as s:
        assert s._rebuild_from_db(CF, _exact=True).capture_id == volta.capture_id
        assert _identidade(s)[0] == "verified"


def test_marcada_permanece_e_aplicar_e_idempotente(tmp_path):
    with Verifica(tmp_path) as s:
        _idx(s)
        nova = _idx(s, T1, pars=(17, 19))
        s.conn.execute("UPDATE parsed_document SET candidato_ao_vivo=1 WHERE capture_id=?", (nova.capture_id,))
        assert repo.aplicar_monotonia(s.conn) == repo.aplicar_monotonia(s.conn) == []
        assert _marcadas(s) == [nova.capture_id]


def _nucleo(s, itens):
    entradas = [{"especie": "constituicao", "numero": n, "ano": 1988, "conferir": False, "rotulo": str(n)}
                for n in (None, "ADCT")]
    indice_federal.NUCLEO_TITULAR.write_text(json.dumps(entradas), encoding="utf-8")
    for n in itens:
        s.conn.execute("INSERT INTO indice_federal(urn, especie, numero, ano, data, prioridade) "
                       "VALUES (?, 'constituicao', ?, 1988, '', 0)", (n, n))
    s.conn.commit()


def test_carregar_marca_cf_e_adct_com_uma_obtencao(carga, ambiente, monkeypatch):
    monkeypatch.setenv("FV_OFFLINE", "0")
    _nucleo(ambiente, ("None", "ADCT"))
    _idx(ambiente, legado=True)  # modelo anterior com o § 18, inadmissível para a carga
    chamadas = []

    def capturar(svc, item):
        chamadas.append(item.urn)
        return _idx(svc, T2, pars=(17, 19))

    monkeypatch.setattr(carga, "_capturar", capturar)
    executar(carga, ambiente)
    ids = {i.capture_id for i in carga._itens(ambiente.conn)}
    assert len(chamadas) == 1 and len(ids) == 1 and None not in ids
    assert carga.cobertura(ambiente.conn)["nucleo"]["capturados"] == 2


@pytest.mark.parametrize("pars,renova", [((17, 19), True), ((19,), False)])
def test_renovar_nucleo(carga, ambiente, monkeypatch, pars, renova):
    monkeypatch.setenv("FV_OFFLINE", "0")
    _nucleo(ambiente, ("None", "ADCT"))
    antigo = _idx(ambiente, T1)
    for item in carga._itens(ambiente.conn):
        carga._marcar(ambiente.conn, item, antigo.capture_id)
    monkeypatch.setattr(carga, "_capturar", lambda svc, item: _idx(svc, T2, pars=pars))
    r = renovar(carga, ambiente)
    assert bool(r["renovadas"]) is renova
    marcas = {i.capture_id for i in carga._itens(ambiente.conn)}
    assert (antigo.capture_id not in marcas) is renova
