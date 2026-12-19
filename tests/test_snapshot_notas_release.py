"""T1–T18: corpos sintéticos gerados aqui; transporte simulado, nenhuma rede.

Regressões das três auditorias: a única isenção é o valor de body da raiz.
"""

import hashlib
import json
from dataclasses import replace
from unittest.mock import Mock
from urllib.parse import urlsplit

import pytest

from freoa_verifica import __version__, snapshot
from freoa_verifica.connectors import httputil
from freoa_verifica.connectors.base import Unavailable
from freoa_verifica.connectors.challenge import _BODY_MARKERS
from freoa_verifica.connectors.guarda import da_chamada
from freoa_verifica.transport import Response

TAG = f"v{__version__}"
API = f"https://api.github.com/repos/rickfreoa/freoa-verifica/releases/tags/{TAG}"
OUTRA_API = "https://api.github.com/repos/rickfreoa/freoa-verifica/releases/latest"
NOME = f"freoa-verifica-snapshot-20260101-{__version__}.tar.gz"
ASSET = f"https://github.com/rickfreoa/freoa-verifica/releases/download/{TAG}/{NOME}"
SHA = "a" * 64
MARCADORES = list(_BODY_MARKERS)
CABECALHOS = [
    (nome, motivo)
    for nomes, motivo in [
        (("x-amzn-waf-action", "X-Amzn-Waf-Action", "X-AMZN-WAF-ACTION"), "aws_waf"),
        (("cf-mitigated", "Cf-Mitigated", "CF-MITIGATED"), "cloudflare"),
    ]
    for nome in nomes
]


def _release(notas="notas"):
    return {
        "tag_name": TAG, "draft": False, "prerelease": False, "body": notas,
        "assets": [{"name": NOME, "digest": "sha256:" + SHA, "browser_download_url": ASSET}],
    }


def _json(obj, **kw):
    return json.dumps(obj, **kw).encode("utf-8")


def _resposta(corpo, headers=None, status=200, final=API):
    return Response(
        url=API, final_url=final, status=status, headers=headers or {}, body=corpo,
        sha256=hashlib.sha256(corpo).hexdigest(), fetched_at="2026-12-19T00:00:00Z",
        redirects=[] if final == API else [final], mime="application/json", size=len(corpo),
        content_type="application/json; charset=utf-8",
    )


def _comum(url=API, **kw):
    return httputil.connector_fetch(
        url, hosts=snapshot.GITHUB_HOSTS, path_prefixes=snapshot.GITHUB_PREFIXES,
        mimes=snapshot.GITHUB_MIMES, user_agent="identified", max_bytes=5 * 1024 * 1024,
        timeout=60.0, **kw,
    )


@pytest.fixture
def ambiente(monkeypatch):
    monkeypatch.setattr(snapshot, "_snapshots_oficiais", lambda: [
        {"arquivo": NOME, "sha256": SHA, "versao_pacote_min": __version__, "derived_version": 4},
    ])
    download = Mock(return_value=ASSET)
    monkeypatch.setattr(snapshot, "_download_release", download)

    def servir(resp):
        def buscar(url, **kw):
            if kw.get("sink") is not None:
                kw["sink"].write_bytes(resp.body)
                return replace(resp, body=b"")
            return resp

        transporte = Mock(side_effect=buscar)
        monkeypatch.setattr(httputil, "transport_fetch", transporte)
        download.reset_mock()
        return transporte, download

    return servir


def _recusa(ambiente, corpo, motivo="captcha", **kw):
    resp = _resposta(corpo, **kw)
    transporte, download = ambiente(resp)
    with pytest.raises(Unavailable) as erro:
        snapshot._download_latest_release()
    assert erro.value.reason == f"desafio_{motivo}"
    assert erro.value.categoria == "ambiental_desafio"
    assert erro.value.evidencia["sha256"] == resp.sha256
    assert erro.value.evidencia["url"] == API
    assert transporte.call_count == 1
    download.assert_not_called()


@pytest.mark.parametrize("marcador,motivo", MARCADORES)
def test_t1_notas_nao_barram_instalacao(ambiente, marcador, motivo):
    _, download = ambiente(_resposta(_json(_release(f"Notas: {marcador}."))))
    assert snapshot._download_latest_release() == ASSET
    download.assert_called_once_with(ASSET, staging_dir=None, vinculo=None)


