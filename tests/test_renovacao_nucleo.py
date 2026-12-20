"""9.3c: documentos e recibos sintéticos, gerados em home temporário, sem rede."""
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from freoa_verifica import acervo_semana, revalidacao
from freoa_verifica.aliases import WorkKey
from freoa_verifica.orcamento_planalto import Orcamento
from freoa_verifica.parsers.planalto import parse_planalto
from freoa_verifica.verify import SourceUnavailable
from tests.test_carga import ambiente, carga, proibido, resposta0098, semear  # noqa: F401
from tests.test_0094_renovacao import _pendencia


def documento(svc, work, quando, texto="Texto inicial.", extra=True):
    body = (f"<html><h1>LEI Nº {work.number}, DE 1 DE JANEIRO DE {work.year}</h1>"
            f"<p>Art. 1º {texto}</p>" + ("<p>Art. 2º Segundo artigo.</p>" if extra else "") + "</html>").encode()
    url = f"https://www.planalto.gov.br/ccivil_03/leis/l{work.number}.htm"
    rw = svc.indexar_obra(source_id="planalto", work_key=work, document=parse_planalto(body),
                          body=body, url=url, fetched_at=quando, work_date="2020-01-01",
                          content_type="text/html; charset=utf-8", resposta=resposta0098(body, url, quando))
    svc.conn.commit()
    return rw


def preparar(carga, svc, idade=22, n=1):
    semear(svc, n)
    antigos = []
    for item in carga._itens(svc.conn):
        rw = documento(svc, carga._chave(item), (datetime.now(timezone.utc) - timedelta(days=idade)).isoformat())
        carga._marcar(svc.conn, item, rw.capture_id)
        antigos.append(rw)
    return antigos


def renovar(carga, svc, orcamento=None):
    return carga.renovar_nucleo(svc, svc.conn, orcamento or Orcamento(svc.home / "orcamento_planalto.json"),
                               21, dormir=lambda _: None)


@pytest.mark.parametrize("pendente", [False, True])
def test_geral_separa_nucleo_antes_do_limite(carga, ambiente, monkeypatch, pendente):
    # A seleção geral usa dia civil; a amostra UTC deve anteceder o corte
    # também quando o dia UTC está à frente do dia local.
    antigos = preparar(carga, ambiente, idade=1 if pendente else 23)
    if pendente:
        _pendencia(ambiente, antigos[0].work_id, datetime.now(timezone.utc).isoformat())
    monkeypatch.setattr(ambiente, "_capture_work", proibido)
    r = ambiente.renovar_acervo(dias=21, limite=0)
    assert [o["work_id"] for o in r["nucleo_planalto"]] == [antigos[0].work_id]
    assert r["renovadas"] == r["falhas"] == r["sem_renovacao"] == []


def test_22_dias_renova_confere_commit_e_cobertura(carga, ambiente, monkeypatch):
    antigo, = preparar(carga, ambiente)
    chamadas = []

    def capturar(svc, item):
        work = carga._chave(item)
        chamadas.append(work)
        return documento(svc, work, datetime.now(timezone.utc).isoformat(), "Texto novo.")

    monkeypatch.setattr(carga, "_capturar", capturar)
    r = renovar(carga, ambiente)
    assert r["status"] == "ok" and not r["falhas"]
    assert len(r["renovadas"]) == len(chamadas) == 1
    item, = carga._itens(ambiente.conn)
    assert item.capture_id != antigo.capture_id
    assert not ambiente.conn.in_transaction
    assert carga.cobertura(ambiente.conn)["nucleo"]["capturados"] == 1
    assert ambiente._rebuild_from_db(antigo.work_key, _exact=True).capture_id == item.capture_id
    estado = json.loads((ambiente.home / "orcamento_planalto.json").read_text())
    assert estado["contadores"]["renovacao"] == 1 and estado["janela"] == [0]
    assert carga.repo.get_capture(ambiente.conn, antigo.capture_id) is not None


