"""Carga retomável de diplomas; captura não é verificação nem prova de vigência."""

from __future__ import annotations

import json
import hashlib
import math
import os
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit

from freoa_verifica import __version__, indice_federal, revalidacao
from freoa_verifica.aliases import WorkKey
from freoa_verifica.connectors.base import Unavailable, sob_guarda
from freoa_verifica.identity import IdentityMismatch, validate_identity
from freoa_verifica.parsers.model import document_from_dict
from freoa_verifica.politica_captura import exigir_planalto_0098
from freoa_verifica.service import Verifica
from freoa_verifica.store import blobs, repo
from freoa_verifica.verify import MemoryResolver, SourceAmbiguous, SourceUnavailable


@dataclass(frozen=True)
class RelatorioCarga:
    capturados: int
    retidos: int
    pendentes: int
    interrompido: str | None
    retencoes: tuple[dict, ...]
    motivo: str | None = None
    retencoes_liberadas: tuple[str, ...] = ()


CORTE_0162 = "2026-12-28T12:00:00+00:00"


def liberar_retencoes_identidade(conn, home, decisao, *, agora=None):
    """Registra a autorização antes de remover; recibo e remoção no mesmo commit.

    O JSONL é o diário de autorizações. A chave em meta confirma a aplicação
    atômica ao banco, inclusive se o processo morrer entre fsync e commit.
    """
    if not isinstance(decisao, str) or not decisao.strip():
        raise ValueError("decisao_necessaria")
    if conn.in_transaction:
        raise ValueError("liberação exige conexão sem transação pendente")
    agora = agora or datetime.now(timezone.utc)
    corte = datetime.fromisoformat(CORTE_0162)
    conn.execute("BEGIN IMMEDIATE")
    try:
        linhas = []
        for r in conn.execute("SELECT urn, motivo, data, tentativas FROM carga_retencao "
                              "WHERE motivo=? ORDER BY urn", ("identidade_nao_declarada",)):
            data = revalidacao.instante(r["data"])
            if data is not None and data < corte:
                linhas.append(dict(r))
        if not linhas:
            conn.rollback()
            return ()
        caminho = Path(home) / "carga-liberacoes.jsonl"
        with caminho.open("a+b") as diario:
            diario.seek(0)
            anteriores = [json.loads(linha) for linha in diario]
            diario.seek(0, 2)
            inicio = diario.tell()
            try:
                for linha in linhas:
                    # Uma autorização durável anterior a um commit interrompido
                    # pode ser reaplicada sem duplicar o diário.
                    registro = next((r for r in anteriores if all(r.get(k) == v for k, v in linha.items())
                                     and r.get("decisao") == decisao), None)
                    if registro is None:
                        registro = {**linha, "decisao": decisao, "instante": agora.isoformat(), "versao": __version__}
                        diario.write((json.dumps(registro, ensure_ascii=False) + "\n").encode("utf-8"))
                    valor = json.dumps(registro, ensure_ascii=False, sort_keys=True)
                    chave = "carga_liberacao_0162:" + hashlib.sha256(valor.encode("utf-8")).hexdigest()
                    conn.execute("INSERT OR IGNORE INTO meta(key, value) VALUES (?, ?)", (chave, valor))
                    conn.execute("DELETE FROM carga_retencao WHERE urn=?", (linha["urn"],))
                diario.flush()
                os.fsync(diario.fileno())
                conn.commit()
            except BaseException:
                # Só desfaz o diário enquanto o banco mantém a transação e
                # seu lock. Commit efetivo seguido de interrupção deve manter
                # as autorizações dos recibos já confirmados.
                if conn.in_transaction:
                    diario.truncate(inicio)
                    diario.flush()
                    os.fsync(diario.fileno())
                raise
        return tuple(linha["urn"] for linha in linhas)
    finally:
        if conn.in_transaction:
            conn.rollback()


def _chave(item):
    if _constitucional(item):
        return WorkKey("federal", "constituicao", "1988", 1988)
    return WorkKey("federal", item.especie, item.numero, item.ano)