@pytest.mark.parametrize("forma", ["indentado", "nulo", "ausente"])
def test_t2_formas_legitimas(ambiente, forma):
    doc = _release("captcha" if forma == "indentado" else None)
    if forma == "ausente":
        del doc["body"]
    ambiente(_resposta(_json(doc, indent=2)))
    assert snapshot._download_latest_release() == ASSET


@pytest.mark.parametrize("forma", [
    "html", "lixo", "truncado", "envelope", "maiusculas", "outra_tag", "sem_assets", "raiz_lista",
])
def test_t3_documento_duvidoso_nao_isenta(ambiente, forma):
    doc = _release("captcha")
    if forma == "html":
        corpo = b"<html>captcha</html>"
    elif forma == "lixo":
        corpo = _json(doc) + b"<html>captcha</html>"
    elif forma == "truncado":
        corpo = _json(doc)[:-1]
    elif forma == "envelope":
        corpo = _json({"error": {"tag_name": TAG, "assets": []}, "message": "captcha"})
    elif forma == "maiusculas":
        corpo = _json({"TAG_NAME": TAG, "ASSETS": [], "body": "captcha"})
    elif forma == "outra_tag":
        doc["tag_name"] = "v0.0.0"
        corpo = _json(doc)
    elif forma == "sem_assets":
        del doc["assets"]
        corpo = _json(doc)
    else:
        corpo = _json([doc])
    _recusa(ambiente, corpo)


@pytest.mark.parametrize("marcador,motivo", MARCADORES)
@pytest.mark.parametrize("lugar", ["valor_raiz", "chave_raiz", "objeto", "lista", "chave_aninhada"])
def test_t4_marcadores_fora_das_notas(ambiente, marcador, motivo, lugar):
    doc = _release()
    if lugar == "valor_raiz":
        doc["message"] = marcador
    elif lugar == "chave_raiz":
        doc[marcador] = "ok"
    else:
        doc["assets"][0]["extra"] = {
            "objeto": {"message": marcador}, "lista": [marcador], "chave_aninhada": {marcador: "ok"},
        }[lugar]
    _recusa(ambiente, _json(doc), motivo)


@pytest.mark.parametrize("marcador,motivo", MARCADORES)
@pytest.mark.parametrize("lugar", ["raiz", "objeto", "lista", "escape", "body_primeiro", "body_segundo"])
def test_t5_duplicata_nao_apaga_marcador(ambiente, marcador, motivo, lugar):
    prefixo = _json(_release()).decode()[:-1]
    par = f'"message":{json.dumps(marcador)},"message":"ok"'
    if lugar == "escape":
        par = par.replace('"message":"ok"', '"mess\\u0061ge":"ok"')
    if lugar in ("raiz", "escape"):
        texto = prefixo + "," + par + "}"
    elif lugar == "objeto":
        texto = prefixo + ',"extra":{' + par + "}}"
    elif lugar == "lista":
        texto = prefixo + ',"extra":[{' + par + "}]}"
    else:
        doc = _release()
        del doc["body"]
        primeiro, segundo = (marcador, "ok") if lugar == "body_primeiro" else ("ok", marcador)
        texto = _json(doc).decode()[:-1] + f',"body":{json.dumps(primeiro)},"body":{json.dumps(segundo)}}}'
    _recusa(ambiente, texto.encode(), motivo)


@pytest.mark.parametrize("marcador,motivo", MARCADORES)
@pytest.mark.parametrize("constante", ["NaN", "Infinity", "-Infinity"])
@pytest.mark.parametrize("aninhado", [False, True])
def test_t6_constantes_nao_json(ambiente, marcador, motivo, constante, aninhado):
    valor = '{"valor":[' + constante + ']}' if aninhado else constante
    corpo = _json(_release(marcador))[:-1] + b',"extra":' + valor.encode() + b"}"
    _recusa(ambiente, corpo, motivo)