@pytest.mark.parametrize("tipo", ["identidade", "perda", "iguais"])
def test_retencao_e_bytes_iguais_preservam_marca_e_servida(carga, ambiente, monkeypatch, tipo):
    antigo, = preparar(carga, ambiente)
    antes = carga._itens(ambiente.conn)
    _pendencia(ambiente, antigo.work_id, datetime.now(timezone.utc).isoformat())

    def capturar(svc, item):
        work = carga._chave(item)
        if tipo == "identidade":
            from freoa_verifica.identity import IdentityMismatch
            raise IdentityMismatch("divergente")
        return documento(svc, work, datetime.now(timezone.utc).isoformat(),
                          "Texto inicial." if tipo == "iguais" else "Perdeu artigo.", extra=tipo != "perda")

    monkeypatch.setattr(carga, "_capturar", capturar)
    r = renovar(carga, ambiente)
    assert not r["renovadas"] and not r["falhas"]
    assert carga._itens(ambiente.conn) == antes
    assert ambiente._rebuild_from_db(antigo.work_key, _exact=True).capture_id == antigo.capture_id
    assert antigo.work_id in revalidacao.obras_pendentes(ambiente.conn)
    if tipo != "iguais":
        assert r["retencoes"]
        assert ambiente.conn.execute("SELECT motivo FROM carga_retencao").fetchone()
    else:
        assert r["sem_renovacao"]


@pytest.mark.parametrize("motivo", ["http_403", "http_429", "desafio_captcha"])
def test_disjuntor_abre_e_execucao_seguinte_adia(carga, ambiente, monkeypatch, motivo):
    preparar(carga, ambiente, n=2)
    antes = carga._itens(ambiente.conn)
    chamadas = []

    def falhar(*a, **kw):
        chamadas.append(1)
        raise SourceUnavailable("planalto:" + motivo)

    monkeypatch.setattr(carga, "_capturar", falhar)
    r = renovar(carga, ambiente)
    assert r["falhas"] and r["interrompido"] == "disjuntor"
    assert chamadas == [1] and carga._itens(ambiente.conn) == antes
    monkeypatch.setattr(ambiente, "_capture_work", proibido)
    r = renovar(carga, ambiente)
    assert r["status"] == "adiado" and not r["falhas"] and r["motivo"] == "disjuntor"


@pytest.mark.parametrize("offline", [True, False])
def test_prevoo_adia_sem_orcamento_nem_rede(carga, ambiente, monkeypatch, offline):
    from freoa_verifica.politica_captura import exigir_planalto_0098
    preparar(carga, ambiente)
    monkeypatch.setattr(carga, "exigir_planalto_0098", exigir_planalto_0098)
    monkeypatch.setenv("FV_OFFLINE", "1" if offline else "0")
    monkeypatch.setattr(Orcamento, "permitir", proibido)
    monkeypatch.setattr(ambiente, "_capture_work", proibido)
    r = renovar(carga, ambiente)
    assert r["status"] == "adiado" and not r["falhas"]


def test_teto_renovacao(carga, ambiente, monkeypatch):
    preparar(carga, ambiente)
    orc = Orcamento(ambiente.home / "orcamento_planalto.json")
    assert orc.permitir("renovacao").ok
    orc.registrar(200, False)
    path = ambiente.home / "orcamento_planalto.json"
    dados = json.loads(path.read_text())
    dados["contadores"]["renovacao"] = 2000
    path.write_text(json.dumps(dados), encoding="utf-8")
    monkeypatch.setattr(ambiente, "_capture_work", proibido)
    r = renovar(carga, ambiente, orc)
    assert r["status"] == "adiado" and r["interrompido"] == "orcamento"
    assert r["motivo"] == "teto_renovacao" and not r["falhas"]


@pytest.mark.parametrize("caso", ["fora", "sem_marca", "recente"])
def test_nao_abre_planalto_fora_dos_elegiveis(carga, ambiente, monkeypatch, caso):
    preparar(carga, ambiente, idade=1 if caso == "recente" else 22)
    if caso == "fora":
        ambiente.conn.execute("UPDATE indice_federal SET prioridade=1")
    elif caso == "sem_marca":
        ambiente.conn.execute("UPDATE indice_federal SET capture_id=NULL, capturado_em=NULL")
    ambiente.conn.commit()
    monkeypatch.setattr(ambiente, "_capture_work", proibido)
    monkeypatch.setattr(Orcamento, "permitir", proibido)
    assert renovar(carga, ambiente)["candidatas"] == 0