def _constitucional(item):
    return item.especie == "constituicao" and item.ano == 1988 and item.numero in {"None", "ADCT"}


def _offline(svc):
    """Fronteira privada: o serviço ainda não expõe consulta pública deste modo."""
    return svc._offline()


@sob_guarda
def _capturar(svc, item):
    """Fronteira privada de captura: não há API pública de obra inteira.

    A política real é consultada antes do serviço: fonte desabilitada não pode
    virar None/sem_rota e retenção. Não se habilita a rota por efeito da carga.
    """
    try:
        exigir_planalto_0098(svc.home)
    except Unavailable as exc:
        raise SourceUnavailable(exc.reason, [{"fonte": "planalto", "motivo": exc.reason,
                                               **exc.classificacao()}]) from exc
    return svc._capture_work(_chave(item), requested_work_date=item.data or None, fonte="planalto", rota_0098=True)


def _home(conn):
    arquivo = next(r[2] for r in conn.execute("PRAGMA database_list") if r[1] == "main")
    return Path(arquivo).parent


class _LeituraCarga(Verifica):
    """Visão local da conexão existente, sem abrir home, reparar ou fechar conexão.

    Reutiliza integralmente a seleção de _rebuild_from_db. O modo somente
    leitura impede o reparo de anos; a carga não altera o acervo ao conferi-lo.
    """

    def __init__(self, conn, home):
        self._conn_carga = conn
        self.home = home
        self._read_only = True
        self._local = SimpleNamespace(validadas_camara=None)

    @property
    def conn(self):
        return self._conn_carga


def _conferir(conn, home, item, capture_id):
    """Confere recibo, bytes, modelo e vínculo persistidos; nada vem do resultado vivo."""
    cap = repo.get_capture(conn, capture_id) if capture_id else None
    if cap is None:
        return "identidade_do_item_divergente"
    if cap["source_id"] != "planalto":
        return "fonte_nao_planalto"
    for campo in ("url", "final_url"):
        url = urlsplit(cap[campo])
        if (url.scheme not in {"http", "https"} or url.hostname not in {"planalto.gov.br", "www.planalto.gov.br"}
                or url.username or url.password):
            return "fonte_nao_planalto"
    pd = repo.get_parsed_document(conn, capture_id)
    if not pd or pd["candidato_ao_vivo"] or pd["quarantined"]:
        return "captura_nao_canonica"
    work = conn.execute("SELECT * FROM work WHERE id=?", (pd["work_id"],)).fetchone()
    chave = _chave(item)
    if (not work or (work["authority"], work["kind"], work["number"], work["year"]) !=
            (chave.authority, chave.kind, chave.number, chave.year)):
        return "identidade_do_item_divergente"
    if cap["status"] != 200 or not cap["fetched_at"]:
        return "captura_nao_autentica"
    if cap["modalidade_acesso"] != "navegador_automatizado" or cap["procedencia"] == "snapshot":
        return "captura_legada"
    try:
        repo.conferir_recibo_navegador(cap)
    except (ValueError, TypeError, KeyError, Unavailable):
        return "captura_legada"
    if any(urlsplit(cap[c]).path.lower().endswith(("compilado.htm", "compilada.htm"))
           for c in ("url", "final_url")):
        return "pagina_compilada"
    try:
        blobs.authenticate_blob(cap["sha256"], home=home)
        doc = document_from_dict(json.loads(pd["model_json"]))
        if validate_identity(chave, doc, item.data or None) != chave:
            return "identidade_do_item_divergente"
    except (ValueError, TypeError, KeyError, OSError, blobs.BlobCorruption):
        return "captura_nao_autentica"
    _, perdas, _ = repo.avaliar_monotonia(conn, work["id"])
    if any(p["capture_id"] == capture_id for p in perdas):
        return "captura_nao_canonica"
    try:
        servida = _LeituraCarga(conn, home)._rebuild_from_db(chave, _exact=True)
    except (SourceUnavailable, IdentityMismatch, ValueError, TypeError, KeyError):
        return "captura_nao_servida"
    if not servida or isinstance(servida, list) or servida.capture_id != capture_id or servida.persisted_incomplete:
        return "captura_nao_servida"
    if _constitucional(item) and item.numero == "ADCT":
        cabecalho = "ATO DAS DISPOSIÇÕES CONSTITUCIONAIS TRANSITÓRIAS"
        if not any(p.path.startswith("adct/") and p.scope == "adct" and cabecalho in p.headings
                   and any(r.text.strip() for r in p.redactions) for p in doc.provisions):
            return "adct_ausente_na_captura"
    return None


