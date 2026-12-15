# Task 76f ? rodada 2: refer?ncia interna e prova reproduz?vel

Data: 15/12/2026. Ramo: `feat/140-t76fr2`. Executor: implementa??o local, sem commit/push.

## Resultado e aceite

A implementa??o e as provas foram completadas no escopo autorizado. O fecho D5 **n?o est? aprovado**:
o diferencial contra `origin/main` tem 288 diverg?ncias necess?rias ? corre??o da conjun??o sem ano.
O crit?rio literal de zero diverg?ncia exige nova decis?o do Fable; n?o se adicionou exce??o ao comparador.
O diferencial hist?rico tem zero diverg?ncia. N?o houve disparo da nova guarda no corpus, nem ocorr?ncia
da condi??o de parada de `_finalizar` nos testes de diverg?ncia plantada.

## Bases e reprodu??o

- Base do worktree: `3d82a47` (task anterior); `origin/main`: `69abd99`.
- Hist?rico: `931c241b24722094ec809db2f648a01cca989502` (`12e3d8f^1`) ?
  `12e3d8f2cc3373cb341d7794b2d9d3b3c4b1b623`.
- Cabe?a desta rodada: `3d82a47` mais o diff n?o commitado, identificado por SHA-256 abaixo.
- ?rvores exportadas por `git archive --format=tar -o <arquivo> <ref>` no tempor?rio do sistema,
  fora do reposit?rio. Na ?rvore da cabe?a, sobrepostos apenas os dois arquivos de produ??o finais.
- Caminhos das ?rvores e hashes de todos os arquivos de prova: `.venv/saida_orq/arvores.json` e
  `.venv/saida_orq/snapshot-final.json`. A sa?da completa fica em `.venv/saida_orq`, ignorada pelo git.

```powershell
.venv\Scripts\python.exe -X utf8 scripts/comparar_verificar_texto.py --base <antes> --cabeca <depois> --saida .venv/saida_orq/diff-historico
.venv\Scripts\python.exe -X utf8 scripts/comparar_verificar_texto.py --base <main> --cabeca <cabeca> --saida .venv/saida_orq/diff-main-definitivo
.venv\Scripts\python.exe -X utf8 -m pytest tests/test_issue76_corpus.py tests/test_issue76_fecho.py tests/test_issue76_referencia_interna.py tests/test_garantias_estruturais.py -q -p no:cacheprovider --basetemp .venv/saida_orq/reproducao --durations=8
.venv\Scripts\python.exe -X utf8 -m pytest tests/test_garantias_estruturais.py -q -p no:cacheprovider
.venv\Scripts\python.exe -X utf8 scripts/ruff_catraca.py
```

A execu??o consolidada usa `-n 4`, inclui os 39 arquivos encontrados pela busca de consumidores mais
MCP/REST/garantias, e grava JUnit. O argv exato est? em `.venv/saida_orq/validacao-comando.json`.
Nenhum teste protegido foi editado. Nenhuma fixture foi alterada. Nenhuma requisi??o externa foi feita.

## Corpus e invariantes

Gerador sint?tico, semente 76, 4.756 textos ?nicos. Hash da serializa??o:
`084292cf5c2f40d73d8ac41ddde97c89afd91103b1ef31c6b9c05431b8edc8ac`.

| Cen?rio | Textos | Refer?ncias com obra | identity verified | Disparos da guarda |
|---|---:|---:|---:|---:|
| A, vazio | 4.756 | 5.383 | 0 | 0 |
| B, capturas reais LSA/RCVM | 4.756 | 5.383 | 2.208 | 0 |
| C, B com data 2026-12-01 | 4.756 | 5.383 | 2.208 | 0 |

A fachada n?o exp?e gate de apelidos; foi usado o fallback C com data.
I1a observa a obra da refer?ncia no momento de cada resolu??o; I1b conserva a exce??o de confer?ncia
estabelecida pelo Fable. I3 exige captura n?o vazia, autenticada e ligada ? mesma obra. Cobertura de
raw/span ? comparada ? extra??o esperada; `verified` exige lote de resolu??o n?o vazio.

A primeira execu??o integral pr?-produto passou: 4 passed, 248,02 s; A 28,35 s, B 107,31 s,
C 112,25 s. Superado o limite de 180 s, a su?te padr?o usa os primeiros 512 textos determin?sticos
por cen?rio e o integral est? marcado `repositorio`. A execu??o integral permaneceu inclu?da na valida??o.

## Diferenciais

| Compara??o integral (14.268 chamadas cada lado) | Diverg?ncias | Exit |
|---|---:|---:|
| `12e3d8f^1` ? `12e3d8f` | 0 | 0 |
| `origin/main` ? cabe?a final | 288 | 1 |

