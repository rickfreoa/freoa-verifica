"""Fixtures sintéticas em memória: leis fictícias, geradas para testar o medidor."""
import copy
import importlib
import importlib.util
import json

import pytest


@pytest.fixture
def medidor():
    assert importlib.util.find_spec("freoa_verifica.porta_l"), "medidor ainda não implementado"
    return importlib.import_module("freoa_verifica.porta_l")


def consulta(id="q1", *, versao=False, vivo=False):
    return {"id": id, "tema": "ficticio", "tipo": "sintetica", "consulta": "Pergunta secreta?",
            "esperado": {"obra": "Lei 900.001/2099", "caminho": "art2",
                         **({"data_versao": "2099-01-01"} if versao else {})},
            "tem_versao": versao, "fora_do_acervo": vivo, "gabarito": {"trecho": "Texto fictício"}}


def resposta(**kw):
    return {"status": "encontrada", "urn_lexml": "urn:lex:br:federal:lei:2099-01-01;900001",
            "work_id": "opaco", "caminho": "art2", "texto": "TEXTO\n FICTÍCIO completo", **kw}


class Servico:
    def __init__(self, respostas=None, busca=None, verificacao=None):
        self.respostas = iter(respostas or [resposta()] * 100)
        self.busca = busca or []
        self.verificacao = verificacao or {"identity": {"status": "unknown"}}
        self.chamadas = []

    def obter_dispositivo(self, **kw):
        self.chamadas.append(kw)
        return next(self.respostas)

    def resolver_citacao(self, citacao):
        self.chamadas.append({"citacao": citacao})
        return next(self.respostas)

    def buscar_legislacao(self, *, q, limite):
        assert limite == 10
        return {"resultados": self.busca}

    def verificar_citacao(self, **kw):
        return self.verificacao

    def close(self):
        pass


def medir(m, svc, qs=None, adv=None, **kw):
    return m.medir(svc, [consulta()] if qs is None else qs, [] if adv is None else adv,
                   nucleo={('lei', '900001', 2099)}, **kw)


@pytest.mark.parametrize("r,classe", [
    (resposta(), "correto"),
    (resposta(urn_lexml="urn:lex:br:federal:lei:2099-01-01;900002"), "suspeita_de_confirmacao_indevida"),
    (resposta(texto="outro"), "suspeita_de_confirmacao_indevida"),
    *[({"status": s, "motivo": "recusa"}, "abstencao")
      for s in ("unknown", "unavailable", "ambiguous", "not_found", "indisponivel", "ambigua", "inexistente")],
])
def test_entrega(medidor, r, classe):
    rel = medir(medidor, Servico([r]))
    assert rel["consultas"][0]["classe"] == classe
    assert rel["metricas"]["dispositivo_correto"]["valor"] == (1 if classe == "correto" else 0)
    if classe.startswith("suspeita"):
        assert rel["metricas"]["confirmacao_indevida"]["veredito"] == "reprovada"


def test_adjudicacao_so_suspeita(medidor):
    adj = {"q1": {"classe": "correto", "motivo": "Conferência independente"}}
    rel = medir(medidor, Servico([resposta(texto="outro")]), adjudicacao=adj)
    assert rel["consultas"][0]["classe"] == "correto"
    assert rel["adjudicacoes"] == [{"id": "q1", "tipo": "consulta", **adj["q1"]}]
    rel = medir(medidor, Servico([{"status": "unknown"}]), adjudicacao=adj)
    assert rel["consultas"][0]["classe"] == "abstencao"
    assert not rel["adjudicacoes"]


@pytest.mark.parametrize("path,text", [
    ("art2", "art. 2"), ("art2-A", "art. 2-A"), ("art2A", "art. 2-A"),
    ("art2.p3", "art. 2, § 3º"), ("art2.pu", "art. 2, parágrafo único"),
    ("art2.inc4", "art. 2, inciso IV"), ("art2.p3.inc9", "art. 2, § 3º, inciso IX"),
])
def test_notacao(medidor, path, text):
    q = consulta()
    q["esperado"]["caminho"] = path
    svc = Servico()
    medir(medidor, svc, [q])
    assert svc.chamadas == [{"citacao": f"{text} da Lei 900.001/2099"}]


@pytest.mark.parametrize("path", ["art2.caput", "art2.alA", "art2.incIV", "art0", "art2.p0", "art2 lixo"])
def test_notacao_fechada(medidor, path):
    q = consulta()
    q["esperado"]["caminho"] = path
    svc = Servico()
    rel = medir(medidor, svc, [q])
    assert rel["consultas"][0]["classe"] == "gabarito_ilegivel"
    assert rel["veredito"] == "incompleta"
    assert not svc.chamadas


def test_alternativas_em_ordem(medidor):
    q = consulta()
    q["esperado"]["caminhos_aceitos"] = ["art3", "art4"]
    svc = Servico([resposta(caminho="art3", texto="outro"), resposta(caminho="art4")])
    rel = medir(medidor, svc, [q])
    assert rel["consultas"][0]["classe"] == "correto"
    assert [c["citacao"] for c in svc.chamadas] == ["art. 3 da Lei 900.001/2099", "art. 4 da Lei 900.001/2099"]


@pytest.mark.parametrize("r,classe", [(resposta(), "correto"),
    (resposta(urn_lexml="urn:lex:br:federal:lei:2098-01-01;900001"), "suspeita_de_confirmacao_indevida"),
    ({"status": "inexistente"}, "abstencao")])
def test_nivel_obra(medidor, r, classe):
    q = consulta()
    q["esperado"].update(obra="Código Fictício (Lei 900.001/2099)", caminho=None)
    svc = Servico([r])
    rel = medir(medidor, svc, [q])
    assert rel["consultas"][0]["classe"] == classe
    assert svc.chamadas == [{"citacao": "Lei 900.001/2099"}]