@pytest.mark.parametrize("falha", [False, True])
def test_manutencao_json_historico_e_semana(carga, ambiente, monkeypatch, falha):
    preparar(carga, ambiente)
    monkeypatch.setattr(ambiente, "revalidar_acervo", lambda **kw: {
        "status": "ok", "contagens": {"indisponivel": 0}, "obras": 0})
    monkeypatch.setattr(carga.time, "sleep", lambda _: None)
    if falha:
        def captura(*a, **kw):
            raise SourceUnavailable("planalto:http_403")
        monkeypatch.setattr(carga, "_capturar", captura)
    else:
        from freoa_verifica.politica_captura import exigir_planalto_0098
        monkeypatch.setattr(carga, "exigir_planalto_0098", exigir_planalto_0098)
        monkeypatch.setattr(ambiente, "_capture_work", proibido)
    r = ambiente.manter_acervo()
    registro = json.loads((ambiente.home / "manutencao.json").read_text())
    assert registro == r["manutencao"] and "nucleo" in registro
    assert registro["falhas"] is falha
    semana = acervo_semana.semana(ambiente.home)
    assert semana["linhas_invalidas"]["contagem"] == 0
    assert semana["dias_concluidos"] == []
    assert bool(semana["dias_com_falha"]) is falha
    if not falha:
        assert r["status"] == "adiado"


@pytest.mark.parametrize("tipo", ["nova", "iguais", "identidade", "perda", "quarentena", "compilada"])
def test_fronteira_real_de_captura_0098(carga, ambiente, monkeypatch, tipo):
    """Serviço e indexação reais; somente o conector é sintético."""
    from freoa_verifica.assistida.automatizada import config_gravar
    from freoa_verifica.connectors.guarda import ativa
    from freoa_verifica.store import blobs
    antigo, = preparar(carga, ambiente)
    config_gravar(ambiente.home, True)
    body = blobs.get_blob(antigo.sha256, home=ambiente.home)
    if tipo in {"nova", "quarentena", "compilada"}:
        body = body.replace(b"Texto inicial.", b"Texto renovado.")
    elif tipo == "identidade":
        body = body.replace(b"1, DE", b"999, DE")
    elif tipo == "perda":
        body = body.replace("<p>Art. 2º Segundo artigo.</p>".encode(), b"")
    chamadas = []
    doc = parse_planalto(body)
    if tipo == "quarentena":
        from freoa_verifica.parsers.model import Issue
        doc.issues.append(Issue("TESTE_QUARENTENA", None, "Modelo sintético retido", "document"))
    url = antigo.url.replace(".htm", "compilada.htm") if tipo == "compilada" else antigo.url

    def obter(fonte):
        assert fonte == "planalto"
        assert ativa() is not None
        chamadas.append(fonte)
        return SimpleNamespace(
            resolve=lambda key: SimpleNamespace(title="Lei sintética"),
            fetch=lambda cand: resposta0098(body, url, datetime.now(timezone.utc).isoformat()),
            parse=lambda resp: doc)

    monkeypatch.setattr(ambiente, "_get", obter)
    r = renovar(carga, ambiente)
    assert chamadas == ["planalto"]
    assert not r["falhas"]
    marca, = carga._itens(ambiente.conn)
    servida = ambiente._rebuild_from_db(antigo.work_key, _exact=True)
    if tipo == "nova":
        assert len(r["renovadas"]) == 1
        assert marca.capture_id == servida.capture_id != antigo.capture_id
    else:
        assert not r["renovadas"]
        assert marca.capture_id == servida.capture_id == antigo.capture_id
        assert r["sem_renovacao"] if tipo == "iguais" else r["retencoes"]
    assert carga.cobertura(ambiente.conn)["nucleo"]["capturados"] == 1


def test_pendencia_recente_renova_e_sinal_concorrente_permanece(carga, ambiente, monkeypatch):
    antigo, = preparar(carga, ambiente, idade=1)
    _pendencia(ambiente, antigo.work_id, antigo.fetched_at)

    def captura(svc, item):
        nova = documento(svc, antigo.work_key, datetime.now(timezone.utc).isoformat(), "Texto novo.")
        _pendencia(ambiente, antigo.work_id, (datetime.now(timezone.utc) + timedelta(days=1)).isoformat())
        return nova

    monkeypatch.setattr(carga, "_capturar", captura)
    r = renovar(carga, ambiente)
    assert len(r["renovadas"]) == 1
    assert antigo.work_id in revalidacao.obras_pendentes(ambiente.conn)