def _itens(conn):
    return [indice_federal.ItemIndice(*r) for r in conn.execute(
        "SELECT urn, especie, numero, ano, data, situacao_fonte, url_planalto, prioridade, "
        "capturado_em, capture_id FROM indice_federal")]


def _pertence(item, entrada):
    if isinstance(entrada, str):
        return item.urn == entrada
    return (item.especie, item.numero, item.ano) == (
        entrada["especie"], str(entrada["numero"]), entrada["ano"])


def cobertura(conn):
    entradas = json.loads(indice_federal.NUCLEO_TITULAR.read_text(encoding="utf-8"))
    indice_federal._nucleo()  # valida o contrato do arquivo, incluindo identidades pendentes
    itens = _itens(conn)
    home = _home(conn)
    motivos = {i.urn: _conferir(conn, home, i, i.capture_id) for i in itens if i.capture_id}
    validos = {i.urn for i in itens if i.capture_id and i.capturado_em and motivos[i.urn] is None}
    detalhes = []
    for entrada in entradas:
        candidatos = [i for i in itens if _pertence(i, entrada)]
        item = next((i for i in candidatos if i.urn in validos), candidatos[0] if candidatos else None)
        cap = repo.get_capture(conn, item.capture_id) if item and item.capture_id else None
        estado = "pendente"
        if item:
            retida = conn.execute("SELECT motivo FROM carga_retencao WHERE urn=?", (item.urn,)).fetchone()
            estado = motivos.get(item.urn) or ("ok" if item.urn in validos else
                                              retida[0] if retida else "pendente")
        if isinstance(entrada, dict) and entrada["conferir"]:
            estado = "pendente"
        detalhe = {"rotulo": entrada if isinstance(entrada, str) else entrada["rotulo"], "estado": estado,
                   "capture_id": item.capture_id if item else None,
                   **{c: cap[c] if cap else None for c in ("url", "fetched_at", "sha256", "modalidade_acesso")},
                   "dispositivos": 0, "com_redacao_anterior": 0}
        if cap:
            pd = repo.get_parsed_document(conn, cap["id"])
            try:
                doc = document_from_dict(json.loads(pd["model_json"]))
                provisions = [p for p in doc.provisions if not _constitucional(item) or
                              (p.scope == "adct") == (item.numero == "ADCT")]
                detalhe["dispositivos"] = len(provisions)
                detalhe["com_redacao_anterior"] = sum(len(p.redactions) >= 2 for p in provisions)
            except (ValueError, TypeError, KeyError):
                pass  # Estado já recusado; modelo ilegível não fornece contagens.
        detalhes.append(detalhe)
    nucleo = sum(d["estado"] == "ok" for d in detalhes)
    leis = [i for i in itens if 1 <= i.prioridade <= 4]
    total_leis = len(leis)
    capturados_leis = sum(i.urn in validos for i in leis)
    return {
        "nucleo": {"capturados": nucleo, "total": len(entradas),
                   "fracao": nucleo / len(entradas) if entradas else None, "itens": detalhes},
        "carga2": ({"capturados": capturados_leis, "total": total_leis,
                    "fracao": capturados_leis / total_leis} if total_leis else
                   {"status": "indisponivel", "motivo": "universo_nao_enumerado"}),
        "total_indexado": len(itens),
    }