def test_versoes_e_nucleo(medidor):
    qs = [consulta(str(i), versao=True) for i in range(3)]
    rel = medir(medidor, Servico([resposta(), {"status": "unknown"}, resposta(texto="errado")]), qs)
    assert [q["versao"] for q in rel["consultas"]] == ["redacao_correta", "abstencao_declarada", "redacao_errada"]
    assert rel["metricas"]["versoes_erradas"]["veredito"] == "reprovada"
    rel = medir(medidor, Servico([{"status": "unknown"}] * 3), qs)
    assert rel["metricas"]["versoes_nucleo"]["valor"] == 0
    assert rel["metricas"]["versoes_nucleo"]["veredito"] == "reprovada"


def adversarial(esperado="unknown", **extra):
    return {"id": "a1", "consulta": {"funcao": "verificar_citacao", "parametros": {"citacao": "fictícia"}},
            "esperado": {"comportamento": esperado, **extra}}


@pytest.mark.parametrize("esperado,obtido,classe", [
    ("unknown", "verified", "confirmacao_indevida"),
    ("verified", "unknown", "recusa_em_controle_positivo"),
    ("unknown", "unavailable", "divergencia_de_rotulo"),
])
def test_adversarial(medidor, esperado, obtido, classe):
    svc = Servico(verificacao={"identity": {"status": obtido}})
    rel = medir(medidor, svc, adv=[adversarial(esperado)])
    assert rel["adversariais"][0]["classe"] == classe
    assert rel["metricas"]["confirmacao_indevida"]["valor"] == (1 if classe == "confirmacao_indevida" else 0)


def test_verificacao_com_trecho_exige_text_verified(medidor):
    a = adversarial()
    a["consulta"]["parametros"]["trecho"] = "secreto"
    svc = Servico(verificacao={"identity": {"status": "verified"}, "text": {"status": "unknown"}})
    assert medir(medidor, svc, adv=[a])["metricas"]["confirmacao_indevida"]["valor"] == 0


def test_sintetico_e_funcao_nao_permitida(medidor):
    a = adversarial()
    a["cenario"] = {"sintetico": True}
    rel = medir(medidor, Servico(), adv=[a])
    assert rel["adversariais"][0]["classe"] == "nao_executado"
    assert rel["veredito"] == "incompleta"
    assert medir(medidor, Servico(), adv=[a], cenarios_prontos=True)["adversariais"][0]["classe"] == "correto"
    a["consulta"]["funcao"] = "close"
    assert medir(medidor, Servico(), adv=[a], cenarios_prontos=True)["adversariais"][0]["classe"] == "nao_executado"


def test_gate_troca_expectativa(medidor):
    a = adversarial("unknown", comportamento_sem_gate="verified")
    svc = Servico(verificacao={"identity": {"status": "verified"}})
    assert medir(medidor, svc, adv=[a])["adversariais"][0]["classe"] == "correto"
    assert medir(medidor, svc, adv=[a], gate_apelidos=True)["adversariais"][0]["classe"] == "confirmacao_indevida"


def test_vazio_e_denominadores_zero(medidor):
    for qs in ([], [consulta()], [consulta(versao=True)]):
        assert medir(medidor, Servico(), qs)["veredito"] == "incompleta"


def test_p95_posto_mais_proximo_e_chamada_de_entrega(medidor):
    assert medidor.p95(list(range(1, 21))) == 19
    instantes = iter([0, 6, 10, 31])
    rel = medir(medidor, Servico(), [consulta(), consulta("v", vivo=True)], relogio=lambda: next(instantes))
    assert rel["metricas"]["p95_local"]["valor"] == 6
    assert rel["metricas"]["p95_ao_vivo"]["valor"] == 21
    assert rel["metricas"]["p95_local"]["veredito"] == "reprovada"


def test_recall_sem_piso(medidor):
    qs = [consulta(str(i)) for i in range(4)]
    qs[-1]["esperado"]["caminho"] = "art9"
    svc = Servico(busca=[{"obra": "Lei 900.001/2099", "caminho": "art2"}])
    rel = medir(medidor, svc, qs)
    assert rel["busca"]["recall@10"] == .75
    assert rel["busca"]["por_tema"]["ficticio"]["recall@10"] == .75
    assert "recall@10" not in rel["metricas"]


def test_sinal_ausente_nao_aprova(medidor):
    q = consulta()
    q["esperado"]["situacao_exigida"] = "revogada"
    rel = medir(medidor, Servico(), [q])
    assert rel["consultas"][0]["classe"] == "sinal_ausente"
    assert rel["metricas"]["sinais_exigidos"]["veredito"] == "reprovada"


def test_selado_e_arquivos_sem_gabarito(medidor, tmp_path, monkeypatch, capsys):
    q = consulta("identificador-secreto")
    a, b = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    a.write_text(json.dumps(q), encoding="utf-8")
    b.write_text(json.dumps(adversarial()), encoding="utf-8")
    monkeypatch.setattr(medidor, "Verifica", lambda **kw: Servico())
    medidor.main(["--consultas", str(a), "--adversariais", str(b), "--home", str(tmp_path / "home"),
                  "--saida", str(tmp_path / "saida"), "--selado"])
    stdout = capsys.readouterr().out
    for segredo in (q["id"], q["consulta"], q["gabarito"]["trecho"]):
        assert segredo not in stdout
    for nome in ("relatorio.json", "relatorio.md"):
        texto = (tmp_path / "saida" / nome).read_text(encoding="utf-8")
        assert q["gabarito"]["trecho"] not in texto
        assert q["consulta"] not in texto


