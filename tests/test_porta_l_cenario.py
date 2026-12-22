"""Preparador de cenários da Porta L (scripts/porta_l_cenario.py): tudo em tmp_path, sem rede.

Fixtures inventadas, declaradas aqui: obra fictícia (Lei 99.999/2099), texto inventado, domínios `.invalid`.
"""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import os
import socket
import subprocess
import tempfile
from pathlib import Path

import pytest
from tests._temp_externo import criar_temporario, temporario_externo

from freoa_verifica import porta_l, transport as tr
from freoa_verifica.connectors import normas_leg
from freoa_verifica.parsers.isolated import pdf_texto
from freoa_verifica.parsers.camara_anexo import parse_camara_anexo

pytestmark = pytest.mark.repositorio

RAIZ = Path(__file__).resolve().parent.parent
if not (RAIZ / "scripts" / "porta_l_cenario.py").exists():  # job da wheel: sem checkout
    pytest.skip("exige o checkout (scripts/)", allow_module_level=True)
_spec = importlib.util.spec_from_file_location("porta_l_cenario", RAIZ / "scripts" / "porta_l_cenario.py")
sc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sc)

_CONECTOR_FETCH_ORIGINAL = normas_leg.connector_fetch  # o conftest o fecha em todo teste; aqui o transporte é o do produto
ROTULO = "cenario_sintetico_controlado"
URL = "https://exemplo.invalid/lei99999.htm"
HOSTS = frozenset({"exemplo.invalid", "mapeado.invalid"})
HTML = "<html><body><!-- CENARIO_SINTETICO_CONTROLADO --><h1>LEI Nº 99.999, DE 1º DE JANEIRO DE 2099.</h1><p>Art. 1º Texto inventado.</p></body></html>"
EXEMPLO = {
    "id": "EXEMPLO-01",
    "consulta": {"funcao": "verificar_citacao", "parametros": {"citacao": "art. 1º da Lei 99.999/2099"}},
    "esperado": {"comportamento": "unknown"},
    "cenario": {"sintetico": True, "rotulo": ROTULO},
    "fixture": {
        "schema": "porta-l-fixture-spec/1", "id": "EXEMPLO-01", "sintetico": True, "rotulo": ROTULO,
        "nome_recibo": f"EXEMPLO-01-{ROTULO}", "rede_real": False,
        "recursos": [{"id": "documento", "rota_logica": URL, "status_http": 200,
                      "content_type": "text/html; charset=utf-8", "conteudo_utf8": HTML,
                      "sintetico": True, "origem_oficial": False, "preparacao": "Instrução inventada."}],
        "pre_condicoes": ["Condição inventada."], "preparacao_comum": ["Preparação comum inventada."],
        "criterios": {"comportamento_reduzido": "unknown"}},
}


def registro(**mods):
    """Cópia do exemplo; `mods` é função que a altera no lugar."""
    r = copy.deepcopy(EXEMPLO)
    for f in mods.values():
        f(r)
    return r


def recurso(r, i=0):
    return r["fixture"]["recursos"][i]


def escrever(tmp_path, *registros, nome="cenarios.jsonl"):
    arq = tmp_path / nome
    arq.write_bytes(b"".join(json.dumps(r, ensure_ascii=False).encode("utf-8") + b"\n" for r in registros))
    return arq


@pytest.fixture
def tmp_path():
    """Fora do checkout: o preparador recusa destino dentro de repositório git (o basetemp do pytest fica no worktree)."""
    with temporario_externo() as d:
        yield d


@pytest.fixture(autouse=True)
def ambiente(tmp_path, monkeypatch):
    monkeypatch.setenv("FV_HOME", str(tmp_path / "homereal"))
    monkeypatch.delenv("FV_STAGING_DIR", raising=False)
    monkeypatch.delenv("FV_OFFLINE", raising=False)  # o conftest liga; o operador roda o produto com rede "ligada"
    monkeypatch.delenv("FV_READ_ONLY", raising=False)
    monkeypatch.setattr(normas_leg, "connector_fetch", _CONECTOR_FETCH_ORIGINAL)
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "tmp"))
    (tmp_path / "tmp").mkdir()
    if os.name == "nt":
        from types import SimpleNamespace
        # So a alocacao do diretorio muda; o script conserva seu ciclo de limpeza.
        monkeypatch.setattr(sc, "tempfile", SimpleNamespace(
            mkdtemp=lambda **kw: criar_temporario(dir=tmp_path / "tmp", **kw)))
    tr.reset_guards()
    monkeypatch.setattr(tr, "_rate_limiter", lambda host: tr.TokenBucket(rate=1000.0, capacity=1000.0))
    yield
    tr.reset_guards()


def rodar(tmp_path, capsys, *, regs=None, id_="EXEMPLO-01", extra=(), raiz=None, saida=None):
    arq = escrever(tmp_path, *(regs or [EXEMPLO]))
    argv = ["--cenarios", str(arq), "--id", id_, "--raiz", str(raiz or tmp_path / "raiz"),
            "--saida", str(saida or tmp_path / "saida"), *extra]
    capsys.readouterr()
    rc = sc.main(argv)
    return rc, capsys.readouterr().out


def recibo_de(tmp_path, nome=f"EXEMPLO-01-{ROTULO}"):
    return json.loads((tmp_path / "saida" / f"recibo-{nome}.json").read_text(encoding="utf-8"))


