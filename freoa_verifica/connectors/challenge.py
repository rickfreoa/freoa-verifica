"""Detecção de desafios WAF/CAPTCHA em respostas de fontes oficiais."""

from __future__ import annotations

import hashlib
import re
from array import array
from bisect import bisect_left
from typing import Mapping

from freoa_verifica.connectors.base import Unavailable
from freoa_verifica.texto_resposta import normalizar_para_busca, texto_da_resposta, vista_bytes
from freoa_verifica.transport import (
    ChallengeDetected,
    EmptyBody,
    HTTPStatusError,
    RespostaInvalida,
    Timeout,
    TransportError,
)

# Tabela de assinaturas de desafio (decisão 0045). Mudar uma linha exige subir a versão,
# registrar na decisão e cobrir com teste em tests/test_categorias_indisponibilidade.py.
ASSINATURAS_VERSAO = 1

# Marcadores de corpo, comparados sobre o texto normalizado (NFKC, casefold, sem acentos; decisão 0061).
_BODY_MARKERS: tuple[tuple[str, str], ...] = (
    ("verificacao de seguranca", "f5"),
    ("tspd", "tspd"),
    ("bobcmn", "bobcmn"),
    ("cf-chl", "cloudflare"),
    ("captcha", "captcha"),
    ("recaptcha", "captcha"),
    ("hcaptcha", "captcha"),
    ("x-amzn-waf-action", "aws_waf"),
    ("awswafintegration", "aws_waf"),
)

_HEADER_MARKERS: tuple[tuple[str, str], ...] = (
    ("x-amzn-waf-action", "aws_waf"),
    ("cf-mitigated", "cloudflare"),
)


def detect_challenge(
    *,
    status: int | None = None,
    headers: Mapping[str, str] | None = None,
    body: bytes | str | None = None,
    expected_content: str | None = None,
    parcial: bool = False,
    content_type: str | None = None,
    fonte: str | None = None,
) -> ChallengeDetected | None:
    """Retorna ChallengeDetected se a resposta for desafio; senão None.

    Nunca resolve CAPTCHA — só classifica. Corpo em bytes é interpretado por `texto_da_resposta`
    (BOM/charset do Content-Type); corpo não interpretável levanta `RespostaInvalida`.
    """
    hdrs = {str(k).lower(): str(v) for k, v in (headers or {}).items()}

    for name, kind in _HEADER_MARKERS:
        if name in hdrs:
            return ChallengeDetected(kind)

    text = texto_da_resposta(body, content_type or hdrs.get("content-type"), parcial=parcial, fonte=fonte)
    if text:
        if status in (None, 200) and expected_content and re.search(expected_content, text, re.I):
            return None
        kind = _kind_from_text(text) or _kind_nos_bytes(body)
        if kind:
            return ChallengeDetected(kind)

    return None


def _kind_nos_bytes(body: bytes | str | None) -> str | None:
    """Marcador ASCII nos próprios bytes (FIX17): rótulo ou BOM UTF-16/32 não esconde "CAPTCHA" escrito em ASCII.

    Só acrescenta detecção: em codificação compatível com ASCII a vista latin-1 traz os mesmos marcadores do texto.
    """
    return _kind_from_text(vista_bytes(body)) if isinstance(body, (bytes, bytearray)) and body else None


def raise_if_challenge(
    *,
    status: int | None = None,
    headers: Mapping[str, str] | None = None,
    body: bytes | str | None = None,
) -> None:
    found = detect_challenge(status=status, headers=headers, body=body)
    if found is not None:
        raise found