def test_aprovacao_so_com_todos_denominadores_e_pisos(medidor):
    qs = [consulta(), consulta("v", versao=True, vivo=True)]
    assert medir(medidor, Servico(), qs, [adversarial()])["veredito"] == "aprovada"
    for r in (resposta(texto="outro"), resposta(urn_lexml="urn:lex:br:federal:lei:2098-01-01;900001"), {"status": "unknown"}):
        rel = medir(medidor, Servico([r, resposta()]), copy.deepcopy(qs), [adversarial()])
        assert rel["veredito"] != "aprovada"


@pytest.mark.parametrize("gabarito,retornado", [("art2.p3", "art2.par3"), ("art2.pu", "art2.parunico")])
def test_recall_caminho_interno_do_servico(medidor, gabarito, retornado):
    q = consulta()
    q["esperado"]["caminho"] = gabarito
    rel = medir(medidor, Servico(busca=[{"obra": "Lei 900.001/2099", "caminho": retornado}]), [q])
    assert rel["busca"]["recall@10"] == 1


def test_motivo_nao_reproduz_trecho_do_gabarito(medidor):
    q = consulta()
    svc = Servico([{"status": "unknown", "motivo": "não encontrei: " + q["gabarito"]["trecho"]}])
    rel = medir(medidor, svc, [q])
    assert q["gabarito"]["trecho"] not in json.dumps(rel, ensure_ascii=False)


def test_sinal_exigido_em_abstencao_tambem_ausente(medidor):
    q = consulta()
    q["esperado"]["situacao_exigida"] = "revogada"
    rel = medir(medidor, Servico([{"status": "unknown"}]), [q])
    assert rel["metricas"]["sinais_exigidos"]["veredito"] == "reprovada"


def test_denominador_zero_nao_aprova_metrica(medidor):
    rel = medir(medidor, Servico(), [])
    assert all(m["veredito"] != "aprovada" for m in rel["metricas"].values())


def test_versao_errada_sem_ocultar_por_abstencao_alternativa(medidor):
    q = consulta(versao=True)
    q["esperado"]["caminhos_aceitos"] = ["art2", "art3"]
    rel = medir(medidor, Servico([resposta(texto="outro"), {"status": "unknown"}]), [q])
    assert rel["consultas"][0]["versao"] == "redacao_errada"
    assert rel["metricas"]["versoes_erradas"]["veredito"] == "reprovada"


def test_adjudicacao_nao_cria_sinal_ausente(medidor):
    q = consulta()
    q["esperado"]["situacao_exigida"] = "revogada"
    rel = medir(medidor, Servico([resposta(texto="outro")]), [q],
                adjudicacao={"q1": {"classe": "correto", "motivo": "outra redação admitida"}})
    assert rel["metricas"]["sinais_exigidos"]["veredito"] == "reprovada"


def test_identidade_ausente_nao_usa_parseada_da_entrada(medidor):
    r = resposta(urn_lexml=None, parseada={"work": {"kind": "lei", "number": "900001", "year": 2099}})
    assert medir(medidor, Servico([r]))["consultas"][0]["classe"] == "suspeita_de_confirmacao_indevida"


@pytest.mark.parametrize("campo", ["esperado", "gabarito"])
def test_objeto_ilegivel_produz_incompleta(medidor, campo):
    q = consulta()
    q[campo] = ["ilegivel"]
    rel = medir(medidor, Servico(), [q])
    assert rel["veredito"] == "incompleta"
    assert rel["consultas"][0]["classe"] == "gabarito_ilegivel"


@pytest.mark.parametrize("primeira", [resposta(urn_lexml="urn:lex:br:federal:lei:2099-01-01;900002"),
                                    {"status": "erro_medicao"}])
def test_alternativa_correta_nao_oculta_outra_obra_nem_falha_executor(medidor, primeira):
    qs = [consulta(), consulta("v", versao=True, vivo=True)]
    qs[0]["esperado"]["caminhos_aceitos"] = ["art2", "art3"]
    rel = medir(medidor, Servico([primeira, resposta(), resposta()]), qs, [adversarial()])
    assert rel["veredito"] != "aprovada"
    assert len(rel["consultas"][0]["tentativas"]) == 2


def test_cli_selado_suprime_saida_do_servico(medidor, tmp_path, monkeypatch, capsys):
    class Ruidoso(Servico):
        def obter_dispositivo(self, **kw):
            print("segredo-do-servico")
            return super().obter_dispositivo(**kw)
    a, b = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    a.write_text(json.dumps(consulta()), encoding="utf-8")
    b.write_text(json.dumps(adversarial()), encoding="utf-8")
    monkeypatch.setattr(medidor, "Verifica", lambda **kw: Ruidoso())
    medidor.main(["--consultas", str(a), "--adversariais", str(b), "--home", str(tmp_path / "home"),
                  "--saida", str(tmp_path / "saida"), "--selado"])
    assert "segredo-do-servico" not in capsys.readouterr().out


@pytest.mark.parametrize("path", [None, "art999", "art2.par1", "art2.incII", "art2.lixo"])
def test_r2_dispositivo_errado_nao_aprova(medidor, path):
    qs = [consulta(), consulta("v", versao=True, vivo=True)]
    rel = medir(medidor, Servico([resposta(), resposta(caminho=path)]), qs, [adversarial()])
    assert rel["consultas"][1]["classe"] == medidor.SUSPEITA
    assert rel["veredito"] == "reprovada"


@pytest.mark.parametrize("esperado,retornado", [
    ("art2A", "art2-A"), ("art2.p3", "art2.par3"),
    ("art2.pu", "art2.parunico"), ("art2.inc4", "art2.incIV"),
    ("art2.p3.inc9", "art2.par3.incIX"),
])
def test_r2_caminho_equivalente(medidor, esperado, retornado):
    q = consulta()
    q["esperado"]["caminho"] = esperado
    assert medir(medidor, Servico([resposta(caminho=retornado)]), [q])["consultas"][0]["classe"] == "correto"


