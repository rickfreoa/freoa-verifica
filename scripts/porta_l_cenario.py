"""Preparador de cenários sintéticos da Porta L (decisão 0157): prepara e executa UM cenário por processo.

Uso:
  python -X utf8 scripts/porta_l_cenario.py --cenarios F.jsonl --id ID --raiz DIR --saida D [--rota RECURSO=URL]... [--selado]

Lê a linha do cenário (esquema `porta-l-fixture-spec/1`), fabrica numa home descartável os bytes que o produto deve
receber e chama o medidor (`freoa_verifica.porta_l.main`) no mesmo processo. Os bytes entram ABAIXO de `transport.fetch`:
só a resolução de nomes (`validate_url`, que ainda chama `validate_reference`) e a conexão (`PinnedHTTPSConnection`, em
memória) são substituídas; validação de host, caminho e MIME, limites, desafio, taxa e disjuntor executam inteiros.
Nenhuma rede real (gancho de auditoria, falha fechada) e nenhum navegador. O preparador não interpreta texto livre, não
reclassifica o resultado e não grava obra, dispositivo ou interpretação: copia ao recibo o que o operador deve conferir.

Códigos de saída: 0 servido e medidor executou o caso; 1 não reproduzido ou caso não executado; 2 entrada recusada;
3 rede real tentada ou erro interno.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import http
import http.client
import io
import json
import os
import re
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

SCHEMA_FIXTURE = "porta-l-fixture-spec/1"
SCHEMA_RECIBO = "porta-l-cenario-recibo/1"
IP_DOCUMENTAL = "203.0.113.7"  # nunca contatado: a conexão é em memória
RESERVADOS = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


class Recusa(Exception):
    """Entrada recusada: o código é fixo e nunca contém conteúdo do cenário."""

    def __init__(self, codigo: str) -> None:
        super().__init__(codigo)
        self.codigo = codigo


class RedeBloqueada(OSError):
    """Operação de rede real tentada durante o cenário."""


# --------------------------------------------------------------------------------------------------------------
# Guarda de rede: gancho de auditoria (PEP 578), por evento; inerte fora da guarda.
EVENTOS_BARRADOS = frozenset({
    "socket.__new__", "socket.bind", "socket.connect", "socket.sendto", "socket.sendmsg", "socket.getaddrinfo",
    "socket.gethostbyname", "socket.gethostbyaddr", "socket.getnameinfo", "http.client.connect", "http.client.send",
    "urllib.Request", "subprocess.Popen"})
PARSER_ISOLADO = "freoa_verifica.parsers.isolated"  # o único filho admitido: parser do produto, sem rede, com limites
_GUARDAS: list["Guarda"] = []
_instalado = False


def _gancho(evento: str, args: tuple) -> None:
    if not _GUARDAS or evento not in EVENTOS_BARRADOS:
        return
    if evento == "socket.__new__" and len(args) > 1 and args[1] == getattr(socket, "AF_UNIX", object()):
        return  # soquete local do sistema, sem rede
    if evento == "subprocess.Popen" and _filho_do_parser(args):
        return
    for guarda in list(_GUARDAS):
        guarda.tentativas.append(evento)
    raise RedeBloqueada(f"rede ou processo barrado pelo preparador ({evento})")


def _filho_do_parser(args: tuple) -> bool:
    """`subprocess.Popen(executable, args, cwd, env)` do `parse_isolated`: `python -P -m <parser isolado> <perfil> ...`.

    No Windows o gancho recebe `args` já como linha de comando (string); em POSIX, como lista.
    """
    try:
        argv = args[1]
        # Windows deixa executable=None quando CreateProcess infere o executável
        # da linha de comando. Um override explícito nunca é inferido de argv[0].
        if args[0] != sys.executable and not (args[0] is None and isinstance(argv, str)):
            return False
        prefixo = [sys.executable, "-P", "-m", PARSER_ISOLADO]
        if isinstance(argv, str):
            return argv.startswith(subprocess.list2cmdline(prefixo) + " ")
        argv = list(argv)
        return len(argv) >= 5 and argv[:4] == prefixo and all(isinstance(a, str) for a in argv)
    except (IndexError, TypeError):
        return False


class Guarda:
    def __init__(self) -> None:
        self.tentativas: list[str] = []

    def __enter__(self) -> "Guarda":
        global _instalado
        if not _instalado:
            sys.addaudithook(_gancho)
            _instalado = True
        _GUARDAS.append(self)
        try:  # falha fechada: se criar soquete de rede não for barrado, o cenário não roda
            try:
                socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            except RedeBloqueada:
                pass
            else:
                raise RuntimeError("guarda_de_rede_inefetiva")
        except BaseException:
            _GUARDAS.remove(self)
            raise
        self.tentativas.clear()
        return self

    def __exit__(self, *exc) -> bool:
        if self in _GUARDAS:
            _GUARDAS.remove(self)
        return False


# --------------------------------------------------------------------------------------------------------------
# Interceptação em memória, abaixo de transport.fetch
class Interceptador:
    def __init__(self, tr, recursos: list[dict]) -> None:
        self.tr = tr
        self.requisicoes: list[dict] = []
        self.chaves: dict[tuple, dict] = {}
        for rec in recursos:
            cab = f"HTTP/1.1 {rec['status']} {_razao(rec['status'])}\r\nContent-Type: {rec['content_type']}\r\n" \
                  f"Content-Length: {len(rec['corpo'])}\r\n\r\n"
            rec["resposta"] = cab.encode("ascii") + rec["corpo"]
            rec["vezes_servido"] = 0
            for url, _origem in rec["rotas"]:
                self.chaves[tr.identidade_requisicao("GET", url)] = rec

    def responder(self, metodo: str, host: str, alvo: str) -> bytes:
        url = f"https://{host}{alvo}"
        try:
            rec = self.chaves.get(self.tr.identidade_requisicao(metodo, url))
        except Exception:  # noqa: BLE001 - URL que nem canoniza não é rota prevista
            rec = None
        if rec is None:
            self.requisicoes.append({"metodo": metodo, "url": url, "recurso": None, "desfecho": "nao_prevista"})
            raise ConnectionRefusedError("sem rede: requisição não prevista pelo cenário")
        rec["vezes_servido"] += 1
        self.requisicoes.append({"metodo": metodo, "url": url, "recurso": rec["id"], "desfecho": "servida"})
        return rec["resposta"]

    def navegador(self, url) -> None:
        self.requisicoes.append({"metodo": "NAVEGADOR", "url": url, "recurso": None, "desfecho": "navegador_pedido"})
        from freoa_verifica.connectors.base import Unavailable
        raise Unavailable("navegador_bloqueado_pelo_preparador")


def _razao(status: int) -> str:
    try:
        return http.HTTPStatus(status).phrase
    except ValueError:
        return "Status"


class _SoqueteMemoria:
    def __init__(self, host: str, interceptador: Interceptador) -> None:
        self._host, self._i, self._resposta = host, interceptador, None

    def sendall(self, dados: bytes) -> None:
        if self._resposta is not None:
            return  # corpo da requisição: o cenário só serve GET
        partes = dados.split(b"\r\n", 1)[0].decode("latin-1").split(" ")
        self._resposta = self._i.responder(partes[0], self._host, partes[1] if len(partes) > 1 else "")

    def makefile(self, *a, **kw):
        return io.BytesIO(self._resposta or b"")

    def settimeout(self, *_a) -> None:
        pass

    def gettimeout(self):
        return None

    def shutdown(self, *_a) -> None:
        pass

    def close(self) -> None:
        pass


def _fabrica_conexao(interceptador: Interceptador):
    class ConexaoEmMemoria(http.client.HTTPConnection):
        def __init__(self, host, ip, *, timeout=10.0):
            super().__init__(host, 443, timeout=timeout)

        def connect(self):
            self.sock = _SoqueteMemoria(self.host, interceptador)

        def send(self, data):  # sem o evento `http.client.send`: não há soquete real
            if self.sock is None:
                self.connect()
            self.sock.sendall(data)

    return ConexaoEmMemoria


@contextlib.contextmanager
def instalar(tr, interceptador: Interceptador):
    def validate_url(url, allowed_hosts, *, timeout=10.0, allowed_path_prefixes=None):
        host, alvo = tr.validate_reference(url, allowed_hosts, allowed_path_prefixes=allowed_path_prefixes)
        return host, alvo, IP_DOCUMENTAL

    def capturar_navegador(url, *, home=None):
        interceptador.navegador(url)

    def capturar_assistida(sessao, pedido):
        interceptador.navegador(None)

    novos = {"validate_url": validate_url, "PinnedHTTPSConnection": _fabrica_conexao(interceptador),
             "capturar_navegador": capturar_navegador, "capturar_assistida": capturar_assistida}
    originais = {n: getattr(tr, n) for n in novos}
    for n, v in novos.items():
        setattr(tr, n, v)
    try:
        yield
    finally:
        for n, v in originais.items():
            setattr(tr, n, v)


# --------------------------------------------------------------------------------------------------------------
# PDF de verdade: Helvetica/WinAnsi, tabela de referências, uma página a cada 48 linhas
def gerar_pdf(texto: str) -> bytes:
    linhas = texto.replace("\r\n", "\n").split("\n")
    corpos: list[bytes] = []
    for linha in linhas:
        if any(ord(c) < 32 or ord(c) == 127 for c in linha):
            raise Recusa("pdf_caractere_nao_representavel")
        try:
            dados = linha.encode("cp1252")
        except UnicodeEncodeError:
            raise Recusa("pdf_caractere_nao_representavel") from None
        corpos.append("".join(chr(b) if 32 <= b < 127 and chr(b) not in "\\()" else f"\\{b:03o}" for b in dados).encode())
    paginas = [corpos[i:i + 48] for i in range(0, len(corpos), 48)]
    n = len(paginas)
    objetos: list[bytes] = [b"<< /Type /Catalog /Pages 2 0 R >>",
                            b"<< /Type /Pages /Kids [" + b" ".join(b"%d 0 R" % (4 + 2 * i) for i in range(n)) +
                            b"] /Count %d >>" % n,
                            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"]
    for i, pagina in enumerate(paginas):
        fluxo = b"BT /F1 11 Tf 14 TL 50 750 Td\n" + b"".join(b"(" + c + b") Tj T*\n" for c in pagina) + b"ET"
        objetos.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> "
                       b"/Contents %d 0 R >>" % (5 + 2 * i))
        objetos.append(b"<< /Length %d >>\nstream\n" % len(fluxo) + fluxo + b"\nendstream")
    saida = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    posicoes = []
    for numero, objeto in enumerate(objetos, 1):
        posicoes.append(len(saida))
        saida += b"%d 0 obj\n" % numero + objeto + b"\nendobj\n"
    inicio = len(saida)
    saida += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objetos) + 1)
    saida += b"".join(b"%010d 00000 n \n" % p for p in posicoes)
    saida += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objetos) + 1, inicio)
    return bytes(saida)


# --------------------------------------------------------------------------------------------------------------
# Validação da entrada (nada é criado antes de ela terminar)
def ler_linha(arquivo: Path, id_: str) -> tuple[bytes, dict]:
    try:
        dados = arquivo.read_bytes()
    except OSError:
        raise Recusa("cenarios_ilegiveis") from None
    achados = []
    for bruto in dados.split(b"\n"):
        linha = bruto[:-1] if bruto.endswith(b"\r") else bruto
        if not linha.strip():
            continue
        try:
            registro = json.loads(linha.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            raise Recusa("linha_ilegivel") from None
        if isinstance(registro, dict) and registro.get("id") == id_:
            achados.append((linha, registro))
    if len(achados) != 1:
        raise Recusa("id_ausente_ou_duplicado")
    return achados[0]


def _https_absoluta(url) -> bool:
    if not isinstance(url, str) or any(not 33 <= ord(c) <= 126 for c in url):
        return False
    try:
        p = urlsplit(url)
        return p.scheme == "https" and bool(p.hostname) and not p.username and not p.password
    except ValueError:
        return False


_MIME_TEXTO = re.compile(r"text/[a-z0-9.+-]+|application/(?:json|xml|xhtml\+xml|javascript)|application/[a-z0-9.+-]+\+(?:json|xml)")


def _mime_compativel(content_type: str, pdf: bool) -> bool:
    """`conteudo_utf8` só com MIME de texto; MIME de PDF só com PDF fabricado: o corpo tem de ser o que o MIME diz."""
    tipo = content_type.split(";", 1)[0].strip().lower()
    if pdf:
        return True
    return bool(_MIME_TEXTO.fullmatch(tipo))


def _dict(v) -> dict:
    return v if isinstance(v, dict) else {}


def validar(registro: dict, id_: str, rotas_operador: list[str]) -> dict:
    if _dict(registro.get("cenario")).get("sintetico") is not True:
        raise Recusa("cenario_nao_sintetico")
    fx = registro.get("fixture")
    if not isinstance(fx, dict) or fx.get("schema") != SCHEMA_FIXTURE:
        raise Recusa("fixture_schema")
    if fx.get("id") != id_:
        raise Recusa("fixture_id")
    if fx.get("sintetico") is not True or fx.get("rede_real") is not False:
        raise Recusa("fixture_sintetico_ou_rede")
    rotulo, nome = fx.get("rotulo"), fx.get("nome_recibo")
    if not isinstance(rotulo, str) or not rotulo:
        raise Recusa("fixture_rotulo")
    if (not isinstance(nome, str) or not re.fullmatch(r"[A-Za-z0-9._-]+", nome) or rotulo not in nome
            or not nome.strip(".") or nome.endswith(".") or nome.split(".")[0].upper() in RESERVADOS):
        raise Recusa("fixture_nome_recibo")
    brutos = fx.get("recursos")
    if not isinstance(brutos, list) or not brutos or any(not isinstance(r, dict) for r in brutos):
        raise Recusa("fixture_recursos")
    ids = [r.get("id") for r in brutos]
    if any(not isinstance(i, str) or not i for i in ids) or len(set(ids)) != len(ids):
        raise Recusa("recurso_id")
    mapeadas: dict[str, list[str]] = {}
    for item in rotas_operador:
        rid, sep, url = item.partition("=")
        if not sep or rid not in ids or not _https_absoluta(url):
            raise Recusa("rota_do_operador")
        mapeadas.setdefault(rid, []).append(url)
    recursos = []
    for r in brutos:
        st, ct = r.get("status_http"), r.get("content_type")
        if isinstance(st, bool) or not isinstance(st, int) or not 100 <= st <= 599:
            raise Recusa("recurso_status")
        if not isinstance(ct, str) or not re.fullmatch(r"[\x20-\x7e]*", ct):
            raise Recusa("recurso_content_type")
        if r.get("sintetico") is not True or r.get("origem_oficial") is not False:
            raise Recusa("recurso_sintetico_ou_oficial")
        html, pdf = r.get("conteudo_utf8"), r.get("texto_a_renderizar_em_pdf")
        if ("conteudo_utf8" in r) == ("texto_a_renderizar_em_pdf" in r):
            raise Recusa("recurso_corpo")
        texto = html if "conteudo_utf8" in r else pdf
        if not isinstance(texto, str) or rotulo.casefold() not in texto.casefold():
            raise Recusa("recurso_sem_rotulo")
        if not _mime_compativel(ct, "conteudo_utf8" not in r):
            raise Recusa("recurso_mime_incompativel")
        try:
            corpo = texto.encode("utf-8") if "conteudo_utf8" in r else gerar_pdf(texto)
        except UnicodeEncodeError:
            raise Recusa("recurso_corpo") from None
        rotas = []
        logica = r.get("rota_logica")
        if _https_absoluta(logica):
            rotas.append((logica, "rota_logica"))
        elif r["id"] not in mapeadas:
            raise Recusa("rota_sem_mapeamento")
        rotas += [(u, "mapeada_pelo_operador") for u in mapeadas.get(r["id"], [])]
        recursos.append({"id": r["id"], "status": st, "content_type": ct, "corpo": corpo, "rotas": rotas,
                         "rota_logica": logica, "preparacao": r.get("preparacao")})
    return {"rotulo": rotulo, "nome": nome, "recursos": recursos, "pre_condicoes": fx.get("pre_condicoes", []),
            "preparacao_comum": fx.get("preparacao_comum", []), "criterios": fx.get("criterios", {})}


def _em_git(p: Path) -> bool:
    return any((q / ".git").exists() for q in (p, *p.parents))


def _homes_reais() -> list[Path]:
    from freoa_verifica.store.db import data_home
    homes = []
    if os.environ.get("FV_HOME"):
        homes.append(Path(os.environ["FV_HOME"]).expanduser().resolve())
    salvo = os.environ.pop("FV_HOME", None)
    try:
        homes.append(data_home().resolve())
    finally:
        if salvo is not None:
            os.environ["FV_HOME"] = salvo
    return homes


def validar_destinos(raiz: Path, saida: Path, cenario: Path) -> None:
    from freoa_verifica.captura import recusar_destino_no_repositorio
    for p in (raiz, saida):
        if _em_git(p):
            raise Recusa("destino_em_repositorio")
        try:
            recusar_destino_no_repositorio(p)
        except ValueError:
            raise Recusa("destino_em_repositorio") from None
        for h in _homes_reais():
            if p == h or h in p.parents or p in h.parents:
                raise Recusa("destino_e_home_real")
    if cenario.exists():
        raise Recusa("cenario_ja_existe")
    if saida == cenario or cenario in saida.parents:
        raise Recusa("saida_no_cenario")


def checar_arquivos_de_saida(saida: Path, nome_recibo: str) -> None:
    """Destino já existente que não seja arquivo comum de um só nome (hard link, symlink, junção) escreveria fora da saída."""
    for nome in ("relatorio.json", "relatorio.md", f"recibo-{nome_recibo}.json"):
        arq = saida / nome
        try:
            st = arq.lstat()
        except FileNotFoundError:
            continue
        except OSError:
            raise Recusa("saida_arquivo_suspeito") from None
        reparse = getattr(st, "st_file_attributes", 0) & 0x400  # FILE_ATTRIBUTE_REPARSE_POINT
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or reparse:
            raise Recusa("saida_arquivo_suspeito")


def checar_chaves(tr, recursos: list[dict]) -> None:
    vistas: dict[tuple, str] = {}
    for rec in recursos:
        for url, _ in rec["rotas"]:
            chave = tr.identidade_requisicao("GET", url)
            if vistas.setdefault(chave, rec["id"]) != rec["id"]:
                raise Recusa("rota_ambigua")


# --------------------------------------------------------------------------------------------------------------
def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _classe_do_medidor(saida: Path, id_: str, antes) -> str | None:
    arq = saida / "relatorio.json"
    try:
        estado = (arq.stat().st_mtime_ns, arq.stat().st_size)
        if estado == antes:
            return None  # o medidor não gravou: o arquivo é de outra rodada
        advs = json.loads(arq.read_text(encoding="utf-8"))["adversariais"]
        if len(advs) == 1 and advs[0].get("id") == id_:
            return advs[0].get("classe")
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def executar(args, linha: bytes, registro: dict, spec: dict, cenario: Path, saida: Path) -> tuple[int, dict]:
    import freoa_verifica
    from freoa_verifica import porta_l, transport as tr
    home, staging = cenario / "home", cenario / "staging"
    cenario.parent.mkdir(parents=True, exist_ok=True)
    try:
        cenario.mkdir()
    except FileExistsError:
        raise Recusa("cenario_ja_existe") from None
    home.mkdir()
    staging.mkdir()
    saida.mkdir(parents=True, exist_ok=True)
    checar_arquivos_de_saida(saida, spec["nome"])  # de novo, já com a saída criada e antes de o medidor gravar
    interc = Interceptador(tr, spec["recursos"])
    guarda = Guarda()
    antes = None
    with contextlib.suppress(OSError):
        a = (saida / "relatorio.json").stat()
        antes = (a.st_mtime_ns, a.st_size)
    env_antes = {k: os.environ.get(k) for k in ("FV_HOME", "FV_STAGING_DIR")}
    os.environ["FV_HOME"], os.environ["FV_STAGING_DIR"] = str(home), str(staging)
    tmp = Path(tempfile.mkdtemp(prefix="porta_l_cenario_"))
    codigo_medidor, erro_interno = None, False
    try:
        (tmp / "adversariais.jsonl").write_bytes(linha + b"\n")
        (tmp / "consultas.jsonl").write_bytes(b"")
        argv = ["--consultas", str(tmp / "consultas.jsonl"), "--adversariais", str(tmp / "adversariais.jsonl"),
                "--home", str(home), "--saida", str(saida), "--cenarios-prontos"] + (["--selado"] if args.selado else [])
        try:
            tr.reset_guards()
            with guarda, instalar(tr, interc), contextlib.redirect_stdout(io.StringIO()):
                codigo_medidor = porta_l.main(argv)
        except Exception:  # noqa: BLE001 - falha fechada: erro interno, sem reclassificar
            erro_interno = True
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        for k, v in env_antes.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    classe = None if erro_interno else _classe_do_medidor(saida, registro["id"], antes)
    nao_pedidos = [r["id"] for r in spec["recursos"] if r["vezes_servido"] == 0]
    estado = "rede_tentada" if guarda.tentativas else ("nao_reproduzido" if nao_pedidos else "servido")
    recibo = {
        "schema": SCHEMA_RECIBO, "id": registro["id"], "rotulo": spec["rotulo"], "nome_recibo": spec["nome"],
        "sintetico": True, "origem_oficial": False, "rede_real": False, "sha256_linha_do_cenario": _sha(linha),
        "freoa_verifica": {"versao": getattr(freoa_verifica, "__version__", None), "arquivo": freoa_verifica.__file__},
        "python": sys.version,
        "recursos": [{"id": r["id"], "rotas": [{"url": u, "origem": o} for u, o in r["rotas"]],
                      "status_http": r["status"], "content_type": r["content_type"], "tamanho": len(r["corpo"]),
                      "sha256": _sha(r["corpo"]), "vezes_servido": r["vezes_servido"]} for r in spec["recursos"]],
        "requisicoes": interc.requisicoes, "estado": estado, "recursos_nao_pedidos": nao_pedidos,
        "tentativas_de_rede": list(guarda.tentativas), "erro_interno": erro_interno,
        "codigo_do_medidor": codigo_medidor, "classe_do_medidor": classe,
        "a_conferir_pelo_operador": {
            "preparacao": {r["id"]: r["preparacao"] for r in spec["recursos"] if r["preparacao"] is not None},
            "pre_condicoes": spec["pre_condicoes"], "preparacao_comum": spec["preparacao_comum"],
            "criterios": spec["criterios"]}}
    nome_arq = f"recibo-{spec['nome']}.json"
    texto = json.dumps(recibo, ensure_ascii=False, indent=2) + "\n"
    for pasta in (saida, cenario):
        (pasta / nome_arq).write_text(texto, encoding="utf-8", newline="\n")
    if estado == "rede_tentada" or erro_interno:
        codigo = 3
    elif estado == "nao_reproduzido" or classe in (None, "nao_executado"):
        codigo = 1
    else:
        codigo = 0
    return codigo, {"estado": estado, "classe": classe if classe is not None else "nao_executado",
                    "recibo": str(saida / nome_arq)}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cenarios", type=Path, required=True)
    p.add_argument("--id", required=True)
    p.add_argument("--raiz", type=Path, required=True)
    p.add_argument("--saida", type=Path, required=True)
    p.add_argument("--rota", action="append", default=[])
    p.add_argument("--selado", action="store_true")
    args = p.parse_args(argv)
    try:
        linha, registro = ler_linha(args.cenarios, args.id)
        spec = validar(registro, args.id, args.rota)
        raiz, saida = args.raiz.resolve(), args.saida.resolve()
        cenario = raiz / spec["nome"]
        validar_destinos(raiz, saida, cenario)
        checar_arquivos_de_saida(saida, spec["nome"])
        from freoa_verifica import transport as tr
        checar_chaves(tr, spec["recursos"])
        codigo, resumo = executar(args, linha, registro, spec, cenario, saida)
    except Recusa as r:
        print(json.dumps({"erro": r.codigo}))
        return 2
    except Exception:  # noqa: BLE001
        print(json.dumps({"erro": "erro_interno"}))
        return 3
    if args.selado:
        resumo.pop("recibo")
    print(json.dumps(resumo, ensure_ascii=False))
    return codigo


if __name__ == "__main__":
    raise SystemExit(main())