Todas as 288 diferen?as s?o das 96 entradas `a/e do art. N da RCVM 160`, em cada cen?rio.
Em A o estado continua `requer_conferencia`, com mudan?a de flags. Em B e C, 192 sa?das
`inexistente / DISPOSITIVO_INEXISTENTE` passam a `requer_conferencia / ASSOCIACAO_REQUER_CONFERENCIA`.
N?o houve mudan?a nas contagens de confirma??o. A marca impede a classifica??o indevida `so_sem_ano`
e, por consequ?ncia, a promo??o da associa??o amb?gua. Refer?ncias com ano preservam suas restri??es.

A listagem completa est? em `diff-main-definitivo/resultado.json`; o resumo de transi??es em
`resumo-diferenciais.json`, ambos na pasta de sa?das. Normaliza??o: run_id e carimbos gerados;
IDs aleat?rios de obra/captura s?o substitu?dos pela chave sem?ntica/hash. Estados, flags, caminhos,
texto, URLs, hashes e demais evid?ncias n?o s?o descartados. O controle com ?rvores iguais retorna 0;
muta??o plantada de tamanho do texto retorna 1 e lista seis diferen?as nas seis chamadas de controle.

## Regress?o, adaptadores e desvios

- Antes da guarda: 4 failed, 3 passed (17,07 s), por refer?ncias forjadas chegando ? resolu??o,
  aus?ncia de isolamento e aus?ncia da exce??o espec?fica. Depois, os testes cobrem resolu??o proibida,
  aus?ncia de registro pelo privado, isolamento e recibo ?ntegro por Python/MCP/REST.
- Antes da corre??o de conjun??o: negativas indevidas RCVM nos cen?rios B e C. A primeira posi??o
  da marca era tardia e a regress?o continuou vermelha. A vers?o final acrescenta somente o motivo
  restritivo na rotina preexistente, antes da classifica??o por falta de ano. N?o altera promo??o.
- Variantes testadas: a/e, mai?sculas, artigo por extenso e `art.3` sem espa?o. Teste adicional preserva
  `citacao_composta` nas refer?ncias que j? a recebiam. Execu??o direcionada final: 12 passed,
  13 deselected, 68,44 s, sob concorr?ncia com outras valida??es.
- As tr?s muta??es foram reproduzidas no harness antigo de HEAD, que as aceitou. Os testes novos
  rejeitam lista vazia, confirma??o sem resolu??o e confirma??o sem captura. Evid?ncia:
  `mutacoes-harness-antigo.json` na pasta de sa?das.
- MCP real em processo e REST ASGI: corpos com `_cite`/`_path` recusados ou ignorados sem altera??o
  do resultado. GET nas rotas POST retorna 405. Outra origem de ValueError propaga e no REST vira
  500 `erro_interno`. A refer?ncia de contexto ? restaurada e n?o vaza ? chamada seguinte.
- AST: j? existia um `except SourceUnavailable` em `verificar_texto`; n?o foi removido. A unicidade
  de `_ReferenciaDivergente` ? exigida no try da fachada; h? um ?nico raise dessa exce??o no m?dulo.
- `service.py`: tr?s trechos, 15 linhas acrescentadas e nenhuma removida; `_finalizar` intacto.
  `citation.py`: tr?s linhas acrescentadas, s? o motivo restritivo. Contratos, adaptadores e CHANGELOG intactos.
- No Windows/Python 3.14, TemporaryDirectory criou home inacess?vel no sandbox. O comparador usa
  diret?rio tempor?rio UUID com permiss?es padr?o sob a sa?da e limpeza no finally. As ?rvores continuam
  no tempor?rio do sistema. Nenhum acesso ao home real do produto.
- Execu??es intermedi?rias foram interrompidas/repetidas quando a posi??o da marca mudou; n?o s?o
  apresentadas como valida??o da cabe?a final. O log de progresso registra essas tentativas.
- Revis?o independente somente leitura n?o encontrou novo bloqueador/m?dio; apontou que diverg?ncia
  necess?ria impede o aceite literal de zero. A corre??o subsequente de preserva??o de marcas foi
  comprovada por teste que falhou antes e passou depois.

## Pend?ncia para o Fable

Adjudicar a incompatibilidade entre a regra 8 (eliminar a negativa indevida) e zero diverg?ncia contra
uma base que emite essa negativa. N?o cabe ao executor restaurar o erro nem ocultar a diferen?a.
O achado lateral `CC` interpretado como inciso romano permanece para a 1.4.1, conforme a decis?o 0147.
N?o houve commit, push, merge, instala??o ou publica??o.