def _marcar(conn, item, capture_id):
    cap = repo.get_capture(conn, capture_id)
    with conn:
        mudou = conn.execute(
            "UPDATE indice_federal SET capturado_em=?, capture_id=? WHERE urn=? AND capture_id IS NULL",
            (cap["fetched_at"], capture_id, item.urn),
        ).rowcount
        if mudou:
            conn.execute("DELETE FROM carga_retencao WHERE urn=?", (item.urn,))
    return mudou


def _reter(conn, item, motivo, agora):
    with conn:
        conn.execute(
            "INSERT INTO carga_retencao(urn, motivo, data, tentativas) VALUES (?, ?, ?, 1) "
            "ON CONFLICT(urn) DO UPDATE SET motivo=excluded.motivo, data=excluded.data, "
            "tentativas=carga_retencao.tentativas+1", (item.urn, motivo, agora.isoformat()),
        )


# Tabela fechada; o serviço prefixa o motivo com o identificador da fonte.
_FALHAS = {
    "http_403": (403, False, "disjuntor"),
    "http_429": (429, False, "disjuntor"),
    "http_404": (404, False, None),
    "http_410": (410, False, None),
    "IDENTIDADE_NAO_DECLARADA": (200, False, None),
    "pagina_base_sem_candidata": (200, False, None),
    "DESAFIO_NAVEGADOR": (None, True, "disjuntor"),
    "NAVEGADOR_INDISPONIVEL": (None, False, "navegador_indisponivel"),
    "NAVEGADOR_INSTALADO_AUSENTE": (None, False, "navegador_indisponivel"),
    "DNS_NAVEGADOR_INDISPONIVEL": (None, False, "navegador_indisponivel"),
    **{f"desafio_{m}": (None, True, "disjuntor") for m in
       ("tspd", "bigip", "bobcmn", "cloudflare", "captcha", "aws_waf", "desconhecido")},
}


def _falha(exc):
    motivo = exc.reason.removeprefix("planalto:")
    return _FALHAS.get(motivo, (None, False, "fonte_indisponivel"))


def _fase(item, fase):
    return item.prioridade == 0 if fase == "nucleo" else 1 <= item.prioridade <= 4


def _nucleo_marcado(conn, home):
    """Itens do núcleo com marca admissível, agrupados pela obra efetivamente servida."""
    entradas = json.loads(indice_federal.NUCLEO_TITULAR.read_text(encoding="utf-8"))
    indice_federal._nucleo()
    obras = {}
    for item in _itens(conn):
        if (item.prioridade != 0 or not item.capture_id or not item.capturado_em
                or not any(_pertence(item, e) and (isinstance(e, str) or not e["conferir"]) for e in entradas)
                or _conferir(conn, home, item, item.capture_id) is not None):
            continue
        wid = repo.get_parsed_document(conn, item.capture_id)["work_id"]
        obras.setdefault(wid, []).append(item)
    return obras


class _ConexaoPromocao:
    """Commits internos da indexação pertencem à transação da promoção."""

    def __init__(self, conn):
        self._conn = conn

    def __getattr__(self, nome):
        return getattr(self._conn, nome)

    def commit(self):
        pass  # Somente _promover confirma a captura junto com todas as marcas.

    def rollback(self):
        raise ValueError("indexação abortou a promoção do núcleo")

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False  # A exceção chega ao rollback da transação externa.


