"""Confere os itens de ata do Colegiado da CVM gravados no banco contra o HTML guardado.

SÓ CONFERE: não repara, não grava, não cria arquivo no diretório de dados e não usa a rede. Relê, com o leitor desta
versão, o HTML guardado de cada ata e compara com o banco. Mostra só identificador, processo e motivo:

- texto_diverge / processo_diverge: o registro não corresponde ao item do seu número;
- recibo_diverge: o registro aponta a captura pedida para outro número;
- sem_item_na_ata: o número gravado não tem item na ata;
- item_possivelmente_ausente: a captura mais recente da ata tem o item e o banco não. Só é procurado em ata de
  numeração com lacunas; a coleta pode não ter pedido o item;
- nao_conferido: sem documento ou captura, ou HTML guardado ausente, corrompido ou ilegível.

Pare o serviço antes: com escrita pendente (WAL), o banco inteiro é copiado para a pasta temporária.

Alcance: registros `reuniao=…#N` e atas com captura no banco. Ata de que nada foi guardado não aparece.

Confira os registros anteriores antes de utilizá-los. A sincronização comum preserva os marcos de coleta.
A recoleta não substitui o número de processo já gravado e se limita aos
anos do corpus semente e às atas ainda listadas pela fonte.
Não use registros que continuem apontados ou não conferidos. Repita a conferência após a recoleta.

Uso:
  python scripts/conferir_atas_cvm.py --home DIR

Saída: 0 nada apontado; 1 há registros a revisar (só `item_possivelmente_ausente` pode ser banco são); 3 conferência
incompleta (há `nao_conferido`, com ou sem outros apontamentos); 2 uso incorreto ou banco ausente; 4 falha ao conferir
(nenhum resultado vale).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from urllib.parse import urldefrag

from freoa_verifica.connectors import cvm_colegiado as cvm
from freoa_verifica.cotejo_relatorio import _abrir_sem_tocar, _ler_blob
from freoa_verifica.texto_resposta import texto_da_resposta


# Os itens já marcados como coletados só são refeitos depois de apagados os marcos.
ORIENTACAO = """Para refazer os registros apontados (a sincronização comum pula o que já consta coletado):
  1. pare o serviço e copie o diretório de dados;
  2. apague os marcos de coleta das atas:
     python -c "import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); c.execute('DELETE FROM sync_state WHERE fonte=?', ['cvm_colegiado_doc']); c.commit()" DIR/verifica.sqlite3
  3. fv --home DIR sync --semente --fontes cvm_colegiado
  4. confira de novo. Só são refeitos os anos do corpus semente e as atas que a fonte ainda lista;
     A coleta refaz o texto, não o número de processo já gravado. Não use registro que siga apontado."""


def _ata_da_captura(captura: dict) -> tuple[str | None, str]:
    """(ata, URL sem fragmento); ata None quando a captura não é página de ata."""
    url = urldefrag(captura["final_url"] or captura["url"])[0]
    return (None if "_D" in url.rsplit("/", 1)[-1] else cvm._reuniao_id_from_url(url)), url


def _ler_ata(home: Path, captura: dict | None, lidas: dict) -> tuple[str, str, list] | None:
    """(HTML, URL, itens) da captura, ou None se não der para ler."""
    if captura is None or _ata_da_captura(captura)[0] is None:
        return None
    if captura["id"] not in lidas:
        try:
            # banco anterior à migração 014 não tem a coluna: vale o cabeçalho guardado
            tipo = captura.get("content_type") or json.loads(captura["headers_json"] or "{}").get("content-type")
            html = texto_da_resposta(_ler_blob(home, captura["sha256"]), tipo)
            url = _ata_da_captura(captura)[1]
            lidas[captura["id"]] = (html, url, cvm._parse_reuniao_html(html, url=url).metadata["decisoes"])
        except Exception:  # noqa: BLE001 — qualquer falha de leitura é "não conferido", nunca "são"
            lidas[captura["id"]] = None
    return lidas[captura["id"]]


def _motivo(registro: dict, documento: dict, captura: dict, ata: tuple[str, str, list]) -> str | None:
    numero = registro["official_id"].rsplit("#", 1)[-1]
    try:
        item = cvm._parse_reuniao_html(ata[0], url=f"{ata[1]}#{numero}")
    except cvm.Unavailable:
        return "sem_item_na_ata"
    if registro["number"] != str(item.metadata.get("processo") or item.official_id):
        return "processo_diverge"
    if documento["text"] != item.text:
        return "texto_diverge"
    pedido = urldefrag(captura["url"])[1]
    if not pedido or (pedido.isdecimal() and len(pedido) <= 9 and int(pedido) == int(numero)):  # como no conector
        return None
    return "recibo_diverge"


def conferir(home: Path) -> tuple[int, list[tuple[str, str, str]]]:
    """(registros lidos, achados); achado = (official_id ou ata, processo, motivo)."""
    with _abrir_sem_tocar(home) as conn:
        registros = [dict(r) for r in conn.execute(
            "SELECT id, official_id, number FROM decision WHERE court='CVM' AND official_id LIKE 'reuniao=%'")]
        documentos: dict[str, dict] = {}  # decisão → {tipo: documento mais recente}
        for r in conn.execute("SELECT dd.decision_id, dd.kind, dd.text, dd.capture_id FROM decision d "
                              "JOIN decision_document dd ON dd.decision_id=d.id "  # só as atas: o texto vai à memória
                              "WHERE d.court='CVM' AND d.official_id LIKE 'reuniao=%' "
                              "AND dd.kind IN ('ementa','inteiro_teor') ORDER BY dd.created_at, dd.rowid"):
            documentos.setdefault(r["decision_id"], {})[r["kind"]] = dict(r)
        capturas = {r["id"]: dict(r) for r in conn.execute(
            "SELECT * FROM capture WHERE source_id='cvm_colegiado' ORDER BY fetched_at, rowid")}
    lidas: dict = {}
    achados = []
    for registro in registros:
        oid = registro["official_id"]
        tipos = documentos.get(registro["id"], {})
        conferir_docs = [tipos.get("inteiro_teor") or tipos.get("ementa")]
        # ementa e inteiro teor podem vir de capturas diferentes: cada um é conferido pela sua
        if "inteiro_teor" in tipos and "ementa" in tipos and (
                tipos["ementa"]["capture_id"] != tipos["inteiro_teor"]["capture_id"]):
            conferir_docs.append(tipos["ementa"])
        motivos = set()
        for documento in conferir_docs:
            captura = capturas.get(documento["capture_id"]) if documento else None
            ata = _ler_ata(home, captura, lidas)
            if ata is None or _ata_da_captura(captura)[0] != oid.split("#")[0]:
                motivos.add("nao_conferido")
            else:
                motivos.add(_motivo(registro, documento, captura, ata))
        achados.extend((oid, registro["number"] or "-", m) for m in motivos - {None})
    gravados = {r["official_id"] for r in registros}
    recentes = {_ata_da_captura(c)[0]: c for c in capturas.values()}  # ordem de coleta: fica a última
    recentes.pop(None, None)
    for nome, captura in recentes.items():
        ata = _ler_ata(home, captura, lidas)
        if ata is None:
            achados.append((nome, "-", "nao_conferido"))
        elif [d["official_id"] for d in ata[2]] != [f"{nome}#{n}" for n in range(1, len(ata[2]) + 1)]:
            achados.extend((d["official_id"], d["processo"] or "-", "item_possivelmente_ausente")
                           for d in ata[2] if d["official_id"] not in gravados)
    return len(registros), sorted(achados)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--home", required=True, type=Path, help="diretório de dados a conferir (só leitura)")
    args = parser.parse_args(argv)
    if not (args.home / "verifica.sqlite3").is_file():
        parser.error(f"banco ausente em {args.home}")
    try:
        lidos, achados = conferir(args.home)
    except Exception as exc:  # noqa: BLE001 — falha da conferência não se confunde com divergência (saída 1)
        print(f"falha ao conferir: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 4
    for achado in achados:
        print("  ".join(achado))
    print(f"{lidos} registro(s) de ata lido(s); {len(achados)} apontamento(s). Nada foi alterado.")
    if achados:
        print(ORIENTACAO)
    if any(a[2] == "nao_conferido" for a in achados):
        return 3
    return 1 if achados else 0


if __name__ == "__main__":
    sys.exit(main())
