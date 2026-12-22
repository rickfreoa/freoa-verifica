"""A seleção do job da wheel instalada não pode depender de `scripts/` nem de `freoa_verifica/` por caminho (A02)."""

from __future__ import annotations

import ast
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest
from tests._temp_externo import temporario_externo

pytestmark = pytest.mark.repositorio

TESTES = Path(__file__).resolve().parent
# Único arquivo de scripts/ que o job copia (ci.yml).
PERMITIDO = "instalar-freoa-verifica.ps1"
# Limite contra travamento, nao meta de desempenho: a selecao passou de
# aproximadamente 4.660 para 35.603 casos. Compartilhado pelas duas particoes.
PRAZO_EXECUCAO = 3600
CAMINHO = re.compile(r"(?:^|[\\/])(?:docs|scripts|freoa_verifica)(?:[\\/]|$)")


def _caminhos_proibidos(no: ast.AST) -> list[str]:
    achados = []
    pais = {id(f): p for p in ast.walk(no) for f in ast.iter_child_nodes(p)}
    for n in ast.walk(no):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and CAMINHO.search(n.value):
            if PERMITIDO in n.value:
                continue
            # "docs" solto é chave de dicionário em muito teste; só conta como operando de caminho
            if not re.search(r"[\\/]", n.value) and not _operando_de_caminho(pais.get(id(n))):
                continue
            achados.append(n.value)
    return achados


def _operando_de_caminho(pai: ast.AST | None) -> bool:
    if isinstance(pai, ast.BinOp):
        return isinstance(pai.op, ast.Div)
    if isinstance(pai, ast.Call):
        f = pai.func
        return (f.id if isinstance(f, ast.Name) else getattr(f, "attr", "")) in {"Path", "open", "joinpath", "join"}
    return False


def _selecionados(copia: Path, marcador="not live and not repositorio") -> dict[str, set[str]]:
    ambiente = _ambiente(copia)
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "--collect-only", "-q", "-m", marcador,
         "-p", "no:cacheprovider", "--rootdir=.", "--basetemp=" + str(copia.parent / "coleta")],
        cwd=copia, env=ambiente, capture_output=True, text=True, timeout=300,
    )
    assert r.returncode in (0, 5), r.stdout[-2000:] + r.stderr[-2000:]
    por_arquivo: dict[str, set[str]] = {}
    for linha in r.stdout.splitlines():
        if "::" in linha:
            arquivo, resto = linha.split("::", 1)
            por_arquivo.setdefault(arquivo, set()).add(resto.split("[", 1)[0].split("::")[-1])
    return por_arquivo


def _ambiente(copia: Path) -> dict[str, str]:
    return {**os.environ, "PYTHONSAFEPATH": "1", "PYTHONUTF8": "1", "PYTEST_ADDOPTS": "",
            "TEMP": str(copia.parent), "TMP": str(copia.parent)}


def test_selecao_da_wheel_sem_dependencia_de_scripts_ou_pacote_por_caminho(tmp_path):
    with temporario_externo() as externo:
        copia = externo / "copia"
        copia.mkdir()
        shutil.copytree(TESTES, copia / "tests", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        selecao = _selecionados(copia)
        assert selecao, "selecao da wheel vazia"
        violacoes = _violacoes(copia, selecao)
        assert not violacoes, violacoes


def _violacoes(copia: Path, selecao: dict[str, set[str]]) -> list[str]:
    violacoes = []
    for arquivo, nomes in selecao.items():
        arvore = ast.parse((copia / arquivo).read_text(encoding="utf-8-sig"))
        # nomes de módulo que carregam caminho proibido (ex.: RAIZ / "scripts" / ...)
        globais = {
            alvo.id
            for no in arvore.body if isinstance(no, ast.Assign) and _caminhos_proibidos(no)
            for alvo in no.targets if isinstance(alvo, ast.Name)
        }
        for no in ast.walk(arvore):
            if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)) and no.name in nomes:
                usados = {n.id for n in ast.walk(no) if isinstance(n, ast.Name)}
                if _caminhos_proibidos(no) or usados & globais:
                    violacoes.append(f"{arquivo}::{no.name}")
    return violacoes


def test_selecao_ancorada_em_arquivo_roda_na_copia_isolada(tmp_path):
    """Execução efetiva (B2-02): os arquivos que resolvem caminho por `__file__` rodam numa cópia só com
    `tests/` e o instalador, como no job da wheel; leitura de `docs/`, `scripts/` ou do pacote por caminho falha."""
    with temporario_externo() as externo:
        _executar_copia(externo / "copia", tmp_path / "wheel-execucao.txt")


