"""Inventário dos leitores SQL de captura, por direção e função."""
from __future__ import annotations

import ast
from collections import Counter
from functools import cache
from pathlib import Path
import re
from textwrap import dedent

import pytest

# lê o código-fonte do checkout; fora da seleção da wheel
pytestmark = pytest.mark.repositorio


RAIZ = Path(__file__).resolve().parents[1] / "freoa_verifica"
PADRAO = re.compile(r"\b(?:FROM|JOIN)\s+(?:\w+\.)?capture\b", re.I)

# Arquivo, função, classe, ocorrências, prova ou justificativa.
INVENTARIO = [
    ("acervo.py", "envelhecimento", "seleciona", 1, "test_envelhecimento_seleciona_recibo_elegivel"),
    ("assistida/indicacao.py", "cobertura", "seleciona", 4, "test_leitores_consideram_recibo_valido"),
    ("bateria.py", "_fontes", "contagem", 4, "Diagnóstico agregado por fonte, sem campo de recibo ou decisão de estado."),
    ("bateria.py", "_blobs", "restringe", 1, "test_restricoes_preservam_capturas"),
    ("bateria.py", "coletar", "restringe", 1, "test_restricoes_preservam_capturas"),
    ("carga.py", "carregar", "seleciona", 1, "test_leitor_seleciona_recibo_elegivel"),
    ("connectors/camara_descoberta.py", "validar_acervo", "restringe", 1, "test_conferencia_camara_considera_tipos"),
    ("connectors/stj.py", "_sync", "seleciona", 1, "test_fila_conector_considera_recibo_elegivel"),
    ("connectors/stj.py", "_ler_indice", "restringe", 2, "test_proveniencia_considera_todos_os_recibos"),
    ("connectors/stj.py", "_conferir_obtencao", "restringe", 1, "test_proveniencia_considera_todos_os_recibos"),
    ("cotejo_relatorio.py", "_principal", "seleciona", 1, "test_leitor_seleciona_recibo_elegivel"),
    ("cotejo_relatorio.py", "_itens", "seleciona", 1, "test_leitor_seleciona_recibo_elegivel"),
    ("derivados.py", "<module>", "restringe", 1, "test_restricoes_preservam_capturas"),
    ("derivados.py", "reindexar_fts", "seleciona", 1, "test_leitor_seleciona_recibo_elegivel"),
    ("derivados.py", "reprocessar_pasta", "restringe", 1, "test_restricoes_preservam_capturas"),
    ("revalidacao.py", "_obras_elegiveis", "seleciona", 1, "test_leitores_consideram_recibo_valido"),
    ("semente.py", "sync_stf", "identidade", 1, "Lê por ID o recibo recém-gravado por _index_candidate_juris para o checkpoint."),
    ("service.py", "_resposta_camara", "restringe", 1, "test_conferencia_camara_considera_tipos"),
    ("service.py", "_acervo_ate_planalto", "seleciona", 1, "test_leitor_seleciona_recibo_elegivel"),
    ("service.py", "reprocessar_capturas", "seleciona", 1, "test_reprocessamento_considera_recibo_elegivel"),
    ("service.py", "reparar_identidades", "seleciona", 2, "test_reparo_seleciona_recibo_valido"),
    ("service.py", "_obras_do_item", "seleciona", 1, "test_leitores_consideram_recibo_valido"),
    ("service.py", "_obter_dispositivo", "restringe", 1, "test_dispositivo_confere_presenca_de_fonte"),
    ("service.py", "_promover_sem_ano", "seleciona", 1, "test_promocao_seleciona_recibo_valido"),
    ("service.py", "_decision_evidence_rows", "seleciona", 1, "test_julgados_consideram_recibo_valido"),
    ("service.py", "_ev_captura", "seleciona", 1, "test_campos_evidencia_selecionam_recibo_valido"),
    ("service.py", "_julgados_locais", "seleciona", 1, "test_julgados_consideram_recibo_valido"),
    ("service.py", "_acervo_do_tribunal", "seleciona", 1, "test_recorte_tribunal_seleciona_recibo_elegivel"),
    ("service.py", "_registro_com_vinculo_vetado", "restringe", 4, "test_registro_considera_recibo_permitido_valido"),
    ("service.py", "_url_do_recibo", "seleciona", 1, "test_julgados_consideram_recibo_valido"),
    ("service.py", "obter_evidencia", "restringe", 1, "test_obra_requer_recibo_elegivel"),
    ("service.py", "_capacidade_e_recorte", "seleciona", 1, "test_leitor_seleciona_recibo_elegivel"),
    ("service.py", "renovar_acervo", "seleciona", 2, "test_renovacao_seleciona_recibo_elegivel"),
    ("situacao.py", "carregar", "seleciona", 1, "test_leitores_consideram_recibo_valido"),
    ("snapshot.py", "_cobertura", "seleciona", 1, "test_cobertura_seleciona_recibo_elegivel"),
    ("snapshot.py", "_sem_recibo_vetado", "restringe", 1, "test_leitores_consideram_recibo_valido"),
    ("snapshot.py", "_restore_stj_ementas", "portao", 1, "snapshot_recibo_tipo_invalido; test_snapshot_com_recibo_fora_do_tipo_e_recusado"),
    ("snapshot.py", "export_snapshot", "portao", 8, "snapshot_recibo_tipo_invalido; test_exportacao_requer_recibos_elegiveis"),
    ("snapshot.py", "_merge_attach", "portao", 6, "snapshot_recibo_tipo_invalido; test_snapshot_com_recibo_fora_do_tipo_e_recusado"),
    ("snapshot.py", "snapshot_info", "contagem", 1, "Total diagnóstico do banco, sem seleção de recibo nem decisão de estado."),
    ("snapshot_recorte.py", "_fechamento", "restringe", 1, "test_restricoes_preservam_capturas"),
    ("snapshot_recorte.py", "_campos_manifesto", "restringe", 5, "test_restricoes_preservam_capturas"),
    ("snapshot_recorte.py", "filtros", "restringe", 4, "test_restricoes_preservam_capturas"),
    ("snapshot_recorte.py", "conferir_recorte", "restringe", 1, "test_restricoes_preservam_capturas"),
    ("store/repo.py", "save_capture", "identidade", 2, "Escritor: confere vínculo assistido e identidade da linha gravada por chave exata."),
    ("store/repo.py", "get_capture", "seleciona", 1, "test_leitor_seleciona_recibo_elegivel"),
    ("store/repo.py", "search_redactions", "seleciona", 1, "test_leitores_consideram_recibo_valido"),
    ("store/repo.py", "marcas_em_memoria", "restringe", 1, "test_marca_temporaria_considera_tipo_do_recibo"),
    ("store/repo.py", "decisions_by_number", "seleciona", 1, "test_consulta_julgado_preserva_linha_sem_url"),
    ("store/repo.py", "search_local_decisions", "seleciona", 1, "test_consulta_julgado_preserva_linha_sem_url"),
    ("store/repo.py", "persist_parsed_document", "restringe", 1, "test_restricoes_preservam_capturas"),
    ("store/repo.py", "captures_for_work", "seleciona", 1, "test_obra_requer_recibo_elegivel"),
    ("store/repo.py", "avaliar_monotonia", "seleciona", 1, "test_leitor_seleciona_recibo_elegivel"),
    ("verify.py", "populate_from_parsed", "seleciona", 4, "test_corte_interno_seleciona_recibo_valido"),
]