## Hashes da cabe?a de produ??o

- `freoa_verifica/service.py`: `c4bef77e02084fe46cc8a2380981d2671c2bfaebfd67ffd715c58f9206fd77cf`.
- `freoa_verifica/citation.py`: `4baf52c237378b0cf3cef346fb272e0b982a36a9019337d0626910794e898b5d`.

## Arquivos alterados

- `freoa_verifica/service.py`: exce??o privada, guarda e captura espec?fica.
- `freoa_verifica/citation.py`: motivo restritivo para letra preposta em refer?ncia sem ano.
- `tests/corpus_verificar_texto.py`: semeadura reutiliz?vel; textos e hash preservados.
- `tests/test_issue76_corpus.py`: I1a/I1b/I3, cobertura, amostra/integral e muta??es.
- `tests/test_issue76_fecho.py`: regress?es nominais, AST, recibo, MCP/REST e controles do diferencial.
- `scripts/comparar_verificar_texto.py`: execu??o isolada sem rede e listagem integral de diferen?as.
- `docs/decisoes/0147-fecho-da-referencia-interna.md`: decis?o superveniente e limites.
- `docs/auditoria/1.4.0/final/76-fecho.md`: este registro reescrito.

Sa?das do orquestrador: `.venv/saida_orq/commit.txt`, `pr_corpo.md` (com `Closes #76`) e `relatorio.md`.

## Valida??o final da cabe?a

**18.015 passed, 9 skipped, zero falhas, em 1.322,74 s (22min02s)**, 39 arquivos,
`-n 4`, sem cacheprovider. Log: `.venv/saida_orq/validacao-final.log`; JUnit:
`.venv/saida_orq/validacao-final.xml`; contagens e motivos: `validacao-resumo.json`.

| Arquivo | Resultado |
|---|---:|
| tests/test_issue76_corpus.py | 10 passed |
| tests/test_issue76_fecho.py | 25 passed |
| tests/test_issue76_referencia_interna.py, sem edi??o | 18 passed |
| tests/test_garantias_estruturais.py, sem edi??o | 7 passed |
| Demais consumidores selecionados | 17.955 passed, 9 skipped |

Corpus integral final: A 31,77 s, B 258,64 s, C 177,38 s (467,79 s somados sob concorr?ncia).
Zero diverg?ncia em I1a/I1b/I3 e zero disparos do predicado da guarda. Muta??es detectadas e
isolamento Python/MCP/REST verdes. Controle diferencial final: 50,59 s, aprovado.

Execu??o separada obrigat?ria de garantias: **7 passed em 8,42 s**. Catraca: exit 0.
Ruff dos quatro arquivos novos/de prova: aprovado. `git diff --check`: aprovado.
Su?te inteira do reposit?rio: **NOT RUN**, reservada ao CI como instru?do; todos os 39 arquivos
selecionados tiveram a execu??o final conclu?da, sem deselection.

Os nove skips s?o preexistentes em `tests/test_apelidos_de_uso_corrente_fachada.py`, todos com
motivo `Task 5.7 da 1.4.0 final: parte de service.py do #69`; nenhum skip foi criado nesta rodada:

- `tests.test_apelidos_de_uso_corrente_fachada::test_fachada_so_confirma_artigo_por_apelido_novo_quando_a_entrada_e_so_a_citacao`.
- `tests.test_apelidos_de_uso_corrente_fachada::test_fachadas_nao_confirmam_o_que_a_entrada_nao_escreveu`.
- `tests.test_apelidos_de_uso_corrente_fachada::test_apelido_novo_nao_encurta_o_trecho_conferido_da_citacao_anterior`.
- `tests.test_apelidos_de_uso_corrente_fachada::test_apelidos_novos_so_sao_pedidos_pelas_fachadas_de_citacao`.
- `tests.test_apelidos_de_uso_corrente_fachada::test_verificar_texto_limite_de_200_e_trechos_sao_os_da_base`.
- `tests.test_apelidos_de_uso_corrente_fachada::test_consulta_de_apelido_novo_nunca_muda_o_resultado_da_base_no_mesmo_texto`.
- `tests.test_apelidos_de_uso_corrente_fachada::test_citacao_provavel_por_apelido_novo_nunca_vira_exata_a_jusante[art. 4\xba do ECA estadual]`.
- `tests.test_apelidos_de_uso_corrente_fachada::test_citacao_provavel_por_apelido_novo_nunca_vira_exata_a_jusante[art. 4\xba do ECA do Estado de S\xe3o Paulo]`.
- `tests.test_apelidos_de_uso_corrente_fachada::test_apelido_novo_que_nao_cabe_no_limite_e_descartado_em_silencio`.