def _executar_copia(copia: Path, diagnostico: Path):
    copia.mkdir()
    shutil.copytree(TESTES, copia / "tests", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    (copia / "scripts").mkdir()
    shutil.copy(TESTES.parent / "scripts" / PERMITIDO, copia / "scripts" / PERMITIDO)
    original = _selecionados(copia)
    alvos = sorted(a for a in original if "__file__" in (copia / a).read_text(encoding="utf-8-sig"))
    alvos = [a for a in alvos if Path(a).name != Path(__file__).name]
    assert alvos, "selecao ancorada vazia"
    serial = _selecionados(copia, "not live and not repositorio and serial")
    paralelo = _selecionados(copia, "not live and not repositorio and not serial")
    for arquivo in alvos:
        assert serial.get(arquivo, set()) | paralelo.get(arquivo, set()) == original[arquivo]
    grupos = [("paralelo", paralelo, ["-n", "4", "--dist=loadfile"], "not serial"),
              ("serial", serial, [], "serial")]
    inicio = time.monotonic()
    diagnostico.write_text("", encoding="utf-8")
    executados = 0
    try:
        for nome, selecao, opcoes, marcador in grupos:
            arquivos = [a for a in alvos if a in selecao]
            if not arquivos:
                continue  # nenhum caso desta particao, comprovado pela coleta
            comando = [sys.executable, "-m", "pytest", *arquivos, "-v", *opcoes,
                       "-m", "not live and not repositorio and " + marcador,
                       "-p", "no:cacheprovider", "--rootdir=.",
                       "--basetemp=" + str(copia.parent / nome), "--durations=30"]
            restante = PRAZO_EXECUCAO - (time.monotonic() - inicio)
            if restante <= 0:
                raise subprocess.TimeoutExpired(comando, PRAZO_EXECUCAO)
            r = subprocess.run(comando, cwd=copia, env=_ambiente(copia),
                               capture_output=True, text=True, timeout=restante)
            with diagnostico.open("a", encoding="utf-8") as log:
                log.write(nome + "\n" + r.stdout + "\nSTDERR:\n" + r.stderr)
            assert r.returncode == 0, f"Diagnostico completo: {diagnostico}\n" + r.stdout[-3000:] + r.stderr[-1000:]
            executados += 1
    except subprocess.TimeoutExpired as exc:
        def texto(valor):
            return valor.decode("utf-8", errors="replace") if isinstance(valor, bytes) else valor or ""
        with diagnostico.open("a", encoding="utf-8") as log:
            log.write(texto(exc.stdout) + "\nSTDERR:\n" + texto(exc.stderr))
        raise
    assert executados, "nenhum grupo executado"


def test_violacoes_acusa_teste_selecionado_com_caminho(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_x.py").write_text(
        "RAIZ = 1\nS = RAIZ / 'scripts' / 'a.py'\n\ndef test_a():\n    S.read_text()\n\ndef test_b():\n    pass\n",
        encoding="utf-8",
    )
    assert _violacoes(tmp_path, {"tests/test_x.py": {"test_a", "test_b"}}) == ["tests/test_x.py::test_a"]


def test_detector_pega_caminho_proibido():
    assert _caminhos_proibidos(ast.parse('p = RAIZ / "scripts" / "x.py"'))
    assert _caminhos_proibidos(ast.parse('p = "freoa_verifica/captura.py"'))
    assert not _caminhos_proibidos(ast.parse('p = "scripts/instalar-freoa-verifica.ps1"'))


def test_detector_docs_so_como_operando_de_caminho():
    assert _caminhos_proibidos(ast.parse('p = Path(__file__).parents[2] / "docs" / "CONTRATO.md"'))
    assert _caminhos_proibidos(ast.parse('open("docs/CONTRATO.md")'))
    assert not _caminhos_proibidos(ast.parse('d = {"docs": []}; x = i.get("docs")'))


def test_timeout_da_copia_preserva_diagnostico(tmp_path, monkeypatch):
    """Um prazo vencido deve deixar a saida parcial para identificar o consumidor lento."""
    origem = tmp_path / "origem"
    (origem / "tests").mkdir(parents=True)
    (origem / "tests" / "test_x.py").write_text("# __file__\ndef test_x(): pass\n", encoding="utf-8")
    (origem / "scripts").mkdir()
    (origem / "scripts" / PERMITIDO).write_text("# instalador simulado\n", encoding="utf-8")
    monkeypatch.setattr(sys.modules[__name__], "TESTES", origem / "tests")
    monkeypatch.setattr(sys.modules[__name__], "_selecionados", lambda *a: {"tests/test_x.py": {"test_x"}})

    def esgotar(*args, **kwargs):
        raise subprocess.TimeoutExpired(args[0], 1800, output=b"test_x ainda executando", stderr=b"detalhe")

    monkeypatch.setattr(subprocess, "run", esgotar)
    with pytest.raises(subprocess.TimeoutExpired):
        test_selecao_ancorada_em_arquivo_roda_na_copia_isolada(tmp_path)
    diagnostico = (tmp_path / "wheel-execucao.txt").read_text(encoding="utf-8")
    assert "test_x ainda executando" in diagnostico and "detalhe" in diagnostico


def test_copia_respeita_marcador_serial(tmp_path, monkeypatch):
    origem = tmp_path / "origem"
    (origem / "tests").mkdir(parents=True)
    (origem / "tests" / "conftest.py").write_text(
        "import pytest\nfrom pathlib import Path\n"
        "@pytest.hookimpl(trylast=True)\ndef pytest_configure(config):\n"
        "    config.addinivalue_line('markers', 'serial: sem workers')\n"
        "    if config.option.basetemp:\n"
        "        base = Path(config.option.basetemp)\n"
        "        base.mkdir(parents=True, exist_ok=True)\n"
        "        config._tmp_path_factory._basetemp = base\n", encoding="utf-8")
    (origem / "tests" / "test_x.py").write_text(
        "import os, pytest\n# __file__\n"
        "@pytest.mark.serial\ndef test_serial():\n    assert 'PYTEST_XDIST_WORKER' not in os.environ\n"
        "def test_paralelo():\n    assert 'PYTEST_XDIST_WORKER' in os.environ\n", encoding="utf-8")
    (origem / "scripts").mkdir()
    (origem / "scripts" / PERMITIDO).write_text("# instalador simulado\n", encoding="utf-8")
    monkeypatch.setattr(sys.modules[__name__], "TESTES", origem / "tests")
    with temporario_externo() as externo:
        _executar_copia(externo / "copia", tmp_path / "serial.txt")