@cache
def levantar():
    encontrados, fontes = Counter(), {}
    for path in sorted(RAIZ.rglob("*.py")):
        relativo = path.relative_to(RAIZ).as_posix()
        if relativo.startswith("store/migrations/"):
            continue
        source = path.read_text(encoding="utf-8-sig")

        class Leitores(ast.NodeVisitor):
            funcao = "<module>"

            def visit_FunctionDef(self, node):
                anterior = self.funcao
                self.funcao = node.name
                fontes[relativo, node.name] = ast.get_source_segment(source, node)
                self.generic_visit(node)
                self.funcao = anterior

            visit_AsyncFunctionDef = visit_FunctionDef

            def visit_Constant(self, node):
                if isinstance(node.value, str):
                    quantidade = len(PADRAO.findall(node.value))
                    if quantidade:
                        encontrados[relativo, self.funcao] += quantidade

        Leitores().visit(ast.parse(source))
        fontes[relativo, "<module>"] = source
    return encontrados, fontes


def test_inventario_completo():
    encontrados, _ = levantar()
    esperado = {(arquivo, funcao): n for arquivo, funcao, _, n, _ in INVENTARIO}
    assert len(esperado) == len(INVENTARIO)
    assert dict(encontrados) == esperado


@pytest.mark.parametrize("arquivo,funcao,classe,n,prova", INVENTARIO)
def test_classe_do_leitor(arquivo, funcao, classe, n, prova):
    _, fontes = levantar()
    assert classe in {"seleciona", "restringe", "identidade", "contagem", "portao"}
    assert n > 0 and prova
    if classe == "seleciona":
        chamadas = [node.func for node in ast.walk(ast.parse(dedent(fontes[arquivo, funcao]))) if isinstance(node, ast.Call)]
        assert any((node.id if isinstance(node, ast.Name) else node.attr if isinstance(node, ast.Attribute) else None)
                   in {"recibo_tipo_valido_sql", "get_capture", "captures_for_work"} for node in chamadas)
    if classe == "restringe":
        assert prova.startswith("test_")