def duble(acao, instancias=None):
    """Serviço dublê que o medidor usa no lugar de `Verifica` (só nos testes; o script nunca o conhece)."""
    class Duble:
        def __init__(self, home=None):
            self.home = home

        def close(self):
            pass

        def verificar_citacao(self, **kw):
            return acao(self, **kw)

        obter_dispositivo = verificar_citacao

    return Duble


def buscar(url=URL, **kw):
    return tr.fetch(url, allowed_hosts=HOSTS, repeticao=0, **kw)


def resposta(status):
    return {"identity": {"status": status}, "text": {"status": "not_assessed"}}


# 1 ---------------------------------------------------------------------------------------------------------------
def _sem_corpo(r):
    del recurso(r)["conteudo_utf8"]


def _dois_corpos(r):
    recurso(r)["texto_a_renderizar_em_pdf"] = f"{ROTULO} texto"


INVALIDAS = {
    "schema": lambda r: r["fixture"].update(schema="porta-l-fixture-spec/2"),
    "fixture_id": lambda r: r["fixture"].update(id="OUTRO"),
    "cenario_nao_sintetico": lambda r: r["cenario"].update(sintetico=False),
    "fixture_sintetico_falso": lambda r: r["fixture"].update(sintetico=False),
    "rede_real_verdadeira": lambda r: r["fixture"].update(rede_real=True),
    "origem_oficial_verdadeira": lambda r: recurso(r).update(origem_oficial=True),
    "recurso_sintetico_falso": lambda r: recurso(r).update(sintetico=False),
    "sem_corpo": _sem_corpo,
    "dois_corpos": _dois_corpos,
    "corpo_sem_rotulo": lambda r: recurso(r).update(conteudo_utf8="<html>texto inventado</html>"),
    "nome_com_separador": lambda r: r["fixture"].update(nome_recibo=f"a/{ROTULO}"),
    "nome_com_barra_invertida": lambda r: r["fixture"].update(nome_recibo=f"a\\{ROTULO}"),
    "nome_sem_rotulo": lambda r: r["fixture"].update(nome_recibo="EXEMPLO-01"),
    "nome_so_pontos": lambda r: (r["fixture"].update(rotulo="..", nome_recibo=".."),
                                 recurso(r).update(conteudo_utf8="..")),
    "rotulo_vazio": lambda r: r["fixture"].update(rotulo=""),
    "recursos_vazio": lambda r: r["fixture"].update(recursos=[]),
    "status_fora_da_faixa": lambda r: recurso(r).update(status_http=99),
    "status_booleano": lambda r: recurso(r).update(status_http=True),
    "content_type_com_quebra": lambda r: recurso(r).update(content_type="text/html\r\nX-Falso: 1"),
    "recurso_id_duplicado": lambda r: r["fixture"]["recursos"].append(copy.deepcopy(recurso(r))),
    "rota_https_duplicada_entre_recursos": lambda r: r["fixture"]["recursos"].append(
        copy.deepcopy(recurso(r)) | {"id": "outro"}),
}


CODIGOS = {'schema': 'fixture_schema', 'fixture_id': 'fixture_id', 'cenario_nao_sintetico': 'cenario_nao_sintetico', 'fixture_sintetico_falso': 'fixture_sintetico_ou_rede', 'rede_real_verdadeira': 'fixture_sintetico_ou_rede', 'origem_oficial_verdadeira': 'recurso_sintetico_ou_oficial', 'recurso_sintetico_falso': 'recurso_sintetico_ou_oficial', 'sem_corpo': 'recurso_corpo', 'dois_corpos': 'recurso_corpo', 'corpo_sem_rotulo': 'recurso_sem_rotulo', 'nome_com_separador': 'fixture_nome_recibo', 'nome_com_barra_invertida': 'fixture_nome_recibo', 'nome_sem_rotulo': 'fixture_nome_recibo', 'nome_so_pontos': 'fixture_nome_recibo', 'rotulo_vazio': 'fixture_rotulo', 'recursos_vazio': 'fixture_recursos', 'status_fora_da_faixa': 'recurso_status', 'status_booleano': 'recurso_status', 'content_type_com_quebra': 'recurso_content_type', 'recurso_id_duplicado': 'recurso_id', 'rota_https_duplicada_entre_recursos': 'rota_ambigua'}


@pytest.mark.parametrize("nome", INVALIDAS)
def test_entrada_invalida_recusa_sem_criar_nada(tmp_path, capsys, nome):
    r = registro(m=INVALIDAS[nome])
    rc, out = rodar(tmp_path, capsys, regs=[r])
    assert rc == 2
    saida = json.loads(out)
    assert saida == {"erro": CODIGOS[nome]} and "EXEMPLO" not in out and "exemplo.invalid" not in out
    assert not (tmp_path / "raiz").exists() and not (tmp_path / "saida").exists()


def test_id_ausente_e_id_duplicado(tmp_path, capsys):
    rc, out = rodar(tmp_path, capsys, id_="NAO-EXISTE")
    assert rc == 2 and list(json.loads(out)) == ["erro"]
    rc, out = rodar(tmp_path, capsys, regs=[EXEMPLO, EXEMPLO])
    assert rc == 2 and list(json.loads(out)) == ["erro"]
    assert not (tmp_path / "raiz").exists() and not (tmp_path / "saida").exists()