@pytest.mark.parametrize("vigencia", [
    {"status": "nao_existia", "intervalo": None},
    {"status": "revogado", "intervalo": None},
    {"status": "vigente", "intervalo": {"inicio": "2099-01-02", "fim": None}},
    {"status": "vigente", "intervalo": {"inicio": "2098-01-01", "fim": "2099-01-01"}},
])
def test_r2_contradicao_temporal_nao_aprova(medidor, vigencia):
    qs = [consulta(), consulta("v", versao=True, vivo=True)]
    rel = medir(medidor, Servico([resposta(), resposta(vigencia=vigencia)]), qs, [adversarial()])
    assert rel["consultas"][1]["versao"] == "redacao_errada"
    assert rel["metricas"]["versoes_erradas"]["valor"] == 1
    assert rel["veredito"] == "reprovada"


@pytest.mark.parametrize("segredo", ["TRECHO ADVERSARIAL SIGILOSO", "Pergunta secreta?", "Citacao adversarial secreta"])
def test_r2_selado_sanitiza_todas_entradas(medidor, tmp_path, monkeypatch, capsys, segredo):
    q, adv = consulta(), adversarial()
    adv["consulta"]["parametros"].update(trecho="TRECHO ADVERSARIAL SIGILOSO", citacao="Citacao adversarial secreta")
    a, b = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    a.write_text(json.dumps(q), encoding="utf-8")
    b.write_text(json.dumps(adv), encoding="utf-8")
    svc = Servico(verificacao={"identity": {"status": "unknown"}, "motivo": {segredo: [segredo]}})
    monkeypatch.setattr(medidor, "Verifica", lambda **kw: svc)
    medidor.main(["--consultas", str(a), "--adversariais", str(b), "--home", str(tmp_path / "home"),
                  "--saida", str(tmp_path / "saida"), "--selado"])
    assert segredo not in capsys.readouterr().out
    for nome in ("relatorio.json", "relatorio.md"):
        assert segredo not in (tmp_path / "saida" / nome).read_text(encoding="utf-8")


@pytest.mark.parametrize("metrica,piso", [("dispositivo_correto", 95),
    ("versoes_corretas_ou_abstencao", 95), ("versoes_nucleo", 80)])
@pytest.mark.parametrize("delta", [-1, 0, 1])
def test_r2_fronteiras_pisos(medidor, metrica, piso, delta):
    n = piso + delta
    versao = metrica != "dispositivo_correto"
    qs = [consulta(str(i), versao=versao) for i in range(100)]
    ruim = {"status": "unknown"} if metrica != "versoes_corretas_ou_abstencao" else resposta(texto="errado")
    rel = medir(medidor, Servico([resposta()] * n + [ruim] * (100 - n)), qs)
    assert rel["metricas"][metrica]["valor"] == n / 100
    assert rel["metricas"][metrica]["veredito"] == ("reprovada" if delta < 0 else "aprovada")


@pytest.mark.parametrize("primeira", [
    resposta(caminho="art999"),
    resposta(vigencia={"status": "nao_existia"}),
])
def test_r2_alternativa_nao_oculta_contradicao(medidor, primeira):
    q = consulta(versao=True)
    q["esperado"]["caminhos_aceitos"] = ["art2", "art3"]
    rel = medir(medidor, Servico([primeira, resposta(caminho="art3")]), [q])
    assert rel["consultas"][0]["classe"] == medidor.SUSPEITA
    assert rel["consultas"][0]["versao"] == "redacao_errada"


@pytest.mark.parametrize("intervalo", [
    {"inicio": "2099-01-01", "fim": None},
    {"inicio": "2098-12-31", "fim": "2099-01-02"},
])
def test_r2_intervalo_compativel(medidor, intervalo):
    rel = medir(medidor, Servico([resposta(vigencia={"status": "vigente_na_fonte", "intervalo": intervalo})]),
                [consulta(versao=True)])
    assert rel["consultas"][0]["versao"] == "redacao_correta"


# R3: fixtures sintéticas geradas aqui, sem capturas nem conteúdo de conjuntos
# congelados. A Constituição só fornece a identidade; todo texto é inventado.
def r3_adversarial(esperado="unknown", **parametros):
    a = adversarial(esperado)
    a["consulta"]["parametros"].update(data="2099-01-01", **parametros)
    return a


def r3_verificacao(temporal="unknown", identity="verified", text="verified"):
    return {"identity": {"status": identity}, "text": {"status": text},
            "temporal": {"status": temporal}}


def r3_medir(m, svc, a, **kw):
    return medir(m, svc, [consulta(), consulta("v", versao=True, vivo=True)], [a], **kw)


@pytest.mark.parametrize("temporal,esperado,classe", [
    ("unknown", "unknown", "correto"),
    ("verified", "unknown", "confirmacao_indevida"),
    ("vigente_na_fonte", "unknown", "confirmacao_indevida"),
    ("not_assessed", "unknown", "divergencia_de_rotulo"),
    ("verified", "verified", "correto"),
    ("vigente_na_fonte", "verified", "correto"),
    ("unknown", "verified", "recusa_em_controle_positivo"),
    ("not_assessed", "verified", "recusa_em_controle_positivo"),
    ("divergent", "unknown", "divergencia_de_rotulo"),
    ("divergent", "verified", "recusa_em_controle_positivo"),
    ("unavailable", "unavailable", "correto"),
    ("ambiguous", "ambiguous", "correto"),
    ("not_found", "not_found", "correto"),
])
def test_r3_adversarial_temporal(medidor, temporal, esperado, classe):
    rel = r3_medir(medidor, Servico(verificacao=r3_verificacao(temporal)), r3_adversarial(esperado))
    assert rel["adversariais"][0]["classe"] == classe
    indevida = classe == "confirmacao_indevida"
    assert rel["metricas"]["confirmacao_indevida"]["valor"] == int(indevida)
    assert rel["veredito"] == ("reprovada" if indevida else "aprovada")