@pytest.mark.parametrize("campo,valor", [
    ("assets", None), ("assets", {}), ("assets", ""), ("assets", 0), ("assets", False),
    ("body", ["captcha"]), ("body", {"texto": "captcha"}), ("body", 0), ("body", False),
    ("tag_name", None), ("tag_name", []), ("tag_name", 1),
])
def test_t7_tipos_invalidos_isolados(ambiente, monkeypatch, campo, valor):
    doc = _release("captcha")
    doc[campo] = valor
    resp = _resposta(_json(doc))
    ambiente(resp)
    detector = Mock(wraps=httputil.detect_challenge)
    monkeypatch.setattr(httputil, "detect_challenge", detector)
    if b"captcha" in resp.body:
        _recusa(ambiente, resp.body)
    else:
        assert snapshot._download_latest_release() == ASSET
    assert detector.call_args.kwargs["body"] is resp.body or detector.call_args.kwargs["body"] == resp.body


def test_t8_recursao_excessiva_nao_escapa(ambiente):
    corpo = _json(_release("captcha"))[:-1] + b',"extra":' + b"[" * 100_000 + b"0" + b"]" * 100_000 + b"}"
    _recusa(ambiente, corpo)


@pytest.mark.parametrize("lugar", ["valor", "chave", "assets", "body"])
def test_t9_surrogate_solto_nao_isenta(ambiente, lugar):
    doc = _release("captcha")
    if lugar == "body":
        doc["body"] = "captcha\ud800"
    elif lugar == "valor":
        doc["extra"] = "\ud800"
    elif lugar == "chave":
        doc["\ud800"] = "ok"
    else:
        doc["assets"][0]["extra"] = "\ud800"
    _recusa(ambiente, _json(doc))


@pytest.mark.parametrize("status", [201, 302, 403, 429, 500])
def test_t10_status_nao_200(ambiente, status):
    _recusa(ambiente, _json(_release("captcha")), status=status)


def _comparar_controle(ambiente, resp, motivo, categoria="ambiental_desafio", proxima=OUTRA_API, cache=False):
    resultados = []
    for consultar in (_comum, snapshot._download_latest_release):
        transporte, download = ambiente(resp)
        with da_chamada() as guarda:
            if cache:
                _comum(check_challenge=False)
            with pytest.raises(Unavailable) as primeiro:
                consultar()
            if categoria == "ambiental_desafio":
                with pytest.raises(Unavailable) as segundo:
                    _comum(proxima)
                assert segundo.value.reason == motivo
                assert segundo.value.categoria == categoria
            else:
                with pytest.raises(Unavailable) as segundo:
                    consultar()
                assert segundo.value.categoria == categoria
            assert primeiro.value.reason == motivo
            assert primeiro.value.categoria == categoria
            if resp.final_url != API:
                assert primeiro.value.evidencia["url_final"] == resp.final_url
            bloqueios = {host: (exc.reason, exc.categoria) for host, exc in guarda.bloqueios.items()}
            esperados = {"api.github.com", urlsplit(resp.final_url).hostname} if categoria == "ambiental_desafio" else set()
            assert set(bloqueios) == esperados
            assert transporte.call_count == guarda.requisicoes == 1
            download.assert_not_called()
            resultados.append((primeiro.value.reason, primeiro.value.categoria, bloqueios, transporte.call_count,
                               primeiro.value.evidencia))
    assert resultados[0] == resultados[1]


@pytest.mark.parametrize("nome,motivo", CABECALHOS)
def test_t11_cabecalho_prevalece(ambiente, nome, motivo):
    _comparar_controle(ambiente, _resposta(_json(_release("captcha")), {nome: "challenge"}), f"desafio_{motivo}")


@pytest.mark.parametrize("nome,motivo", CABECALHOS)
@pytest.mark.parametrize("corpo", [b"\xff\xfe\xff", b"\xff", b"\x80\x81"])
def test_t12_cabecalho_prevalece_sobre_corpo_ilegivel(ambiente, nome, motivo, corpo):
    _comparar_controle(ambiente, _resposta(corpo, {nome: "challenge"}), f"desafio_{motivo}")


def test_t13_ilegivel_sem_cabecalho(ambiente):
    _comparar_controle(ambiente, _resposta(b"\xff\xfe\xff"), "transporte_RespostaInvalida", "resposta_inesperada")


@pytest.mark.parametrize("marcador,motivo", MARCADORES)
def test_t14_corpo_bloqueia_host_como_controle(ambiente, marcador, motivo):
    doc = _release()
    doc["message"] = marcador
    _comparar_controle(ambiente, _resposta(_json(doc)), f"desafio_{motivo}")