class _ServicoRenovacao:
    """Vista restrita da captura: bytes iguais não substituem o recibo servido.

    Reutiliza o caminho real de captura sem alterar o serviço compartilhado.
    Nenhuma captura é apagada ou rebaixada para desfazer uma indexação.
    """

    _capture_work = Verifica._capture_work

    def __init__(self, svc, anterior, itens):
        self._svc = svc
        self._anterior = anterior
        self._itens = itens
        self.retencao = None
        self._indexacao = None

    def __getattr__(self, nome):
        return getattr(self._svc, nome)

    def indexar_obra(self, **kwargs):
        # Recusar antes de indexar: uma captura inadmissível não pode passar a
        # ser servida enquanto a marca ainda aponta para a anterior.
        resp, doc = kwargs["resposta"], kwargs["document"]
        repo.conferir_tipos_do_recibo(resp)
        repo.conferir_resposta_indexacao(resp, kwargs["body"], kwargs["source_id"],
                                       url=kwargs.get("url"), fetched_at=kwargs.get("fetched_at"),
                                       content_type=kwargs.get("content_type"))
        if kwargs["source_id"] != "planalto":
            self.retencao = "fonte_nao_planalto"
        elif resp.status != 200 or revalidacao.instante(resp.fetched_at) is None:
            self.retencao = "captura_nao_autentica"
        elif resp.navegador_automatizado is None:
            self.retencao = "captura_legada"
        for endereco in (resp.url, resp.final_url):
            url = urlsplit(endereco)
            if (url.scheme not in {"http", "https"} or url.hostname not in {"planalto.gov.br", "www.planalto.gov.br"}
                    or url.username or url.password):
                self.retencao = "fonte_nao_planalto"
            elif url.path.lower().endswith(("compilado.htm", "compilada.htm")):
                self.retencao = "pagina_compilada"
        wid = repo.get_parsed_document(self.conn, self._anterior["id"])["work_id"]
        existentes = repo.avaliar_monotonia(self.conn, wid)[0]
        if doc.quarantined or not existentes <= {(p.scope or "", p.path) for p in doc.provisions}:
            self.retencao = "captura_nao_canonica"
        for item in self._itens:
            if validate_identity(_chave(item), doc, item.data or None) != _chave(item):
                self.retencao = "identidade_do_item_divergente"
            if _constitucional(item) and item.numero == "ADCT" and not any(
                    p.path.startswith("adct/") and p.scope == "adct"
                    and "ATO DAS DISPOSIÇÕES CONSTITUCIONAIS TRANSITÓRIAS" in p.headings
                    and any(r.text.strip() for r in p.redactions) for p in doc.provisions):
                self.retencao = "adct_ausente_na_captura"
        if self.retencao or hashlib.sha256(kwargs["body"]).hexdigest() == self._anterior["sha256"]:
            return _LeituraCarga(self.conn, self.home)._rebuild_from_db(kwargs["work_key"], _exact=True)
        # A captura fica em memória até o registro do orçamento. Não existe
        # commit intermediário que exponha um texto sem a respectiva marca.
        self._indexacao = kwargs
        return _LeituraCarga(self.conn, self.home)._rebuild_from_db(kwargs["work_key"], _exact=True)

    def _promover(self, wid):
        conn = self._svc.conn
        conn.execute("BEGIN IMMEDIATE")
        self.conn = _ConexaoPromocao(conn)
        self._resolver = MemoryResolver()
        try:
            for item in self._itens:
                marca = conn.execute("SELECT capture_id FROM indice_federal WHERE urn=?", (item.urn,)).fetchone()
                if (not marca or marca[0] != item.capture_id
                        or _conferir(conn, self.home, item, item.capture_id) is not None):
                    raise ValueError("marca alterada durante a renovação")
            novo = Verifica.indexar_obra(self, **self._indexacao)
            motivo = next((m for i in self._itens
                           if (m := _conferir(conn, self.home, i, novo.capture_id))), None)
            if motivo:
                return None, motivo
            cap = repo.get_capture(conn, novo.capture_id)
            for item in self._itens:
                mudou = conn.execute(
                    "UPDATE indice_federal SET capturado_em=?, capture_id=? WHERE urn=? AND capture_id=?",
                    (cap["fetched_at"], novo.capture_id, item.urn, item.capture_id),
                ).rowcount
                if mudou != 1:
                    raise ValueError("marca alterada durante a renovação")
                conn.execute("DELETE FROM carga_retencao WHERE urn=?", (item.urn,))
            versao, sinal = revalidacao.pendencia(conn, wid)
            instante = revalidacao.instante(cap["fetched_at"])
            if sinal is None or (instante is not None and instante > sinal):
                revalidacao.desmarcar_se_inalterada(self.conn, wid, versao)
            conn.commit()
            return novo, None
        finally:
            if conn.in_transaction:
                conn.rollback()
            self._svc._resolver = MemoryResolver()
            self._svc._acervo_cache = None