@pytest.mark.parametrize("falha_segunda_marca", [False, True])
def test_cf_adct_uma_reserva_e_duas_marcas(carga, ambiente, monkeypatch, falha_segunda_marca):
    from freoa_verifica import indice_federal
    entradas = [{"especie": "constituicao", "numero": n, "ano": 1988, "conferir": False, "rotulo": str(n)}
                for n in (None, "ADCT")]
    indice_federal.NUCLEO_TITULAR.write_text(json.dumps(entradas), encoding="utf-8")
    for n in ("None", "ADCT"):
        ambiente.conn.execute("INSERT INTO indice_federal(urn, especie, numero, ano, data, prioridade) "
                              "VALUES (?, 'constituicao', ?, 1988, '', 0)", (n, n))
    ambiente.conn.commit()
    key = WorkKey("federal", "constituicao", "1988", 1988)

    def indexar(svc, texto, quando):
        body = ("<html><h1>CONSTITUIÇÃO DA REPÚBLICA FEDERATIVA DO BRASIL DE 1988</h1>"
                f"<p>Art. 1º {texto}</p><p>ATO DAS DISPOSIÇÕES CONSTITUCIONAIS TRANSITÓRIAS</p>"
                "<p>Art. 1º Transitório.</p></html>").encode()
        url = "https://www.planalto.gov.br/ccivil_03/constituicao/constituicao.htm"
        rw = svc.indexar_obra(source_id="planalto", work_key=key, document=parse_planalto(body), body=body,
                             url=url, fetched_at=quando, content_type="text/html; charset=utf-8",
                             resposta=resposta0098(body, url, quando))
        svc.conn.commit()
        return rw

    antigo = indexar(ambiente, "Antigo.", (datetime.now(timezone.utc) - timedelta(days=22)).isoformat())
    for item in carga._itens(ambiente.conn):
        carga._marcar(ambiente.conn, item, antigo.capture_id)
    monkeypatch.setattr(carga, "_capturar", lambda svc, item: indexar(svc, "Novo.", datetime.now(timezone.utc).isoformat()))
    if falha_segunda_marca:
        antes = carga._itens(ambiente.conn)
        ambiente.conn.execute("CREATE TEMP TRIGGER negar_segunda_marca BEFORE UPDATE OF capture_id "
                              "ON indice_federal WHEN EXISTS (SELECT 1 FROM indice_federal "
                              "WHERE capture_id != OLD.capture_id) "
                              "BEGIN SELECT RAISE(ABORT, 'segunda marca negada'); END")
        with pytest.raises(sqlite3.IntegrityError, match="segunda marca negada"):
            renovar(carga, ambiente)
        assert not ambiente.conn.in_transaction
        assert carga._itens(ambiente.conn) == antes
        assert ambiente._rebuild_from_db(key, _exact=True).capture_id == antigo.capture_id
        assert carga.cobertura(ambiente.conn)["nucleo"]["capturados"] == 2
        return
    r = renovar(carga, ambiente)
    assert r["candidatas"] == len(r["renovadas"]) == 1
    novas = {i.capture_id for i in carga._itens(ambiente.conn)}
    assert len(novas) == 1 and antigo.capture_id not in novas
    estado = json.loads((ambiente.home / "orcamento_planalto.json").read_text())
    assert estado["contadores"]["renovacao"] == 1 and estado["janela"] == [0]
    assert carga.cobertura(ambiente.conn)["nucleo"]["capturados"] == 2


def test_captura_sem_commit_nao_muda_marca(carga, ambiente, monkeypatch):
    antigo, = preparar(carga, ambiente)
    antes = carga._itens(ambiente.conn)

    def captura(svc, item):
        svc.conn.execute("UPDATE work SET label='transação pendente' WHERE id=?", (antigo.work_id,))
        return antigo

    monkeypatch.setattr(carga, "_capturar", captura)
    with pytest.raises(ValueError, match="não confirmada"):
        renovar(carga, ambiente)
    ambiente.conn.rollback()
    assert carga._itens(ambiente.conn) == antes