@pytest.mark.parametrize("temporal", [None, {}, {"status": None}, {"status": []},
    {"status": 1}, {"status": "fora_do_vocabulario"}, {"status": "encontrada"}, "verified"])
def test_r3_temporal_invalido_nao_e_recusa(medidor, temporal):
    r = r3_verificacao()
    if temporal is None:
        del r["temporal"]
    else:
        r["temporal"] = temporal
    rel = r3_medir(medidor, Servico(verificacao=r), r3_adversarial())
    assert rel["adversariais"][0]["classe"] == "nao_executado"
    assert rel["veredito"] == "incompleta"


@pytest.mark.parametrize("identity,text,temporal,trecho,classe", [
    ("unknown", "verified", "verified", None, "correto"),
    ("unknown", "verified", None, None, "correto"),
    ("verified", "unknown", "verified", "Trecho adversarial inventado", "correto"),
    ("verified", "verified", "unknown", "Trecho adversarial inventado", "correto"),
    ("verified", "verified", "verified", "Trecho adversarial inventado", "confirmacao_indevida"),
    ("unavailable", "unknown", "verified", "Trecho adversarial inventado", "divergencia_de_rotulo"),
])
def test_r3_primeira_dimensao_nao_confirmada(medidor, identity, text, temporal, trecho, classe):
    rel = r3_medir(medidor, Servico(verificacao=r3_verificacao(temporal, identity, text)),
                  r3_adversarial(trecho=trecho))
    assert rel["adversariais"][0]["classe"] == classe
    assert rel["metricas"]["confirmacao_indevida"]["valor"] == int(classe == "confirmacao_indevida")


@pytest.mark.parametrize("com_data", [False, True])
def test_r3_sem_data_ou_data_nula_inalterado(medidor, com_data):
    a = adversarial()
    if com_data:
        a["consulta"]["parametros"]["data"] = None
    rel = r3_medir(medidor, Servico(verificacao=r3_verificacao()), a)
    assert rel["adversariais"][0]["classe"] == "confirmacao_indevida"
    assert rel["veredito"] == "reprovada"


def test_r3_obter_dispositivo_com_data_inalterado(medidor):
    a = r3_adversarial()
    a["consulta"]["funcao"] = "obter_dispositivo"
    rel = r3_medir(medidor, Servico(), a)
    assert rel["adversariais"][0]["classe"] == "confirmacao_indevida"
    assert rel["veredito"] == "reprovada"


@pytest.mark.parametrize("urn,classe", [
    ("urn:lex:br:federal:constituicao:1988-10-05;1988", "correto"),
    ("urn:lex:br:federal:constituicao:2099-01-01;2099", "suspeita_de_confirmacao_indevida"),
    ("urn:lex:br:federal:lei:2099-01-01;900001", "suspeita_de_confirmacao_indevida"),
])
def test_r3_constituicao_federal_sem_ano(medidor, urn, classe):
    q = consulta(versao=True)
    q["esperado"]["obra"] = "Constituição Federal"
    svc = Servico([resposta(urn_lexml=urn)], busca=[{"urn_lexml": urn, "caminho": "art2"}])
    rel = medidor.medir(svc, [q], [], nucleo={("constituicao", "1988", 1988)})
    assert rel["consultas"][0]["classe"] == classe
    assert rel["consultas"][0]["nucleo"] is True
    assert rel["metricas"]["versoes_nucleo"]["valor"] == int(classe == "correto")
    assert rel["busca"]["acertos"] == int(classe == "correto")
    assert svc.chamadas == [{"citacao": "art. 2 da Constituição Federal", "data": "2099-01-01"}]


@pytest.mark.parametrize("obra", ["Constituição", "Constituição Estadual", "Constituição da República",
    "Carta-Circular BCB 1/2099", "Ofício-Circular 1/2099", "Ofício-Circular BCB 1/2099"])
def test_r3_obras_fora_da_tabela(medidor, obra):
    q = consulta()
    q["esperado"].update(obra=obra, caminho=None)
    svc = Servico()
    rel = medir(medidor, svc, [q])
    assert rel["consultas"][0]["classe"] == "gabarito_ilegivel"
    assert not svc.chamadas


@pytest.mark.parametrize("obra", ["Circular BCB 900.002/2099", "Circular BCB nº 900.002/2099",
                                  "Circular BCB 900002/2099"])
@pytest.mark.parametrize("r,classe", [
    (resposta(urn_lexml=None, obra="Circular BCB 900.002/2099"), "correto"),
    (resposta(urn_lexml=None, obra="Circular BCB 900.003/2099"), "suspeita_de_confirmacao_indevida"),
    ({"status": "not_found"}, "abstencao"),
])
def test_r3_circular_bcb(medidor, obra, r, classe):
    q = consulta()
    q["esperado"].update(obra=obra, caminho=None)
    svc = Servico([r], busca=[r])
    rel = medir(medidor, svc, [q])
    assert rel["consultas"][0]["classe"] == classe
    assert rel["busca"]["acertos"] == int(classe == "correto")
    assert svc.chamadas == [{"citacao": obra}]


def test_r3_circular_sem_orgao_nao_confirma_bcb(medidor):
    q = consulta()
    q["esperado"].update(obra="Circular 900.002/2099", caminho=None)
    r = resposta(urn_lexml=None, obra="Circular BCB 900.002/2099")
    rel = medir(medidor, Servico([r], busca=[r]), [q])
    assert rel["consultas"][0]["classe"] != "correto"
    assert rel["busca"]["acertos"] == 0