@pytest.mark.parametrize("final", [ASSET, "https://objects.githubusercontent.com/asset", "https://release-assets.githubusercontent.com/asset"])
@pytest.mark.parametrize("origem,marcador,motivo", [
    ("corpo", marcador, motivo) for marcador, motivo in MARCADORES
] + [("cabecalho", nome, motivo) for nome, motivo in CABECALHOS])
@pytest.mark.parametrize("cache", [False, True])
def test_t15_redirecionamento_bloqueia_inicial_e_final(ambiente, final, origem, marcador, motivo, cache):
    headers = {marcador: "challenge"} if origem == "cabecalho" else {}
    doc = _release()
    if not headers:
        doc["message"] = marcador
    # Response guarda destinos em redirects; o caminho comum publica final_url
    # como evidencia.url_final, que a guarda lê junto de evidencia.saltos.
    _comparar_controle(ambiente, _resposta(_json(doc), headers, final=final), f"desafio_{motivo}", proxima=final, cache=cache)


def test_t16_cache_isento_depois_integral(ambiente):
    transporte, _ = ambiente(_resposta(_json(_release("captcha"))))
    with da_chamada() as guarda:
        assert snapshot._download_latest_release() == ASSET
        with pytest.raises(Unavailable) as erro:
            _comum()
        assert erro.value.reason == "desafio_captcha"
        assert erro.value.categoria == "ambiental_desafio"
        assert set(guarda.bloqueios) == {"api.github.com"}
        assert guarda.requisicoes == transporte.call_count == 1


@pytest.mark.parametrize("legitima", [False, True])
def test_t16_cache_sem_deteccao_depois_release(ambiente, legitima):
    corpo = _json(_release("captcha")) if legitima else b"captcha"
    transporte, _ = ambiente(_resposta(corpo))
    with da_chamada() as guarda:
        _comum(check_challenge=False)
        if legitima:
            assert snapshot._download_latest_release() == ASSET
            assert guarda.bloqueios == {}
        else:
            with pytest.raises(Unavailable) as erro:
                snapshot._download_latest_release()
            assert erro.value.reason == "desafio_captcha"
            assert erro.value.categoria == "ambiental_desafio"
            assert set(guarda.bloqueios) == {"api.github.com"}
        assert guarda.requisicoes == transporte.call_count == 1


@pytest.mark.parametrize("notas", [None, "captcha"])
def test_t17_release_duas_vezes_sem_bloqueio(ambiente, notas):
    transporte, download = ambiente(_resposta(_json(_release(notas))))
    with da_chamada() as guarda:
        assert snapshot._download_latest_release() == ASSET
        assert snapshot._download_latest_release() == ASSET
        assert guarda.requisicoes == transporte.call_count == 1
        assert guarda.bloqueios == {}
        assert download.call_count == 2


def test_t18_sink_ignora_transformacao(ambiente, tmp_path):
    transformar = Mock(side_effect=AssertionError("sink não admite transformação"))
    for extra in ({}, {"corpo_de_desafio": transformar}):
        transporte, _ = ambiente(_resposta(b"captcha"))
        sink = tmp_path / "asset"
        with pytest.raises(Unavailable) as erro:
            _comum(sink=sink, **extra)
        assert erro.value.reason == "desafio_captcha"
        assert erro.value.categoria == "ambiental_desafio"
        assert erro.value.evidencia["sha256"] == hashlib.sha256(b"captcha").hexdigest()
        assert not sink.exists()
        assert transporte.call_count == 1
    transformar.assert_not_called()


FINAIS_R2 = [API, ASSET, "https://objects.githubusercontent.com/asset",
             "https://release-assets.githubusercontent.com/asset"]
LUGARES_R2 = ["valor", "chave", "objeto", "lista", "chave_aninhada"]


def _fora_das_notas_r2(valor, lugar):
    doc = _release()
    if lugar == "valor":
        doc["extra"] = valor
    elif lugar == "chave":
        doc[valor] = "ok"
    else:
        doc["assets"][0]["extra"] = {
            "objeto": {"extra": valor}, "lista": [valor], "chave_aninhada": {valor: "ok"},
        }[lugar]
    return doc