@pytest.mark.parametrize("falha", ["orcamento", "marca", "pendencia", "commit", "conferencia", "indexacao"])
def test_falha_posterior_preserva_nucleo(carga, ambiente, monkeypatch, falha):
    """Conector sintético; captura, indexação e falhas SQLite reais (D5 r2)."""
    from freoa_verifica.assistida.automatizada import config_gravar
    from freoa_verifica.store import blobs

    antigo, = preparar(carga, ambiente)
    antes = carga._itens(ambiente.conn)
    _pendencia(ambiente, antigo.work_id, antigo.fetched_at)
    config_gravar(ambiente.home, True)
    body = blobs.get_blob(antigo.sha256, home=ambiente.home).replace(b"Texto inicial.", b"Texto novo.")
    monkeypatch.setattr(ambiente, "_get", lambda fonte: SimpleNamespace(
        resolve=lambda key: SimpleNamespace(title="Lei sintética"),
        fetch=lambda cand: resposta0098(body, antigo.url, datetime.now(timezone.utc).isoformat()),
        parse=lambda resp: parse_planalto(body)))
    orc = Orcamento(ambiente.home / "orcamento_planalto.json")
    registrar = orc.registrar
    atingida = []

    def autorizar(acao, tabela, coluna, banco, gatilho):
        negar = ((falha == "marca" and acao == sqlite3.SQLITE_UPDATE and tabela == "indice_federal")
                 or (falha == "pendencia" and acao == sqlite3.SQLITE_DELETE and tabela == "sync_state")
                 or (falha == "indexacao" and acao == sqlite3.SQLITE_INSERT and tabela == "parsed_document")
                 or (falha == "commit" and acao == sqlite3.SQLITE_TRANSACTION and tabela == "COMMIT"))
        if negar:
            atingida.append(falha)
        return sqlite3.SQLITE_DENY if negar else sqlite3.SQLITE_OK

    def registrar_com_falha(status, desafio):
        if falha == "orcamento":
            atingida.append(falha)
            raise OSError("falha sintética no orçamento")
        registrar(status, desafio)
        ambiente.conn.set_authorizer(autorizar)

    monkeypatch.setattr(orc, "registrar", registrar_com_falha)
    conferir = carga._conferir

    def conferir_com_falha(conn, home, item, cid):
        if falha == "conferencia" and cid != antigo.capture_id:
            atingida.append(falha)
            return "captura_nao_autentica"
        return conferir(conn, home, item, cid)

    monkeypatch.setattr(carga, "_conferir", conferir_com_falha)
    if falha == "indexacao":
        ambiente.conn.set_authorizer(autorizar)
    try:
        if falha == "conferencia":
            r = renovar(carga, ambiente, orc)
            assert r["retencoes"] and not r["renovadas"]
        elif falha == "indexacao":
            try:
                r = renovar(carga, ambiente, orc)
            except (sqlite3.DatabaseError, ValueError):
                pass
            else:
                assert r["falhas"] and not r["renovadas"]
        else:
            with pytest.raises((OSError, sqlite3.DatabaseError)):
                renovar(carga, ambiente, orc)
    finally:
        ambiente.conn.set_authorizer(None)
    assert atingida
    assert not ambiente.conn.in_transaction
    assert carga._itens(ambiente.conn) == antes
    assert ambiente._rebuild_from_db(antigo.work_key, _exact=True).capture_id == antigo.capture_id
    assert carga.cobertura(ambiente.conn)["nucleo"]["capturados"] == 1
    assert antigo.work_id in revalidacao.obras_pendentes(ambiente.conn)
    monkeypatch.setattr(ambiente, "_capture_work", proibido)
    geral = ambiente.renovar_acervo(dias=21)
    assert [o["work_id"] for o in geral["nucleo_planalto"]] == [antigo.work_id]
    assert geral["renovadas"] == geral["falhas"] == geral["sem_renovacao"] == []


def test_promocao_so_e_visivel_com_marca_confirmada(carga, ambiente, monkeypatch):
    antigo, = preparar(carga, ambiente)
    observacoes = []
    conferir = carga._conferir

    # Usa o nome real do banco; nenhuma conexão com o home pessoal.
    banco = next(r[2] for r in ambiente.conn.execute("PRAGMA database_list") if r[1] == "main")
    conectar = sqlite3.connect

    def observar_conn(conn, home, item, cid):
        if cid != antigo.capture_id:
            with conectar(banco) as leitor:
                leitor.row_factory = sqlite3.Row
                marca = leitor.execute("SELECT capture_id FROM indice_federal").fetchone()[0]
                servida = carga._LeituraCarga(leitor, home)._rebuild_from_db(antigo.work_key, _exact=True)
                observacoes.append((marca, servida.capture_id))
        return conferir(conn, home, item, cid)

    monkeypatch.setattr(carga, "_conferir", observar_conn)
    monkeypatch.setattr(carga, "_capturar", lambda svc, item: documento(
        svc, carga._chave(item), datetime.now(timezone.utc).isoformat(), "Novo texto."))
    r = renovar(carga, ambiente)
    assert len(r["renovadas"]) == 1
    assert observacoes
    assert set(observacoes) == {(antigo.capture_id, antigo.capture_id)}
    marca, = carga._itens(ambiente.conn)
    assert marca.capture_id != antigo.capture_id
    assert ambiente._rebuild_from_db(antigo.work_key, _exact=True).capture_id == marca.capture_id