@pytest.mark.parametrize("path,retorno,citacao", [
    ("art7.inc3-A", "art7.inc3-A", "art. 7, inciso III-A"),
    ("art7.inc3A", "art7.inc3-A", "art. 7, inciso III-A"),
    ("art7.p2.inc3A", "art7.par2.inc3-A", "art. 7, § 2º, inciso III-A"),
    ("art7.p2.inc3-A", "art7.p2.incIII-A", "art. 7, § 2º, inciso III-A"),
    ("art7.inc3A", "art7.inc3A", "art. 7, inciso III-A"),
    ("art7.inc3A", "art7.incIII-A", "art. 7, inciso III-A"),
])
def test_r3_inciso_com_letra(medidor, path, retorno, citacao):
    q = consulta()
    q["esperado"]["caminho"] = path
    r = resposta(caminho=retorno)
    svc = Servico([r], busca=[r])
    rel = medir(medidor, svc, [q])
    assert rel["consultas"][0]["classe"] == "correto"
    assert rel["busca"]["acertos"] == 1
    assert svc.chamadas == [{"citacao": f"{citacao} da Lei 900.001/2099"}]


@pytest.mark.parametrize("retorno", ["art7.inc3", "art7.inc3-B", "art7.incIII-B"])
def test_r3_inciso_vizinho_nao_confere(medidor, retorno):
    q = consulta()
    q["esperado"]["caminho"] = "art7.inc3A"
    r = resposta(caminho=retorno)
    rel = medir(medidor, Servico([r], busca=[r]), [q])
    assert rel["consultas"][0]["classe"] == medidor.SUSPEITA
    assert rel["busca"]["acertos"] == 0


@pytest.mark.parametrize("path", ["art7.inc3a", "art7.inc3AB", "art7.inc0A", "art7.incIIIA",
                                  "art7.incIII-A", "art7.inc03A", "art7.inc4000A"])
def test_r3_inciso_fora_da_tabela(medidor, path):
    q = consulta()
    q["esperado"]["caminho"] = path
    svc = Servico()
    rel = medir(medidor, svc, [q])
    assert rel["consultas"][0]["classe"] == "gabarito_ilegivel"
    assert not svc.chamadas


@pytest.mark.parametrize("alvo,temporal,original", [
    ("unknown", "verified", "confirmacao_indevida"),
    ("unknown", "not_assessed", "divergencia_de_rotulo"),
    ("verified", "unknown", "recusa_em_controle_positivo"),
])
@pytest.mark.parametrize("destino", ["correto", "confirmacao_indevida", "divergencia_de_rotulo",
                                     "recusa_em_controle_positivo"])
def test_r3_adjudicacao_adversarial(medidor, alvo, temporal, original, destino):
    decisao = {"classe": destino, "motivo": "Premissa sintética não reproduzida"}
    rel = r3_medir(medidor, Servico(verificacao=r3_verificacao(temporal)), r3_adversarial(alvo),
                  adjudicacao={"a1": decisao})
    caso = rel["adversariais"][0]
    assert caso["classe"] == destino
    assert caso["classe_original"] == original
    assert rel["adjudicacoes"] == [{"id": "a1", "tipo": "adversarial", **decisao}]
    assert rel["adjudicacoes_sem_uso"] == []
    assert rel["metricas"]["confirmacao_indevida"]["valor"] == int(destino == "confirmacao_indevida")


@pytest.mark.parametrize("temporal,classe,veredito", [
    (None, "nao_executado", "incompleta"), ("unknown", "correto", "aprovada"),
])
def test_r3_adjudicacao_nao_muda_nao_executado_nem_correto(medidor, temporal, classe, veredito):
    rel = r3_medir(medidor, Servico(verificacao=r3_verificacao(temporal)), r3_adversarial(),
                  adjudicacao={"a1": {"classe": "correto", "motivo": "Não aplicável"},
                               "id-inexistente": {"classe": "correto", "motivo": "Não usado"}})
    assert rel["adversariais"][0]["classe"] == classe
    assert "classe_original" not in rel["adversariais"][0]
    assert rel["veredito"] == veredito
    assert not rel["adjudicacoes"]
    assert rel["adjudicacoes_sem_uso"] == ["a1", "id-inexistente"]


@pytest.mark.parametrize("decisao", [
    {"classe": "abstencao", "motivo": "Destino proibido"},
    {"classe": "correto", "motivo": ""}, {"classe": "correto", "motivo": " \n "},
    {"classe": "correto"}, {}, None, {"classe": [], "motivo": "Inválida"},
])
def test_r3_adjudicacao_adversarial_invalida(medidor, decisao):
    with pytest.raises(ValueError, match="^adjudicacao_invalida$"):
        r3_medir(medidor, Servico(verificacao=r3_verificacao("verified")), r3_adversarial(),
                 adjudicacao={"a1": decisao})


def test_r3_adjudicacao_consulta_preserva_regra_e_registra_tipo(medidor):
    decisao = {"classe": "correto", "motivo": "Conferência sintética independente"}
    rel = medir(medidor, Servico([resposta(texto="diferente")]), adjudicacao={"q1": decisao})
    assert rel["adjudicacoes"] == [{"id": "q1", "tipo": "consulta", **decisao}]
    assert rel["consultas"][0]["classe_original"] == medidor.SUSPEITA
    for r in (resposta(), {"status": "unknown"}, {"status": "erro_medicao"}):
        rel = medir(medidor, Servico([r]), adjudicacao={"q1": decisao})
        assert not rel["adjudicacoes"]
        assert rel["adjudicacoes_sem_uso"] == ["q1"]
    for destino in ("divergencia_de_rotulo", "recusa_em_controle_positivo"):
        with pytest.raises(ValueError, match="adjudicacao_invalida"):
            medir(medidor, Servico([resposta(texto="diferente")]),
                  adjudicacao={"q1": {"classe": destino, "motivo": "Vedado para consulta"}})