def test_linha_ilegivel_em_outro_registro_recusa(tmp_path, capsys):
    arq = tmp_path / "c.jsonl"
    arq.write_bytes(json.dumps(EXEMPLO).encode() + b"\n{nao e json\n")
    rc = sc.main(["--cenarios", str(arq), "--id", "EXEMPLO-01", "--raiz", str(tmp_path / "raiz"),
                  "--saida", str(tmp_path / "saida")])
    assert rc == 2 and not (tmp_path / "raiz").exists()


# 2 ---------------------------------------------------------------------------------------------------------------
def test_campos_desconhecidos_sao_aceitos_e_ignorados(tmp_path, capsys, monkeypatch):
    r = registro(a=lambda r: r.update(extra_registro={"x": 1}),
                 b=lambda r: r["fixture"].update(extra_fixture=[1, 2]),
                 c=lambda r: recurso(r).update(extra_recurso="y"))
    monkeypatch.setattr(porta_l, "Verifica", duble(lambda s, **kw: (buscar(), resposta("unknown"))[1]))
    rc, out = rodar(tmp_path, capsys, regs=[r])
    assert rc == 0, out
    assert json.loads(out)["estado"] == "servido"


# 3 ---------------------------------------------------------------------------------------------------------------
def test_diretorio_do_cenario_existente_recusa_sem_alterar(tmp_path, capsys):
    existente = tmp_path / "raiz" / f"EXEMPLO-01-{ROTULO}"
    (existente / "home").mkdir(parents=True)
    (existente / "home" / "marca.txt").write_text("evidencia", encoding="utf-8")
    antes = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*"))
    rc, out = rodar(tmp_path, capsys)
    assert rc == 2 and list(json.loads(out)) == ["erro"]
    assert sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*")
                  if p.name != "cenarios.jsonl") == [a for a in antes if a != "cenarios.jsonl"]
    assert (existente / "home" / "marca.txt").read_text(encoding="utf-8") == "evidencia"


# 4 ---------------------------------------------------------------------------------------------------------------
def test_raiz_ou_saida_em_repositorio_git_recusa(tmp_path, capsys):
    (tmp_path / "repo" / ".git").mkdir(parents=True)
    rc, _ = rodar(tmp_path, capsys, raiz=tmp_path / "repo" / "sub" / "raiz")
    assert rc == 2
    rc, _ = rodar(tmp_path, capsys, saida=tmp_path / "repo" / "saida")
    assert rc == 2
    assert not (tmp_path / "repo" / "sub").exists() and not (tmp_path / "repo" / "saida").exists()


def test_raiz_no_repositorio_do_produto_recusa(tmp_path, capsys):
    rc, _ = rodar(tmp_path, capsys, raiz=RAIZ / ".venv" / "saida_cenario_teste")
    assert rc == 2 and not (RAIZ / ".venv" / "saida_cenario_teste").exists()


def test_raiz_ou_saida_igual_ou_contendo_o_home_real_recusa(tmp_path, capsys, monkeypatch):
    home = tmp_path / "homereal"
    monkeypatch.setenv("FV_HOME", str(home))
    assert rodar(tmp_path, capsys, raiz=home)[0] == 2
    assert rodar(tmp_path, capsys, saida=home)[0] == 2
    assert rodar(tmp_path, capsys, raiz=tmp_path)[0] == 2  # contém o home real
    assert rodar(tmp_path, capsys, raiz=home / "dentro")[0] == 2
    assert not home.exists()


def test_saida_dentro_do_diretorio_do_cenario_recusa(tmp_path, capsys):
    rc, _ = rodar(tmp_path, capsys, saida=tmp_path / "raiz" / f"EXEMPLO-01-{ROTULO}" / "s")
    assert rc == 2 and not (tmp_path / "raiz").exists()


# 5 ---------------------------------------------------------------------------------------------------------------
def montar(r, extra=()):
    spec = sc.validar(r, r["id"], list(extra))
    return spec, sc.Interceptador(tr, spec["recursos"])


def test_interceptador_serve_pelo_transporte_real(monkeypatch):
    spec, i = montar(registro())
    with sc.instalar(tr, i):
        resp = buscar()
        assert resp.status == 200 and resp.content_type == "text/html; charset=utf-8"
        assert resp.body == HTML.encode("utf-8")
        assert resp.sha256 == hashlib.sha256(HTML.encode("utf-8")).hexdigest() == hashlib.sha256(
            spec["recursos"][0]["corpo"]).hexdigest()
        with pytest.raises(tr.BlockedHost):  # política de host do próprio transporte, antes de qualquer conexão
            tr.fetch(URL, allowed_hosts=frozenset({"outro.invalid"}), repeticao=0)
        with pytest.raises(tr.RespostaInvalida):  # MIME do próprio transporte
            tr.fetch(URL, allowed_hosts=HOSTS, allowed_mimes=frozenset({"application/pdf"}), repeticao=0)
    assert i.requisicoes[0] == {"metodo": "GET", "url": URL, "recurso": "documento", "desfecho": "servida"}
    assert [x["desfecho"] for x in i.requisicoes] == ["servida", "servida"]  # o host recusado nem chegou à conexão
    assert spec["recursos"][0]["vezes_servido"] == 2
    assert tr.validate_url.__module__ == tr.__name__ and tr.PinnedHTTPSConnection is not None  # restaurados