@pytest.mark.parametrize("tipo", ["nova", "iguais", "identidade", "perda"])
@pytest.mark.parametrize("quantidade", [1, 2])
@pytest.mark.parametrize("ja_aberto", [False, True])
def test_disjuntor_percentual_na_manutencao(carga, ambiente, monkeypatch, tipo, quantidade, ja_aberto):
    """D5 r3: abertura no registro de 200 não pode aprovar o dia, nem a última obra."""
    from freoa_verifica.assistida.automatizada import config_gravar
    from freoa_verifica.store import blobs

    antigos = preparar(carga, ambiente, n=quantidade)
    antes = carga._itens(ambiente.conn)
    for antigo in antigos:
        _pendencia(ambiente, antigo.work_id, antigo.fetched_at)
    config_gravar(ambiente.home, True)
    orc = Orcamento(ambiente.home / "orcamento_planalto.json")
    for indice in range(100 if ja_aberto else 99):
        assert orc.permitir("renovacao").ok
        orc.registrar(503 if indice < 6 else 200, False)
    chamadas = []
    antigo = antigos[0]
    body = blobs.get_blob(antigo.sha256, home=ambiente.home)
    if tipo == "nova":
        body = body.replace(b"Texto inicial.", b"Texto renovado.")
    elif tipo == "identidade":
        body = body.replace(b"1, DE", b"999, DE")
    elif tipo == "perda":
        body = body.replace("<p>Art. 2º Segundo artigo.</p>".encode(), b"")

    def obter(fonte):
        assert fonte == "planalto"
        chamadas.append(fonte)
        return SimpleNamespace(
            resolve=lambda key: SimpleNamespace(title="Lei sintética"),
            fetch=lambda cand: resposta0098(body, antigo.url, datetime.now(timezone.utc).isoformat()),
            parse=lambda resp: parse_planalto(resp.body))

    monkeypatch.setattr(ambiente, "_get", obter)
    monkeypatch.setattr(ambiente, "revalidar_acervo", lambda **kw: {
        "status": "ok", "contagens": {"indisponivel": 0}, "obras": 0})
    monkeypatch.setattr(carga.time, "sleep", lambda _: None)
    r = ambiente.manter_acervo()
    estado = json.loads((ambiente.home / "orcamento_planalto.json").read_text())
    assert estado["disjuntor_motivo"] == "erro_acima_de_5_por_cento"
    assert estado["contadores"]["renovacao"] == 100
    assert estado["pendente"] is None
    assert chamadas == ([] if ja_aberto else ["planalto"])
    assert r["nucleo"]["interrompido"] == "disjuntor"
    assert bool(r["nucleo"]["falhas"]) is not ja_aberto
    assert r["manutencao"]["falhas"] is not ja_aberto
    assert r["status"] == ("adiado" if ja_aberto else "parcial")
    assert r["nucleo"]["status"] == ("adiado" if ja_aberto else "indisponivel")
    if not ja_aberto:
        assert len(r["nucleo"]["falhas"]) == 1
        assert r["nucleo"]["motivo"] == "erro_acima_de_5_por_cento"
    assert carga._itens(ambiente.conn) == antes
    for antigo in antigos:
        assert ambiente._rebuild_from_db(antigo.work_key, _exact=True).capture_id == antigo.capture_id
        assert antigo.work_id in revalidacao.obras_pendentes(ambiente.conn)
    assert json.loads((ambiente.home / "manutencao.json").read_text()) == r["manutencao"]
    semana = acervo_semana.semana(ambiente.home)
    assert semana["linhas_invalidas"]["contagem"] == 0
    assert semana["dias_concluidos"] == []
    assert bool(semana["dias_com_falha"]) is not ja_aberto
    monkeypatch.setattr(ambiente, "_get", proibido)
    seguinte = renovar(carga, ambiente)
    assert seguinte["status"] == "adiado" and not seguinte["falhas"]