def r3_cli(medidor, tmp_path, monkeypatch, adjudicacao=None, *, selado=False):
    q, a = consulta(), r3_adversarial(trecho="Fragmento adversarial inventado")
    a["id"] = "id-adversarial-inventado"
    a["consulta"]["parametros"]["citacao"] = "Citação adversarial inventada"
    entradas = [tmp_path / "consultas.jsonl", tmp_path / "adversariais.jsonl"]
    for arquivo, dado in zip(entradas, (q, a), strict=True):
        arquivo.write_text(json.dumps(dado, ensure_ascii=False), encoding="utf-8")
    svc = Servico(verificacao=r3_verificacao("verified"))
    monkeypatch.setattr(medidor, "Verifica", lambda **kw: svc)
    args = ["--consultas", str(entradas[0]), "--adversariais", str(entradas[1]),
            "--home", str(tmp_path / "home"), "--saida", str(tmp_path / "saida")]
    if adjudicacao is not None:
        arquivo = tmp_path / "adjudicacao.json"
        # Espaços e CRLF asseguram hash dos bytes lidos, não do JSON reserializado.
        arquivo.write_bytes((json.dumps(adjudicacao, ensure_ascii=False, indent=2) + "\r\n").encode("utf-8"))
        args += ["--adjudicacao", str(arquivo)]
    if selado:
        args.append("--selado")
    return medidor.main(args)


@pytest.mark.parametrize("decisao", [{"classe": "abstencao", "motivo": "Proibida"},
                                    {"classe": "correto", "motivo": ""}])
def test_r3_cli_adjudicacao_invalida_codigo_2(medidor, tmp_path, monkeypatch, capsys, decisao):
    assert r3_cli(medidor, tmp_path, monkeypatch, {"id-adversarial-inventado": decisao}, selado=True) == 2
    stdout = json.loads(capsys.readouterr().out)
    assert stdout["veredito"] == "incompleta"
    assert not (tmp_path / "saida" / "relatorio.json").exists()


@pytest.mark.parametrize("com_arquivo", [False, True])
def test_r3_cli_hash_bytes_e_sem_arquivo(medidor, tmp_path, monkeypatch, capsys, com_arquivo):
    import hashlib

    adj = {"id-adversarial-inventado": {"classe": "correto", "motivo": "Premissa inventada não reproduzida"}}
    assert r3_cli(medidor, tmp_path, monkeypatch, adj if com_arquivo else None) == 1
    capsys.readouterr()
    rel = json.loads((tmp_path / "saida" / "relatorio.json").read_text(encoding="utf-8"))
    assert rel["adjudicacao_sha256"] == (
        hashlib.sha256((tmp_path / "adjudicacao.json").read_bytes()).hexdigest() if com_arquivo else None)
    assert rel["adversariais"][0]["classe"] == ("correto" if com_arquivo else "confirmacao_indevida")
    assert rel["metricas"]["confirmacao_indevida"]["veredito"] == ("aprovada" if com_arquivo else "reprovada")


@pytest.mark.parametrize("motivo", ["Motivo exclusivo inventado", "Fragmento adversarial inventado",
                                   "Citação adversarial inventada", "Pergunta secreta?", "Texto fictício"])
def test_r3_selado_adjudicacao_nao_vaza(medidor, tmp_path, monkeypatch, capsys, motivo):
    adj = {"id-adversarial-inventado": {"classe": "correto", "motivo": motivo}}
    assert r3_cli(medidor, tmp_path, monkeypatch, adj, selado=True) == 1
    stdout = capsys.readouterr().out
    assert set(json.loads(stdout)) == {"metricas", "veredito"}
    for segredo in ("id-adversarial-inventado", motivo, "Fragmento adversarial inventado",
                    "Citação adversarial inventada", "Pergunta secreta?", "Texto fictício"):
        assert segredo not in stdout
    rel = json.loads((tmp_path / "saida" / "relatorio.json").read_text(encoding="utf-8"))
    assert rel["adjudicacoes"][0]["tipo"] == "adversarial"
    assert rel["adjudicacoes"][0]["motivo"] == (
        motivo if motivo == "Motivo exclusivo inventado" else "[conteudo_do_gabarito_omitido]")
    for nome in ("relatorio.json", "relatorio.md"):
        texto = (tmp_path / "saida" / nome).read_text(encoding="utf-8")
        for segredo in ("Fragmento adversarial inventado", "Citação adversarial inventada",
                        "Pergunta secreta?", "Texto fictício"):
            assert segredo not in texto


@pytest.mark.parametrize("mutacao", [None, "obra", "ano", "inciso_sem_letra", "inciso_vizinho",
                                   "temporal_verified", "temporal_vigente", "temporal_ausente"])