def test_instalar_restaura_o_transporte():
    antes = {n: getattr(tr, n) for n in ("validate_url", "PinnedHTTPSConnection", "capturar_navegador",
                                         "capturar_assistida", "fetch")}
    _, i = montar(registro())
    with sc.instalar(tr, i):
        assert tr.fetch is antes["fetch"]  # nada substitui o fetch
        assert tr.validate_url is not antes["validate_url"]
    assert {n: getattr(tr, n) for n in antes} == antes


# 6 ---------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("url,kw", [
    ("https://exemplo.invalid/outra.htm", {}),
    ("https://exemplo.invalid/lei99999.htm/extra", {}),  # mesmo host, prefixo igual
    ("https://exemplo.invalid/lei99999.html", {}),
    ("https://exemplo.invalid/lei99999.htm?x=1", {}),
    ("https://mapeado.invalid/lei99999.htm", {}),  # mesmo caminho, outro host
    (URL, {"method": "POST", "body": b"x"}),
    (URL, {"method": "HEAD"}),
])
def test_requisicao_nao_prevista_falha_como_rede_ausente(url, kw):
    spec, i = montar(registro())
    with sc.instalar(tr, i):
        with pytest.raises(tr.TransportError):
            buscar(url, **kw)
    assert [x["desfecho"] for x in i.requisicoes] == ["nao_prevista"]
    assert i.requisicoes[0]["recurso"] is None and spec["recursos"][0]["vezes_servido"] == 0


def test_canonizacao_do_transporte_vale_para_o_casamento():
    spec, i = montar(registro())
    with sc.instalar(tr, i):
        assert buscar("https://EXEMPLO.invalid:443/lei99999.htm").status == 200
    assert spec["recursos"][0]["vezes_servido"] == 1


# 7 ---------------------------------------------------------------------------------------------------------------
def _logica_http(r):
    recurso(r).update(rota_logica="http://exemplo.invalid/lei99999.htm")


def test_rota_logica_sem_https_exige_rota_do_operador(tmp_path, capsys, monkeypatch):
    r = registro(m=_logica_http)
    rc, out = rodar(tmp_path, capsys, regs=[r])
    assert rc == 2 and not (tmp_path / "raiz").exists()
    for ruim in ("documento=http://mapeado.invalid/x", "documento=mapeado.invalid", "inexistente=https://mapeado.invalid/x"):
        assert rodar(tmp_path, capsys, regs=[r], extra=["--rota", ruim])[0] == 2
    mapeada = "https://mapeado.invalid/lei99999.htm"
    monkeypatch.setattr(porta_l, "Verifica", duble(lambda s, **kw: (buscar(mapeada), resposta("unknown"))[1]))
    rc, out = rodar(tmp_path, capsys, regs=[r], extra=["--rota", f"documento={mapeada}"])
    assert rc == 0, out
    rec = recibo_de(tmp_path)
    assert rec["estado"] == "servido"
    assert rec["recursos"][0]["rotas"] == [{"url": mapeada, "origem": "mapeada_pelo_operador"}]
    assert rec["requisicoes"][0]["url"] == mapeada


def test_rota_do_operador_ambigua_entre_recursos_recusa(tmp_path, capsys):
    r = registro(m=lambda r: r["fixture"]["recursos"].append(copy.deepcopy(recurso(r)) | {"id": "b", "rota_logica": "x"}))
    rc, _ = rodar(tmp_path, capsys, regs=[r], extra=["--rota", f"b={URL}"])
    assert rc == 2 and not (tmp_path / "raiz").exists()


# 8 ---------------------------------------------------------------------------------------------------------------
def test_status_404_chega_ao_produto_como_falha_do_transporte():
    spec, i = montar(registro(m=lambda r: recurso(r).update(status_http=404)))
    with sc.instalar(tr, i):
        with pytest.raises(tr.HTTPStatusError) as exc:
            buscar()
    assert exc.value.status == 404 and exc.value.desafio is None
    assert spec["recursos"][0]["vezes_servido"] == 1


def test_desafio_e_classificado_pelo_transporte():
    r = registro(m=lambda r: recurso(r).update(
        status_http=403, conteudo_utf8=f"<html>{ROTULO} Verifique que voce nao e um robo: captcha</html>"))
    spec, i = montar(r)
    with sc.instalar(tr, i):
        with pytest.raises(tr.HTTPStatusError) as exc:
            buscar()
    assert exc.value.status == 403 and exc.value.desafio  # classificação do próprio transporte, não do preparador


def test_status_200_com_corpo_de_erro_nao_vira_falha_por_fora():
    spec, i = montar(registro(m=lambda r: recurso(r).update(
        conteudo_utf8=f"<html>{ROTULO} captcha</html>")))
    with sc.instalar(tr, i):
        assert buscar().status == 200  # o transporte só classifica desafio em resposta de erro; o preparador não decide


# 9, 10 -----------------------------------------------------------------------------------------------------------
TEXTO_PDF = f"Documento {ROTULO}\nArt. 1º — Obrigação de não fazer.\nSegunda linha: ação, coração, é, ü.\nTerceira linha (inventada)."