@sob_guarda
def renovar_nucleo(svc, conn, orcamento, dias, *, dormir=None):
    """Recaptura apenas marcas admissíveis do núcleo, uma reserva por diploma (0159)."""
    if conn is not svc.conn or conn.in_transaction:
        raise ValueError("renovação exige a conexão do serviço sem transação pendente")
    dormir = time.sleep if dormir is None else dormir
    agora = datetime.now(timezone.utc)
    pendentes = set(revalidacao.obras_pendentes(conn))
    fila = []
    for wid, itens in _nucleo_marcado(conn, svc.home).items():
        cap = repo.get_capture(conn, itens[0].capture_id)
        instante = revalidacao.instante(cap["fetched_at"])
        if wid in pendentes or instante is None or agora - instante >= timedelta(days=dias):
            fila.append((wid, itens, cap))
    fila.sort(key=lambda x: (x[2]["fetched_at"], x[0]))
    resultado = dict(status="ok", candidatas=len(fila), renovadas=[], sem_renovacao=[],
                     retencoes=[], falhas=[], adiadas=[], interrompido=None, motivo=None)

    def adiar(motivo, interrompido):
        resultado.update(interrompido=interrompido, motivo=motivo)
        resultado["adiadas"].append({"motivo": motivo})

    for wid, itens, anterior in fila:
        if svc._read_only or _offline(svc):
            adiar("offline", "offline")
            break
        try:
            exigir_planalto_0098(svc.home)
        except Unavailable as exc:
            adiar(exc.reason, "rota_desligada")
            break
        permissao = orcamento.permitir("renovacao")
        if not permissao.ok:
            adiar(permissao.motivo, "disjuntor" if permissao.motivo == "disjuntor" else "orcamento")
            break
        obra = {"work_id": wid, "capture_id_anterior": anterior["id"], "urns": [i.urn for i in itens]}
        status, desafio, retencao, novo = None, False, None, None
        captura = _ServicoRenovacao(svc, anterior, itens)
        try:
            dormir(permissao.espera_s)
            novo = _capturar(captura, itens[0])
            retencao = captura.retencao
            status = 200
        except IdentityMismatch:
            status, retencao = 200, "identidade_do_item_divergente"
        except SourceAmbiguous:
            status, retencao = 200, "resultado_ambiguo"
        except SourceUnavailable as exc:
            status, desafio, parada = _falha(exc)
            motivo = exc.reason.removeprefix("planalto:")
            if motivo in {"orcamento", "teto", "acervo_legado_sem_nova_captura"}:
                adiar(exc.reason, "orcamento" if motivo != "acervo_legado_sem_nova_captura" else "rota_desligada")
            elif parada:
                resultado["falhas"].append({**obra, "motivo": exc.reason})
                resultado.update(interrompido=parada, motivo=exc.reason)
            else:
                retencao = motivo
        finally:
            orcamento.registrar(status, desafio)
            # O registro pode abrir por percentual mesmo com resposta 200.
            # Consultar sem reservar outra requisição, inclusive no fim da fila.
            estado = orcamento._ler()
            prazo = revalidacao.instante(estado["disjuntor_ate"])
            if prazo is not None and prazo > orcamento._agora():
                if not resultado["falhas"]:
                    resultado["falhas"].append({**obra, "motivo": estado["disjuntor_motivo"]})
                resultado.update(interrompido="disjuntor",
                                 motivo=resultado["motivo"] or estado["disjuntor_motivo"])
            svc._resolver = MemoryResolver()
            svc._acervo_cache = None
        if conn.in_transaction:
            raise ValueError("captura ainda não confirmada; índice não marcado")
        if resultado["interrompido"]:
            break
        if retencao is None and captura._indexacao is not None:
            novo, retencao = captura._promover(wid)
        cid = getattr(novo, "capture_id", None)
        if retencao is None and captura._indexacao is None:
            retencao = ("resultado_ambiguo" if isinstance(novo, list) else "sem_rota" if novo is None else
                        next((m for i in itens if (m := _conferir(conn, svc.home, i, cid))), None))
        if retencao:
            for item in itens:
                _reter(conn, item, retencao, agora)
            resultado["retencoes"].append({**obra, "motivo": retencao})
            continue
        cap = repo.get_capture(conn, cid)
        if cid == anterior["id"] or cap["sha256"] == anterior["sha256"]:
            resultado["sem_renovacao"].append({**obra, "motivo": "bytes_identicos"})
            continue
        resultado["renovadas"].append({**obra, "capture_id": cid, "fetched_at": cap["fetched_at"]})
    progresso = any(resultado[k] for k in ("renovadas", "sem_renovacao", "retencoes"))
    if resultado["falhas"]:
        resultado["status"] = "parcial" if progresso else "indisponivel"
    elif resultado["adiadas"]:
        resultado["status"] = "parcial" if progresso else "adiado"
    elif resultado["retencoes"] or resultado["sem_renovacao"]:
        resultado["status"] = "parcial"
    return resultado