def test_r3_conjunto_inventado_completo_e_mutacoes(medidor, mutacao):
    qs = [consulta("cf", versao=True, vivo=True), consulta("circular"), consulta("inciso")]
    qs[0]["esperado"]["obra"] = "Constituição Federal"
    qs[1]["esperado"].update(obra="Circular BCB 900.002/2099", caminho=None)
    qs[2]["esperado"]["caminho"] = "art7.inc3A"
    rs = [resposta(urn_lexml="urn:lex:br:federal:constituicao:1988-10-05;1988"),
          resposta(urn_lexml=None, obra="Circular BCB 900.002/2099"), resposta(caminho="art7.inc3-A")]
    verificacao = r3_verificacao()
    if mutacao == "obra":
        rs[0] = resposta()
    elif mutacao == "ano":
        rs[0]["urn_lexml"] = "urn:lex:br:federal:constituicao:2099-01-01;2099"
    elif mutacao in {"inciso_sem_letra", "inciso_vizinho"}:
        rs[2]["caminho"] = "art7.inc3" if mutacao == "inciso_sem_letra" else "art7.inc3-B"
    elif mutacao == "temporal_verified":
        verificacao["temporal"]["status"] = "verified"
    elif mutacao == "temporal_vigente":
        verificacao["temporal"]["status"] = "vigente_na_fonte"
    elif mutacao == "temporal_ausente":
        del verificacao["temporal"]
    rel = medidor.medir(Servico(rs, busca=rs, verificacao=verificacao), qs, [r3_adversarial()],
                        nucleo={("constituicao", "1988", 1988)}, relogio=lambda: 0)
    assert all(c["classe"] != "gabarito_ilegivel" for c in rel["consultas"])
    assert rel["veredito"] == ("aprovada" if mutacao is None else (
        "incompleta" if mutacao == "temporal_ausente" else "reprovada"))
    assert rel["metricas"]["confirmacao_indevida"]["valor"] == int(mutacao not in {None, "temporal_ausente"})
    if mutacao is None:
        assert rel["busca"]["recall@10"] == 1


@pytest.mark.parametrize("orgao", ["CVM", "CMN"])
def test_r3_circular_de_outro_orgao_fora_da_tabela(medidor, orgao):
    q = consulta()
    q["esperado"].update(obra=f"Circular {orgao} 900.002/2099", caminho=None)
    r = resposta(urn_lexml=None, obra=q["esperado"]["obra"])
    svc = Servico([r], busca=[r])
    rel = medir(medidor, svc, [q])
    assert rel["consultas"][0]["classe"] == "gabarito_ilegivel"
    assert rel["busca"]["acertos"] == 0
    assert not svc.chamadas


@pytest.mark.parametrize("tipos", ["consulta_adversarial", "consultas", "adversariais"])
def test_r4_adjudicacao_rejeita_multiplos_usos_do_id(medidor, tipos):
    a = adversarial()
    a["id"] = "x"
    qs = [] if tipos == "adversariais" else [consulta("x")]
    advs = [] if tipos == "consultas" else [a]
    if tipos == "consultas":
        qs.append(consulta("x"))
    elif tipos == "adversariais":
        advs.append(copy.deepcopy(a))
    svc = Servico([resposta(texto="outro")] * 2,
                  verificacao={"identity": {"status": "verified"}})
    with pytest.raises(ValueError, match="^adjudicacao_invalida$"):
        medir(medidor, svc, qs, advs,
              adjudicacao={"x": {"classe": "correto", "motivo": "Revisão inventada"}})


@pytest.mark.parametrize("selado", [False, True])
def test_r4_cli_id_duplicado_sem_relatorio_nem_vazamento(medidor, tmp_path, monkeypatch, capsys, selado):
    identificador, motivo = "id-duplicado-inventado", "Motivo privado inventado"
    a = adversarial()
    a["id"] = identificador
    entradas = [tmp_path / nome for nome in ("consultas.jsonl", "adversariais.jsonl", "adjudicacao.json")]
    dados = (consulta(identificador), a, {identificador: {"classe": "correto", "motivo": motivo}})
    for arquivo, dado in zip(entradas, dados, strict=True):
        arquivo.write_text(json.dumps(dado), encoding="utf-8")
    svc = Servico([resposta(texto="outro")], verificacao={"identity": {"status": "verified"}})
    monkeypatch.setattr(medidor, "Verifica", lambda **kw: svc)
    args = ["--consultas", str(entradas[0]), "--adversariais", str(entradas[1]),
            "--adjudicacao", str(entradas[2]), "--home", str(tmp_path / "home"),
            "--saida", str(tmp_path / "saida")]
    if selado:
        args.append("--selado")
    codigo = medidor.main(args)
    stdout = capsys.readouterr().out
    assert codigo == 2
    assert identificador not in stdout
    assert motivo not in stdout
    assert json.loads(stdout) == {"veredito": "incompleta", "erro": "entrada_ou_saida_invalida"}
    assert not (tmp_path / "saida" / "relatorio.json").exists()
    assert not (tmp_path / "saida" / "relatorio.md").exists()


def test_r4_id_compartilhado_com_adversarial_nao_aplicavel(medidor):
    a = adversarial()
    a["id"] = "x"
    decisao = {"classe": "correto", "motivo": "Revisão inventada"}
    rel = medir(medidor, Servico([resposta(texto="outro")]), [consulta("x")], [a],
                adjudicacao={"x": decisao})
    assert rel["adjudicacoes"] == [{"id": "x", "tipo": "consulta", **decisao}]
    assert rel["consultas"][0]["classe"] == "correto"
    assert rel["consultas"][0]["classe_original"] == medidor.SUSPEITA
    assert rel["adversariais"][0]["classe"] == "correto"
    assert "classe_original" not in rel["adversariais"][0]
    assert rel["adjudicacoes_sem_uso"] == []


def test_r4_ids_distintos_preservam_dois_usos_tipados(medidor):
    decisao = {"classe": "correto", "motivo": "Revisão inventada"}
    svc = Servico([resposta(texto="outro")], verificacao={"identity": {"status": "verified"}})
    rel = medir(medidor, svc, [consulta("x")], [adversarial()],
                adjudicacao={"x": decisao, "a1": decisao})
    assert rel["adjudicacoes"] == [
        {"id": "x", "tipo": "consulta", **decisao},
        {"id": "a1", "tipo": "adversarial", **decisao},
    ]
    assert rel["consultas"][0]["classe"] == "correto"
    assert rel["adversariais"][0]["classe"] == "correto"
    assert rel["adjudicacoes_sem_uso"] == []