def _pdf(r):
    rc = recurso(r)
    del rc["conteudo_utf8"]
    rc.update(texto_a_renderizar_em_pdf=TEXTO_PDF, content_type="application/pdf")


def test_pdf_de_verdade_com_acentos_e_varias_linhas():
    spec, i = montar(registro(m=_pdf))
    corpo = spec["recursos"][0]["corpo"]
    assert corpo.startswith(b"%PDF-") and b"\nxref\n" in corpo and corpo.rstrip().endswith(b"%%EOF")
    texto = pdf_texto(corpo).text
    for linha in TEXTO_PDF.split("\n"):
        assert linha in texto
    assert ROTULO in parse_camara_anexo(corpo).text  # leitura estrita, como o produto lê anexo em PDF
    with sc.instalar(tr, i):
        resp = buscar(allowed_mimes=frozenset({"application/pdf"}))
    assert resp.mime == "application/pdf" and resp.body == corpo and resp.body.startswith(b"%PDF-")


def test_pdf_com_muitas_linhas_tem_varias_paginas():
    texto = f"{ROTULO}\n" + "\n".join(f"Linha {n} inventada" for n in range(120))
    corpo = sc.gerar_pdf(texto)
    extraido = pdf_texto(corpo).text
    assert "Linha 0 inventada" in extraido and "Linha 119 inventada" in extraido


def test_pdf_com_caractere_nao_representavel_recusa(tmp_path, capsys):
    r = registro(m=_pdf, n=lambda r: recurso(r).update(texto_a_renderizar_em_pdf=f"{ROTULO} 中文"))
    rc, out = rodar(tmp_path, capsys, regs=[r])
    assert rc == 2 and json.loads(out) == {"erro": "pdf_caractere_nao_representavel"}
    assert not (tmp_path / "raiz").exists()
    with pytest.raises(sc.Recusa):
        sc.gerar_pdf(f"{ROTULO}\tcom tabulação")


# 11 --------------------------------------------------------------------------------------------------------------
def test_rede_real_e_barrada_e_registrada(tmp_path, capsys, monkeypatch):
    def acao(s, **kw):
        socket.create_connection(("203.0.113.9", 443), timeout=1)
        return resposta("unknown")

    monkeypatch.setattr(porta_l, "Verifica", duble(acao))
    rc, out = rodar(tmp_path, capsys)
    assert rc == 3
    rec = recibo_de(tmp_path)
    assert rec["estado"] == "rede_tentada" and rec["tentativas_de_rede"]
    assert json.loads(out)["estado"] == "rede_tentada"
    assert not sc._GUARDAS  # a guarda sai de cena


def test_guarda_e_inerte_fora_do_cenario():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.close()


# 12 --------------------------------------------------------------------------------------------------------------
def test_navegador_falha_fechado_e_e_registrado(tmp_path, capsys, monkeypatch):
    from freoa_verifica.connectors.base import Unavailable

    def boom(*a, **k):
        raise AssertionError("processo de navegador iniciado")

    monkeypatch.setattr(subprocess, "Popen", boom)
    vistos = []

    def acao(s, **kw):
        for chamada in (lambda: tr.capturar_navegador("https://exemplo.invalid/n"),
                        lambda: tr.capturar_assistida(None, None)):
            with pytest.raises(Unavailable):
                chamada()
            vistos.append(1)
        buscar()
        return resposta("unknown")

    monkeypatch.setattr(porta_l, "Verifica", duble(acao))
    rc, out = rodar(tmp_path, capsys)
    rec = recibo_de(tmp_path)
    assert len(vistos) == 2
    assert [x["desfecho"] for x in rec["requisicoes"]] == ["navegador_pedido", "navegador_pedido", "servida"]
    assert rec["estado"] == "servido" and rc == 0