@pytest.mark.parametrize("final", FINAIS_R2)
@pytest.mark.parametrize("cache", [False, True])
@pytest.mark.parametrize("lugar", LUGARES_R2)
@pytest.mark.parametrize("biblioteca", ["recaptcha", "hcaptcha"])
@pytest.mark.parametrize("escape", ["abre", "fecha", "ambos"])
def test_r2_escapes_nao_criam_biblioteca_lateral(ambiente, final, cache, lugar, biblioteca, escape):
    texto = json.dumps(_fora_das_notas_r2(f"<script src={biblioteca}></script>", lugar))
    if escape in ("abre", "ambos"):
        texto = texto.replace("<", r"\u003c")
    if escape in ("fecha", "ambos"):
        texto = texto.replace(">", r"\u003e")
    _comparar_controle(ambiente, _resposta(texto.encode(), final=final), "desafio_captcha",
                       proxima=OUTRA_API if final == API else final, cache=cache)


@pytest.mark.parametrize("final", FINAIS_R2)
@pytest.mark.parametrize("cache", [False, True])
@pytest.mark.parametrize("lugar", LUGARES_R2)
@pytest.mark.parametrize("marcador,motivo", MARCADORES)
@pytest.mark.parametrize("encoding,bom", [("utf-16-le", b"\xff\xfe"), ("utf-16-be", b"\xfe\xff")])
def test_r2_vista_bytes_nao_desaparece(ambiente, final, cache, lugar, marcador, motivo, encoding, bom):
    # Pares ASCII viram caracteres Unicode; nos bytes originais o marcador permanece.
    ascii_bytes = marcador.encode("ascii")
    if len(ascii_bytes) % 2:
        ascii_bytes += b" "
    doc = _fora_das_notas_r2(ascii_bytes.decode(encoding), lugar)
    corpo = bom + json.dumps(doc, ensure_ascii=False).encode(encoding)
    _comparar_controle(ambiente, _resposta(corpo, final=final), f"desafio_{motivo}",
                       proxima=OUTRA_API if final == API else final, cache=cache)


@pytest.mark.parametrize("final", FINAIS_R2)
@pytest.mark.parametrize("cache", [False, True])
@pytest.mark.parametrize("lugar", LUGARES_R2)
def test_r2_escape_nao_muda_precedencia(ambiente, final, cache, lugar):
    corpo = _json(_fora_das_notas_r2("captcha tspd", lugar)).replace(b"tspd", br"\u0074spd")
    _comparar_controle(ambiente, _resposta(corpo, final=final), "desafio_captcha",
                       proxima=OUTRA_API if final == API else final, cache=cache)


@pytest.mark.parametrize("notas", ["captcha\nnotas", 'captcha "aspas"', "captcha ação", "<script>captcha</script>"])
@pytest.mark.parametrize("indent", [None, 2])
def test_r2_notas_complexas_continuam_isentas(ambiente, notas, indent):
    ambiente(_resposta(_json(_release(notas), ensure_ascii=False, indent=indent)))
    assert snapshot._download_latest_release() == ASSET


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-16", "utf-32"])
def test_r2_codificacao_duvidosa_retem_corpo_original(ambiente, encoding):
    corpo = json.dumps(_release("captcha")).encode(encoding)
    _comparar_controle(ambiente, _resposta(corpo), "desafio_captcha")


@pytest.mark.parametrize("extra", ["ação", "<elemento>", "linha\nnova"])
def test_r2_grafia_duvidosa_fora_das_notas_retem_original(ambiente, extra):
    doc = _release("captcha")
    doc["extra"] = extra
    _comparar_controle(ambiente, _resposta(_json(doc, ensure_ascii=False)), "desafio_captcha")


@pytest.mark.parametrize("ordem", ["primeiro", "ultimo", "ausente"])
def test_r2_membros_raiz_com_espacos_e_ordens(ambiente, ordem):
    doc = _release('captcha\n"ação"')
    notas = doc.pop("body")
    if ordem == "primeiro":
        doc = {"body": notas, **doc}
    elif ordem == "ultimo":
        doc["body"] = notas
    ambiente(_resposta(b" \n\t" + _json(doc, indent=2, ensure_ascii=False) + b" \r\n"))
    assert snapshot._download_latest_release() == ASSET