def carregar(svc, conn, orcamento, fase, ate=None, *, limite=None, dormir=time.sleep,
             liberar_retencoes_de_identidade=False, decisao=None) -> RelatorioCarga:
    if fase not in {"nucleo", "leis"}:
        raise ValueError("fase deve ser nucleo ou leis; decretos são sob demanda")
    if ate is not None and (fase != "leis" or isinstance(ate, bool) or not isinstance(ate, (int, float))
                            or not math.isfinite(ate) or not 0 < ate <= 1):
        raise ValueError("ate exige fase leis e fração maior que zero e até um")
    if limite is not None and (type(limite) is not int or limite < 0):
        raise ValueError("limite deve ser inteiro não negativo")
    if conn is not svc.conn or conn.in_transaction:
        raise ValueError("carga exige a conexão do serviço sem transação pendente")
    capturados = tentados = 0
    interrompido = motivo = None
    agora = datetime.now(timezone.utc)
    liberadas = ()
    if liberar_retencoes_de_identidade:
        if svc._read_only:
            raise ValueError("liberação exige home gravável")
        liberadas = liberar_retencoes_identidade(conn, svc.home, decisao, agora=agora)
    fila = [i for i in indice_federal.proximos(conn, len(_itens(conn))) if _fase(i, fase)]
    if svc._read_only:
        interrompido = motivo = "offline"
        fila = []  # Somente leitura impede inclusive a marca da retomada local.
    # Recupera todos os commits anteriores antes de consultar orçamento, retenções ou limite.
    recuperados = set()
    for item in fila:
        chave = _chave(item)
        caps = conn.execute(
            "SELECT c.id FROM capture c JOIN parsed_document pd ON pd.capture_id=c.id "  # noqa: S608 - predicado SQL interno
            "JOIN work w ON w.id=pd.work_id WHERE c.source_id='planalto' AND w.authority='federal' "
            "AND w.kind=? AND w.number=? AND w.year=? "
            f"AND {repo.recibo_tipo_valido_sql('c')} ORDER BY c.fetched_at DESC, c.id DESC",
            (chave.kind, chave.number, chave.year),
        ).fetchall()
        for cap in caps:
            falha = _conferir(conn, svc.home, item, cap[0])
            if falha is None:
                capturados += _marcar(conn, item, cap[0])
                recuperados.add(item.urn)
                break
            if falha == "adct_ausente_na_captura":
                _reter(conn, item, "adct_ausente_na_captura", agora)
                recuperados.add(item.urn)
                break
    c = cobertura(conn)
    leis_capturadas = c["carga2"].get("capturados", 0)
    pre_voo_aprovado = False
    for item in fila:
        if fase == "leis" and ate is not None:
            if "fracao" not in c["carga2"]:
                interrompido = "universo_nao_enumerado"
                break
            if leis_capturadas / c["carga2"]["total"] >= ate:
                interrompido = "ate"
                break
        if item.urn in recuperados:
            continue
        retida = conn.execute("SELECT data FROM carga_retencao WHERE urn=?", (item.urn,)).fetchone()
        if retida and agora - datetime.fromisoformat(retida[0]) < timedelta(days=7):
            continue
        if limite is not None and tentados >= limite:
            interrompido = "limite"
            break
        if not pre_voo_aprovado:
            if _offline(svc):
                interrompido = motivo = "offline"
                break
            try:
                exigir_planalto_0098(svc.home)
            except Unavailable as exc:
                interrompido, motivo = "fonte_indisponivel", exc.reason
                break
            pre_voo_aprovado = True
        permissao = orcamento.permitir("carga")
        if not permissao.ok:
            interrompido, motivo = "orcamento", permissao.motivo
            break
        tentados += 1
        status, desafio, retencao, rw = None, False, None, None
        try:
            dormir(permissao.espera_s)
            rw = _capturar(svc, item)
            status = 200
        except IdentityMismatch:
            status, retencao = 200, "identidade_do_item_divergente"
        except SourceAmbiguous:
            status, retencao = 200, "resultado_ambiguo"
        except SourceUnavailable as exc:
            status, desafio, interrompido = _falha(exc)
            motivo = exc.reason
            if interrompido is None:
                retencao = ({"IDENTIDADE_NAO_DECLARADA": "identidade_nao_declarada",
                             "pagina_base_sem_candidata": "pagina_base_sem_candidata"}.get(
                                 exc.reason.removeprefix("planalto:"), "ausente_na_fonte"))
        finally:
            orcamento.registrar(status, desafio)
        if conn.in_transaction:
            raise ValueError("captura ainda não confirmada; índice não marcado")
        if interrompido:
            break
        if retencao is None:
            if isinstance(rw, list):
                retencao = "resultado_ambiguo"
            elif rw is None:
                retencao = "sem_rota"
            else:
                retencao = _conferir(conn, svc.home, item, getattr(rw, "capture_id", None))
        if retencao:
            _reter(conn, item, retencao, agora)
        else:
            marcados = _marcar(conn, item, rw.capture_id)
            capturados += marcados
            leis_capturadas += marcados if fase == "leis" else 0
        if _constitucional(item) and rw is not None and not isinstance(rw, list):
            # Uma captura da obra atende os dois escopos, mesmo se o ADCT faltar.
            for outro in fila:
                if outro.urn == item.urn or outro.urn in recuperados or not _constitucional(outro):
                    continue
                falha = _conferir(conn, svc.home, outro, getattr(rw, "capture_id", None))
                if falha:
                    _reter(conn, outro, falha, agora)
                else:
                    capturados += _marcar(conn, outro, rw.capture_id)
                recuperados.add(outro.urn)
    c = cobertura(conn)
    parte = c["nucleo" if fase == "nucleo" else "carga2"]
    if fase == "leis" and "fracao" not in parte:
        interrompido = interrompido or "universo_nao_enumerado"
    elif interrompido != "offline" and ate is not None and parte["fracao"] >= ate:
        interrompido = "ate"
    itens = [i for i in _itens(conn) if _fase(i, fase)]
    faltam = {i.urn for i in itens if not i.capture_id or not i.capturado_em
              or _conferir(conn, svc.home, i, i.capture_id) is not None}
    retencoes = tuple(dict(r) for r in conn.execute("SELECT urn, motivo, data, tentativas FROM carga_retencao ORDER BY urn")
                     if r["urn"] in faltam)
    ausentes_nucleo = max(0, parte.get("total", 0) - parte.get("capturados", 0) - len(faltam)) if fase == "nucleo" else 0
    return RelatorioCarga(capturados, len(retencoes), len(faltam) - len(retencoes) + ausentes_nucleo,
                          interrompido, retencoes, motivo, liberadas)