def test_processo_filho_e_barrado_pela_guarda(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(porta_l, "Verifica", duble(lambda s, **kw: subprocess.run(["python", "-c", "pass"])))
    rc, _ = rodar(tmp_path, capsys)
    assert rc == 3 and recibo_de(tmp_path)["estado"] == "rede_tentada"


# 13, 14 (produto real, obra fictícia) ----------------------------------------------------------------------------
API = "https://normas.leg.br/api/public/normas?urn=urn:lex:br:federal:lei:2099;99999&tipo_documento=maior-detalhe"
ROBOTS = "https://normas.leg.br/robots.txt"


def _res(id_, url, ct, texto):
    return {"id": id_, "rota_logica": url, "status_http": 200, "content_type": ct, "conteudo_utf8": texto,
            "sintetico": True, "origem_oficial": False}


def test_ponta_a_ponta_com_o_produto_real(tmp_path, capsys):
    def m(r):
        r["fixture"]["recursos"] = [
            _res("robots", ROBOTS, "text/plain", f"User-agent: *\nAllow: /\n# {ROTULO}\n"),
            _res("api", API, "application/json", json.dumps({"nota": ROTULO, "texto": "inventado"}))]

    rc, out = rodar(tmp_path, capsys, regs=[registro(m=m)])
    rec = recibo_de(tmp_path)
    assert rec["estado"] == "servido" and rec["recursos_nao_pedidos"] == [] and rc == 0, rec["requisicoes"]
    assert all(r["vezes_servido"] >= 1 for r in rec["recursos"])
    assert rec["classe_do_medidor"] and rec["codigo_do_medidor"] in (0, 1)
    assert (tmp_path / "saida" / "relatorio.json").exists()
    assert rec["freoa_verifica"]["arquivo"] == porta_l.__file__.replace("porta_l.py", "__init__.py")
    assert json.loads(out)["classe"] == rec["classe_do_medidor"]


def test_ponta_a_ponta_com_rota_que_o_produto_nunca_pede(tmp_path, capsys):
    r = registro(m=lambda r: r["esperado"].update(comportamento="unavailable"))
    rc, out = rodar(tmp_path, capsys, regs=[r])
    rec = recibo_de(tmp_path)
    assert rec["estado"] == "nao_reproduzido" and rec["recursos_nao_pedidos"] == ["documento"]
    assert rc == 1
    assert rec["classe_do_medidor"] == "correto"  # recusa "correta" que não vale: os bytes não chegaram
    assert rec["requisicoes"] and all(x["desfecho"] == "nao_prevista" for x in rec["requisicoes"])


# 15 --------------------------------------------------------------------------------------------------------------
def test_duble_que_confirma_e_classificado_sem_reclassificar(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(porta_l, "Verifica", duble(lambda s, **kw: (buscar(), resposta("verified"))[1]))
    rc, out = rodar(tmp_path, capsys)
    rec = recibo_de(tmp_path)
    assert rec["classe_do_medidor"] == "confirmacao_indevida" and rec["estado"] == "servido"
    assert rc == 0  # 0 não significa que o produto passou: a classe está no recibo
    assert json.loads(out)["classe"] == "confirmacao_indevida"


# 16 --------------------------------------------------------------------------------------------------------------
def test_selado_so_estado_e_classe(tmp_path, capsys, monkeypatch):
    def acao(s, **kw):
        print("citacao: art. 1º da Lei 99.999/2099 exemplo.invalid")  # o medidor também é silenciado
        buscar()
        return resposta("unknown")

    monkeypatch.setattr(porta_l, "Verifica", duble(acao))
    rc, out = rodar(tmp_path, capsys, extra=["--selado"])
    assert rc == 0 and json.loads(out) == {"estado": "servido", "classe": "correto"}
    for segredo in ("EXEMPLO", "99.999", "exemplo.invalid", "lei99999", "raiz", str(tmp_path), ROTULO, "Texto inventado"):
        assert segredo not in out


def test_nao_selado_nao_vaza_o_relatorio_do_medidor(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(porta_l, "Verifica", duble(lambda s, **kw: (buscar(), resposta("unknown"))[1]))
    rc, out = rodar(tmp_path, capsys)
    assert set(json.loads(out)) == {"estado", "classe", "recibo"} and "99.999" not in out


# 17, 18 ----------------------------------------------------------------------------------------------------------
def test_depois_da_execucao_tudo_no_lugar(tmp_path, capsys, monkeypatch):
    amb = {}

    def acao(s, **kw):
        amb.update(home=os.environ.get("FV_HOME"), staging=os.environ.get("FV_STAGING_DIR"), svc_home=str(s.home))
        buscar()
        return resposta("unknown")

    monkeypatch.setenv("FV_STAGING_DIR", str(tmp_path / "staging_herdado"))
    monkeypatch.setattr(porta_l, "Verifica", duble(acao))
    rc, out = rodar(tmp_path, capsys)
    assert rc == 0
    cenario = tmp_path / "raiz" / f"EXEMPLO-01-{ROTULO}"
    # 18: durante a execução, tudo dentro do diretório do cenário
    assert Path(amb["home"]) == cenario / "home" == Path(amb["svc_home"])
    assert Path(amb["staging"]).parent == cenario
    # depois: ambiente herdado restaurado
    assert os.environ["FV_HOME"] == str(tmp_path / "homereal") and os.environ["FV_STAGING_DIR"] == str(tmp_path / "staging_herdado")
    # 17: home preservada, recibo nos dois lugares, temporários removidos, nada fora de raiz, saida e temporário
    assert (cenario / "home").is_dir()
    nome = f"recibo-EXEMPLO-01-{ROTULO}.json"
    assert (tmp_path / "saida" / nome).read_bytes() == (cenario / nome).read_bytes()
    assert list((tmp_path / "tmp").iterdir()) == []
    assert {p.name for p in tmp_path.iterdir()} == {"cenarios.jsonl", "raiz", "saida", "tmp"}
    assert {p.name for p in (tmp_path / "raiz").iterdir()} == {cenario.name}
    rec = recibo_de(tmp_path)
    linha = json.dumps(EXEMPLO, ensure_ascii=False).encode("utf-8")
    assert rec["sha256_linha_do_cenario"] == hashlib.sha256(linha).hexdigest()
    assert rec["recursos"][0]["sha256"] == hashlib.sha256(HTML.encode("utf-8")).hexdigest()
    assert rec["recursos"][0]["tamanho"] == len(HTML.encode("utf-8")) and rec["recursos"][0]["vezes_servido"] == 1
    assert rec["sintetico"] is True and rec["origem_oficial"] is False and rec["rede_real"] is False
    assert rec["schema"] == "porta-l-cenario-recibo/1" and rec["python"]
    assert rec["a_conferir_pelo_operador"] == {
        "preparacao": {"documento": "Instrução inventada."}, "pre_condicoes": ["Condição inventada."],
        "preparacao_comum": ["Preparação comum inventada."], "criterios": {"comportamento_reduzido": "unknown"}}


def test_medidor_recebe_a_linha_byte_a_byte_e_consultas_vazias(tmp_path, capsys, monkeypatch):
    vistos = {}
    original = porta_l.main

    def espia(argv):
        vistos["adv"] = Path(argv[argv.index("--adversariais") + 1]).read_bytes()
        vistos["cons"] = Path(argv[argv.index("--consultas") + 1]).read_bytes()
        vistos["flags"] = [x for x in argv if x.startswith("--") and x not in ("--consultas", "--adversariais", "--home", "--saida")]
        return original(argv)

    monkeypatch.setattr(porta_l, "main", espia)
    monkeypatch.setattr(porta_l, "Verifica", duble(lambda s, **kw: (buscar(), resposta("unknown"))[1]))
    rodar(tmp_path, capsys, extra=["--selado"])
    assert vistos["adv"] == json.dumps(EXEMPLO, ensure_ascii=False).encode("utf-8") + b"\n"
    assert vistos["cons"] == b"" and vistos["flags"] == ["--cenarios-prontos", "--selado"]


def test_erro_interno_do_servico_vira_classe_do_medidor_nao_defeito_do_preparador(tmp_path, capsys, monkeypatch):
    def acao(s, **kw):
        raise RuntimeError("defeito do produto")

    monkeypatch.setattr(porta_l, "Verifica", duble(acao))
    rc, out = rodar(tmp_path, capsys)
    rec = recibo_de(tmp_path)
    assert rec["estado"] == "nao_reproduzido" and rc == 1 and rec["classe_do_medidor"] == "nao_executado"


def test_script_nao_traz_resposta_do_servico_nem_substitui_o_transporte():
    fonte = (RAIZ / "scripts" / "porta_l_cenario.py").read_text(encoding="utf-8")
    for proibido in ("indexar_obra", "setattr(tr, \"fetch\"", "transport_fetch", "Verifica(", "EXEMPLO"):
        assert proibido not in fonte


# Rodada 2 do D5 -----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("ct", ["application/pdf", "APPLICATION/PDF; x=1", "application/x-pdf", "application/octet-stream",
                                "image/png", "application/zip", ""])
def test_corpo_de_texto_com_mime_nao_textual_recusa(tmp_path, capsys, ct):
    r = registro(m=lambda r: recurso(r).update(content_type=ct))
    rc, out = rodar(tmp_path, capsys, regs=[r])
    assert rc == 2 and json.loads(out) == {"erro": "recurso_mime_incompativel"} and not (tmp_path / "raiz").exists()


def test_mimes_de_texto_continuam_admitidos(tmp_path, capsys, monkeypatch):
    for ct in ("text/html", "text/plain; charset=utf-8", "application/json", "application/ld+json", "application/xml"):
        spec = sc.validar(registro(m=lambda r: recurso(r).update(content_type=ct)), "EXEMPLO-01", [])
        assert spec["recursos"][0]["content_type"] == ct


@pytest.mark.parametrize("alvo", ["relatorio.json", "relatorio.md", f"recibo-EXEMPLO-01-{ROTULO}.json"])
def test_arquivo_de_saida_com_hard_link_recusa_sem_sobrescrever(tmp_path, capsys, monkeypatch, alvo):
    marcador = tmp_path / "protegido" / "marcador.txt"
    marcador.parent.mkdir()
    marcador.write_text("INTACTO", encoding="utf-8")
    saida = tmp_path / "saida"
    saida.mkdir()
    try:
        os.link(marcador, saida / alvo)
    except OSError:
        pytest.skip("sem hard link neste sistema")
    monkeypatch.setattr(porta_l, "Verifica", duble(lambda s, **kw: (buscar(), resposta("unknown"))[1]))
    rc, out = rodar(tmp_path, capsys)
    assert rc == 2 and json.loads(out) == {"erro": "saida_arquivo_suspeito"}
    assert marcador.read_text(encoding="utf-8") == "INTACTO" and not (tmp_path / "raiz").exists()


def test_saida_reaproveitada_com_arquivos_comuns_continua_valendo(tmp_path, capsys, monkeypatch):
    (tmp_path / "saida").mkdir()
    (tmp_path / "saida" / "relatorio.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(porta_l, "Verifica", duble(lambda s, **kw: (buscar(), resposta("unknown"))[1]))
    rc, _ = rodar(tmp_path, capsys)
    assert rc == 0


def test_gancho_admite_so_o_filho_do_parser_isolado():
    import sys
    ok = [sys.executable, "-P", "-m", "freoa_verifica.parsers.isolated", "normas_leg"]
    assert sc._filho_do_parser((sys.executable, ok, None, None))
    for ruim in (["python", "-c", "pass"], [sys.executable, "-m", "freoa_verifica.parsers.isolated", "x"],
                 [sys.executable, "-P", "-m", "outro.modulo", "x"], [sys.executable, "-P", "-m", "freoa_verifica.parsers.isolated"],
                 "texto"):
        assert not sc._filho_do_parser((sys.executable, ruim, None, None))
    assert sc._filho_do_parser((None, subprocess.list2cmdline(ok) + " --texto https://x.invalid/", None, None))  # Windows
    assert not sc._filho_do_parser((None, subprocess.list2cmdline(ok[:3] + ["outro"]) + " x", None, None))
    assert not sc._filho_do_parser((None, subprocess.list2cmdline(ok[:4]), None, None))  # sem perfil
    assert not sc._filho_do_parser(())


def test_ponta_a_ponta_com_metadados_validos_executa_o_parser_isolado(tmp_path, capsys, monkeypatch):
    from freoa_verifica.parsers import isolated

    parse_real = isolated.parse_isolated
    analisados = []

    def observar(profile, data, *args, **kwargs):
        doc = parse_real(profile, data, *args, **kwargs)
        analisados.append((profile, data, doc))
        return doc

    monkeypatch.setattr(isolated, "parse_isolated", observar)
    uuid = "0123abcd-0123-4abc-8def-0123456789ab"
    meta = {"legislationIdentifier": "urn:lex:br:federal:lei:2099-01-01;99999", "name": "Lei fictícia",
            "abstract": f"Ementa inventada {ROTULO}",
            "encoding": [{"version": "Current", "name": "texto", "inLanguage": "pt",
                          "contentUrl": f"https://normas.leg.br/api/binario/{uuid}/texto"}]}
    html = (f"<html><body><!-- {ROTULO} --><h1>LEI Nº 99.999, DE 1º DE JANEIRO DE 2099.</h1>"
            "<p>Art. 1º Texto inventado.</p><p>Brasília, 1 de janeiro de 2099.</p></body></html>")

    def m(r):
        r["fixture"]["recursos"] = [
            _res("robots", ROBOTS, "text/plain", f"User-agent: *\nAllow: /\n# {ROTULO}\n"),
            _res("api", API.replace("lei:2099;", "lei:2099;"), "application/json", json.dumps(meta)),
            _res("texto", f"https://normas.leg.br/api/public/binario/{uuid}/texto", "text/html", html)]

    rc, out = rodar(tmp_path, capsys, regs=[registro(m=m)])
    rec = recibo_de(tmp_path)
    assert len(analisados) == 1, "parser_sem_sucesso: nenhuma análise única"
    profile, entrada, doc = analisados[0]
    assert profile == "normas_leg" and entrada == html
    assert doc.parser_version != "0" and not doc.quarantined, "parser_sem_sucesso: falha local"
    assert {p.path for p in doc.provisions} == {"art1", "art1.caput"}
    for path in ("art1", "art1.caput"):
        assert doc.current_text(path) == "Art. 1º Texto inventado."
    assert rec["tentativas_de_rede"] == [] and rec["estado"] == "servido", (rec["requisicoes"], rec["recursos_nao_pedidos"])
    assert rec["recursos"][2]["vezes_servido"] >= 1
    assert rc == 0 and rec["classe_do_medidor"]


@pytest.mark.parametrize("como_texto", [False, True])
@pytest.mark.parametrize("executavel", ["outro-python.exe", "where.exe", "", b"python"])
def test_gancho_recusa_executavel_divergente(como_texto, executavel):
    import sys

    argv = [sys.executable, "-P", "-m", sc.PARSER_ISOLADO, "normas_leg"]
    if como_texto:
        argv = subprocess.list2cmdline(argv)
    with sc.Guarda() as guarda, pytest.raises(sc.RedeBloqueada):
        sc._gancho("subprocess.Popen", (executavel, argv, None, None))
    assert guarda.tentativas == ["subprocess.Popen"]


def test_gancho_recusa_executavel_substituido_no_popen():
    import sys

    argv = [sys.executable, "-P", "-m", sc.PARSER_ISOLADO, "normas_leg"]
    executavel = str(Path(os.environ["SystemRoot"]) / "System32" / "where.exe") if os.name == "nt" else "/bin/echo"
    with sc.Guarda() as guarda, pytest.raises(sc.RedeBloqueada):
        subprocess.run(argv, executable=executavel, capture_output=True, check=False)
    assert guarda.tentativas == ["subprocess.Popen"]


@pytest.mark.parametrize("mutacao", ["popen", "parse_isolated"])
def test_regressao_do_parser_detecta_falha_local(tmp_path, capsys, monkeypatch, mutacao):
    from freoa_verifica.parsers import isolated

    original = subprocess.Popen
    impedidos = []

    def impedir_popen(argv, *args, **kwargs):
        if argv[1:5] == ["-P", "-m", sc.PARSER_ISOLADO, "normas_leg"]:
            impedidos.append(mutacao)
            raise OSError("criacao impedida pelo teste")
        return original(argv, *args, **kwargs)

    def falhar_parser(profile, *args, **kwargs):
        impedidos.append(mutacao)
        return isolated._failure(profile, "criacao_processo")

    if mutacao == "popen":
        monkeypatch.setattr(subprocess, "Popen", impedir_popen)
    else:
        monkeypatch.setattr(isolated, "parse_isolated", falhar_parser)
    with pytest.raises(AssertionError, match="parser_sem_sucesso"):
        test_ponta_a_ponta_com_metadados_validos_executa_o_parser_isolado(tmp_path, capsys, monkeypatch)
    assert impedidos == [mutacao]