def _evidencia(status, headers, body, url, content_type=None) -> dict:
    """Evidência do que foi visto: status, marcador, cabeçalho, sha256 do corpo e url."""
    hdrs = {str(k).lower() for k in (headers or {})}
    ev: dict = {}
    if status is not None:
        ev["status"] = status
    cab = next((n for n, _ in _HEADER_MARKERS if n in hdrs), None)
    if cab:
        ev["cabecalho"] = cab
    try:
        cab = {str(k).lower(): v for k, v in (headers or {}).items()}
        text = texto_da_resposta(body, content_type or cab.get("content-type"))
    except RespostaInvalida:
        text = ""
    vistas = [text] if text else []
    if isinstance(body, (bytes, bytearray)) and body:
        vistas.append(vista_bytes(body))  # mesma vista de `_kind_nos_bytes`
    for vista in vistas:
        lower = normalizar_para_busca(_sem_biblioteca_lateral(vista))
        marcador = next((m for m, _ in _BODY_MARKERS if m in lower), None)
        if marcador is None and "/tspd/" in lower:
            marcador = "/tspd/"
        if marcador:
            ev["marcador"] = marcador
            break
    raw = body.encode("utf-8") if isinstance(body, str) else body
    if raw:
        ev["sha256"] = hashlib.sha256(raw).hexdigest()
    if url:
        ev["url"] = url
    return ev


def unavailable_from_challenge(
    exc: ChallengeDetected, *, status=None, headers=None, body=None, url=None, content_type=None
) -> Unavailable:
    kind = str(exc.args[0]) if exc.args else "desconhecido"
    return Unavailable(
        f"desafio_{kind}", "ambiental_desafio", _evidencia(status, headers, body, url, content_type)
    )


def map_transport_error(exc: BaseException, url: str | None = None) -> Unavailable | None:
    """Converte erro de transporte em Unavailable classificado; None se não for de transporte."""
    if isinstance(exc, ChallengeDetected):
        return unavailable_from_challenge(exc, url=url)
    http = getattr(exc, "http", None)
    status = getattr(http, "status_code", None)
    base = {"url": url} if url else {}
    if getattr(exc, "saltos", None):
        base["saltos"] = [dict(salto) for salto in exc.saltos]
    if isinstance(exc, HTTPStatusError):
        ev = {"status": exc.status, **base}
        headers = dict(getattr(http, "headers", ()) or ())
        if "retry-after" in headers:
            ev["retry_after"] = headers["retry-after"]
        if getattr(exc, "desafio", None):
            return Unavailable(f"desafio_{exc.desafio}", "ambiental_desafio", {**ev, "marcador": exc.desafio})
        for nome, kind in _HEADER_MARKERS:  # hoje o transporte só retém 4 cabeçalhos; vale se reter mais
            if nome in headers:
                return Unavailable(f"desafio_{kind}", "ambiental_desafio", {**ev, "cabecalho": nome})
        if exc.status == 202:
            # Sem corpo nem cabeçalho de borda não há prova de desafio: motivo legado, categoria honesta.
            return Unavailable("desafio_aws_waf", "resposta_inesperada", ev)
        if exc.status in (401, 403):
            return Unavailable(f"http_{exc.status}", "recusa_identificado", ev)
        if 500 <= exc.status <= 599:
            return Unavailable(f"http_{exc.status}", "fonte_fora", ev)
        return Unavailable(f"http_{exc.status}", None, ev)
    if isinstance(exc, EmptyBody):
        return Unavailable("corpo_vazio", "resposta_inesperada", {"status": status or 200, **base})
    if isinstance(exc, RespostaInvalida):
        # Resposta recebida, mas inválida (MIME, framing, tamanho): não é indisponibilidade da fonte.
        nome = type(exc).__name__
        ev = {"marcador": f"transporte:{nome}", **base}
        if status:
            ev["status"] = status
        return Unavailable(f"transporte_{nome}", "resposta_inesperada", ev)
    if isinstance(exc, Timeout) or type(exc) is TransportError:
        # Falha de conexão, TLS ou leitura registrada pelo transporte.
        nome = type(exc).__name__
        ev = {"marcador": f"transporte:{nome}", **base}
        if status:
            ev["status"] = status
        return Unavailable(f"transporte_{nome}", "fonte_fora", ev)
    return None


_SCRIPT = re.compile(r"<script\b", re.I)
_SRC = re.compile(r"\bsrc\s*=\s*", re.I)
_BIBLIOTECA = re.compile(r"(?=(recaptcha|hcaptcha))", re.I)
_FIM_DE_VALOR = re.compile(r"[\s>]")
_FECHA_SCRIPT = re.compile(r"\s*</script\s*>", re.I)


def _sem_biblioteca_lateral(text: str) -> str:
    """Biblioteca de um formulário lateral não é uma página de desafio: remove `<script src=…recaptcha|hcaptcha…></script>`.

    Reconhece a mesma linguagem da expressão única que substituiu, em tempo quase linear: as posições de `>`, aspas e
    nomes de biblioteca são levantadas uma vez e cada `src=` é examinado uma vez.
    """
    primeira = _SCRIPT.search(text)
    if primeira is None:
        return text

    def posicoes_de(padrao, grupo=0, fim=False):
        # vetor compacto, 4 bytes por posição
        return array("I", (m.end(grupo) if fim else m.start(grupo) for m in padrao.finditer(text)))

    nomes = posicoes_de(_BIBLIOTECA, 1)
    if not nomes:
        return text
    fins_dos_nomes = posicoes_de(_BIBLIOTECA, 1, fim=True)
    srcs = posicoes_de(_SRC)
    if not srcs:
        return text
    valores = posicoes_de(_SRC, fim=True)
    posicoes = {c: posicoes_de(re.compile(c)) for c in (">", '"', "'")}
    fins_de_valor = posicoes_de(_FIM_DE_VALOR)
    fechos: dict[int, int | None] = {}  # posição do `>` que encerra a abertura -> fim do elemento

    def proxima(lista, desde):
        k = bisect_left(lista, desde)
        return lista[k] if k < len(lista) else None

    def tem_nome(desde, ate):
        k = bisect_left(nomes, desde)
        return k < len(nomes) and fins_dos_nomes[k] <= ate

    def fecho(desde):
        maior = proxima(posicoes[">"], desde)
        if maior is None:
            return None
        if maior not in fechos:
            m = _FECHA_SCRIPT.match(text, maior + 1)
            fechos[maior] = m.end() if m else None
        return fechos[maior]

    def fim_do_elemento(valor):
        aspas = text[valor:valor + 1]
        if aspas in ('"', "'"):
            outra = proxima(posicoes[aspas], valor + 1)
            if outra is not None and tem_nome(valor + 1, outra):
                fim = fecho(outra + 1)
                if fim is not None:
                    return fim
        limite = proxima(fins_de_valor, valor)
        return fecho(valor) if tem_nome(valor, len(text) if limite is None else limite) else None

    partes, copiado, sem_casamento = [], 0, -1
    for abertura in _SCRIPT.finditer(text, primeira.start()):
        inicio = abertura.start()
        maior = proxima(posicoes[">"], inicio + 7)
        if maior is None:
            break
        # Depois de um casamento, ou de uma abertura que falhou antes do mesmo `>` (a primeira vê todos os `src`).
        if inicio < copiado or maior == sem_casamento:
            continue
        primeiro = bisect_left(srcs, inicio + 8)
        for k in range(bisect_left(srcs, maior) - 1, primeiro - 1, -1):  # o `src` mais à direita decide
            fim = fim_do_elemento(valores[k])
            if fim is not None:
                partes.append(text[copiado:inicio])
                copiado = fim
                break
        else:
            sem_casamento = maior
    partes.append(text[copiado:])
    return "".join(partes)


def _kind_from_text(text: str) -> str | None:
    lower = normalizar_para_busca(_sem_biblioteca_lateral(text))
    for marker, kind in _BODY_MARKERS:
        if marker in lower:
            return kind
    if re.search(r"/tspd/", lower):
        return "tspd"
    return None
