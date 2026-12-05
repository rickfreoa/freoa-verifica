# Task 3.2a — semeadura do núcleo federal

Base: `36bbf4c6483043aae6361959dbfd950176518f68`, ramo `feat/140-t32n1`.
Worktree: `C:\dev\w\t32n1`. Nenhum commit, push ou acesso ao vivo realizado.

## Implementação

- `freoa_verifica/indice_federal.py`: novos `ResolvedorNucleo`, `ResumoNucleo`
  e `semear_nucleo`. Validação integral anterior a efeitos, identidade literal,
  recusa de data incompleta, parada por `Unavailable`, idempotência, preservação
  de marcadores e SAVEPOINT por item. Duplicata não conta duas vezes.
- `freoa_verifica/cli.py`: flag no `build_parser` e ramo aditivo em `main`, com
  `NormasLegConnector(home=home)`, JSON completo/parcial e exit 2 se incompleto.
- `tests/test_indice_nucleo.py`: 28 casos sintéticos, sem fixture nova ou rede.
- `docs/decisoes/XXXX-nucleo-semeado-por-normas-leg.md`: regras N1–N10,
  interpretação de erros SQL, strings legadas e duplicatas.

AST das funções `indexar`, `proximos`, `_validar` e `_nucleo` conferido contra
HEAD: idêntico. Nenhum arquivo proibido, fixture, asserção existente ou
CHANGELOG alterado. Os quatro arquivos estão em UTF-8 sem BOM, LF.

## TDD e validação focal

Todos os comandos usaram `.venv\Scripts\python.exe -X utf8`.

1. `-m pytest tests/test_indice_nucleo.py -q -p no:cacheprovider` antes da
   implementação: **27 failed**, 4,34 s, exit 1; API e flag ausentes.
2. Comando incluindo `tests/test_nucleo_titular.py`: exit 1 observado, nenhuma coleta,
   porque o arquivo não existe nesta base.
3. `-m pytest tests/test_indice_nucleo.py tests/test_indice_federal.py -q
   -p no:cacheprovider`: **80 passed, 1 failed**, 8,90 s. Única falha: núcleo
   real ausente nesta base. A falha não foi ocultada por skip ou teste removido.
4. Teste adicional de duplicata antes da correção: **1 failed, 27 deselected**,
   0,52 s; duas entradas contavam como completo com uma linha. Correção conta
   somente a primeira identidade e registra a segunda como resposta inesperada.
5. Validação focal final com recurso temporário de `origin/main`: **84 passed**,
   13,60 s, exit 0 (28 novos + 54 existentes do índice + 2 do núcleo).
   Comando: `-m pytest tests/test_indice_nucleo.py tests/test_indice_federal.py
   .task-t32n1/test_nucleo_titular.py -q -p no:cacheprovider -p nucleo_temporario
   --basetemp=.task-t32n1/final-focal --junitxml=.task-t32n1/focal.xml`.
   `PYTHONPATH` incluiu a pasta temporária e o worktree.

O plugin temporário redirecionou apenas o recurso do núcleo e a função `files`
do módulo de testes copiado para os bytes originais temporários. Não substituiu
resolvedor da implementação, validação, SQL ou asserções. Todos os resolvedores
dos testes novos são dublês locais.

## Mutações em memória

Fonte compilada e executada apenas no módulo do processo de teste; arquivos de
produção não modificados. Cada execução isolada saiu com exit 1:

| Mutação | Resultado |
|---|---|
| Completar URN só com ano usando 01-01 | 1 failed, 26 deselected; matriz `urn_sem_data` |
| Ignorar `conferir` | 1 failed, 26 deselected; teste CF/ADCT |
| Retornar sucesso com pendentes | 1 failed, 26 deselected; CLI pendente |
| Continuar após `Unavailable` | 1 failed, 26 deselected; terceira chamada esgota o dublê que só admite duas |
| Zerar marcadores existentes | 2 failed, 25 deselected; retomada com cada marcador |

## Auditoria independente

Sol (`gpt-6.1-sol`), somente leitura: **APROVA**, sem bloqueador estático,
condicionado à validação dos consumidores. Reviu também o delta de duplicatas:
**APROVA**, teste específico **1 passed em 0,24 s**. Não houve autoaprovação,
merge ou declaração de release pronta.

## Desvios e pendências

1. A base indicada contém Task 3.2r3, mas não a Task 3.1. Faltam o recurso real
   e `tests/test_nucleo_titular.py`. Ambos foram lidos de `origin/main`, HEAD
   `31adcd1367d3f319b548fa7815ca9032f24a61ea`, em cópias temporárias, sem tocar no
   caminho proibido. SHA-256 do JSON: `738579d73aeab151eda6cf58c2b9f3edfefbf10c21d536cef264316c59d7f3f2`.
   **Integrar a Task 3.1 e repetir o comando focal normal antes do aceite.**
2. Escrita de `C:\dev\orq\estado\t32n1\commit.txt` tentou o caminho solicitado e
   recebeu `PermissionError: [Errno 13] Permission denied`. O sandbox só permite
   escrita neste worktree. Os três entregáveis ficam nesta pasta para cópia pelo
   orquestrador; não houve tentativa de contornar a restrição.
3. Recusa em excesso: strings legadas aceitas por `_nucleo` não autorizam
   semeadura, por não conterem `conferir`/identidade de objeto; são listadas como
   `resposta_inesperada`. Nenhuma recusa em excesso observada nos 48 objetos
   resolvíveis do arquivo real com o dublê. CF/ADCT permanecem pendentes.
4. Erro SQL é propagado depois do rollback do item, sem converter erro local
   em indisponibilidade da fonte. Registro no documento XXXX.
5. A suíte integral e a carga ao vivo não foram executadas: CI e Task 9.3,
   respectivamente. Numerar a decisão XXXX antes de integração.
6. Nenhuma decisão adicional submetida ao Fable. Integração da dependência e
   validação dos consumidores permanecem condições técnicas para fechamento.


## Consumidores, controle e catraca

Busca pr?via: `rg -l 'from freoa_verifica import.*cli|freoa_verifica\.cli|indice_federal' tests --glob '*.py'`.
Tamb?m foram pesquisadas refer?ncias fora de tests; n?o se encontrou outro consumidor Python desses m?dulos.
Comando ampliado: `-m pytest <26 arquivos localizados> .task-t32n1/test_nucleo_titular.py -q -p no:cacheprovider -p nucleo_temporario -n 4 --basetemp=.task-t32n1/pytest --junitxml=.task-t32n1/consumidores.xml`.
Resultado terminal: **65 failed, 1315 passed, 18 skipped em 599,10 s**, exit 1.
Execu??o iniciada antes da adi??o do teste de duplicata; o delta final foi coberto pela rodada focal posterior de 84 testes.

Falhas agrupadas:
- 11 em agendamento (1 em 0091a, 5 em 0092 manuten??o, 5 em 0092 agendamento): cria??o de estruturas de usu?rio bloqueada no sandbox; leitura de diret?rios `.config/systemd/user` retornou acesso negado.
- 22 em sondas: a guarda exige destino fora do reposit?rio; o tempor?rio dentro do worktree ? recusado antes das verifica??es esperadas. O tempor?rio padr?o externo havia dado PermissionError de escrita; n?o foi contornada a guarda nem ampliado o sandbox.
- 32 em navegador assistido: `LIMPEZA_ASSISTIDA_PENDENTE` / `ENUMERACAO_ASSISTIDA_INDISPONIVEL_PROCESSO`. S?o cen?rios locais do harness; nenhuma fonte oficial foi consultada nesta tarefa.

Controle: todas as 33 falhas n?o relacionadas ao navegador e uma representativa do navegador foram repetidas com `cli.py` e `indice_federal.py` originais de HEAD compilados em mem?ria antes da coleta, sem editar os arquivos. Comando: `-m pytest @.task-t32n1/baseline-nodes.txt -q -p no:cacheprovider -p baseline_cli --basetemp=.task-t32n1/baseline --junitxml=.task-t32n1/baseline.xml --tb=short`.
Resultado: **34 failed em 14,59 s**, exit 1, pelos mesmos mecanismos. As outras 31 falhas de navegador n?o foram repetidas na base; t?m o mesmo erro de limpeza nos registros. A execu??o ampliada permanece vermelha, n?o ? apresentada como aprova??o integral.

Catraca final: `.venv\Scripts\python.exe -X utf8 scripts\ruff_catraca.py` ? **exit 0**. Uma execu??o intermedi?ria apontou S101 na c?pia tempor?ria do teste da Task 3.1 fora de `tests/`; os tempor?rios foram movidos para a pasta de evid?ncias sob `.venv`, sem mexer em configura??o ou baseline de Ruff.
`git diff --check` ? exit 0. Nenhum teste removido ou enfraquecido.

Evid?ncias preservadas em `C:\dev\w\t32n1\.venv\t32n1-evidencias`: `focal.xml`, `consumidores.xml`, `baseline.xml`, lista exata do controle, scripts dos plugins e muta??es, cinco logs de muta??o, n?cleo original e teste copiado. A pasta tempor?ria `.task-t32n1` foi movida para esse destino ap?s as execu??es; caminhos antigos nos XML refletem o local da execu??o. Perfis tempor?rios com limpeza pendente foram preservados, n?o houve remo??o for?ada.
O arquivo `falhas-consumidores.md` nesta pasta lista **cada uma das 65 falhas**, com traceback do JUnit. Estes entreg?veis/evid?ncias s?o para o orquestrador, n?o devem integrar o commit de produto.

M?dulos efetivamente executados:

- `.task-t32n1.test_nucleo_titular`
- `tests.test_0091a_revalidacao`
- `tests.test_0092_agendamento`
- `tests.test_0092_manutencao`
- `tests.test_0093_ua_e_recursos_do_parser`
- `tests.test_assistida_0089_fronteiras`
- `tests.test_assistida_0089_integracao`
- `tests.test_assistida_0089_navegador_cenarios`
- `tests.test_assistida_0089_r1`
- `tests.test_c6_derivados`
- `tests.test_camara_0080_ativacao`
- `tests.test_camara_0081_atribuicao_inventario_snapshot`
- `tests.test_cli`
- `tests.test_fix18_f23_situacao`
- `tests.test_fronteiras_103`
- `tests.test_indice_federal`
- `tests.test_indice_nucleo`
- `tests.test_m5_audit_fixes`
- `tests.test_m6_semente_bench`
- `tests.test_navegador_0098`
- `tests.test_p1_registro_hmac`
- `tests.test_proveniencia_120`
- `tests.test_r3_regressions`
- `tests.test_r5`
- `tests.test_r6`
- `tests.test_s4_bateria`
- `tests.test_sondas`

Casos pulados pelo ambiente/su?te, sem remo??o:

- tests.test_0092_manutencao::test_usuario_do_linger_vem_do_uid_e_nao_do_ambiente ? pwd só existe em POSIX
- tests.test_0092_manutencao::test_nome_de_usuario_estranho_nao_vai_ao_loginctl[--help] ? pwd só existe em POSIX
- tests.test_0092_manutencao::test_nome_de_usuario_estranho_nao_vai_ao_loginctl[-x] ? pwd só existe em POSIX
- tests.test_0092_manutencao::test_nome_de_usuario_estranho_nao_vai_ao_loginctl[a b] ? pwd só existe em POSIX
- tests.test_0092_manutencao::test_nome_de_usuario_estranho_nao_vai_ao_loginctl[] ? pwd só existe em POSIX
- tests.test_0092_manutencao::test_nome_de_usuario_estranho_nao_vai_ao_loginctl[a;b] ? pwd só existe em POSIX
- tests.test_0092_agendamento::test_home_hostil_nao_executa_nada_no_cron ? shell POSIX
- tests.test_0092_agendamento::test_arquivos_agendados_sem_escrita_de_terceiros ? permissões POSIX
- tests.test_0092_agendamento::test_root_e_recusado ? POSIX
- tests.test_0092_agendamento::test_executavel_em_diretorio_gravavel_por_terceiros_nao_e_agendado ? permissões POSIX
- tests.test_0092_agendamento::test_diretorio_de_unidade_aberto_e_fechado_antes_de_gravar ? permissões POSIX
- tests.test_0092_agendamento::test_ancestral_do_diretorio_de_unidade_aberto_recusa ? permissões POSIX
- tests.test_0092_agendamento::test_escrita_do_grupo_privado_do_usuario_nao_e_insegura ? permissões POSIX
- tests.test_s4_bateria::test_gravar_manifesto_recusa_symlink_para_o_home ? symlink indisponível neste sistema
- tests.test_assistida_0089_navegador_cenarios::test_item1_item8_instalacao_manual_desempacotada_recusa ? exige pessoa na janela dedicada para carregar extensão; habilite FV_0089_GESTO_HUMANO=1 e acompanhe as instruções (90 s)
- tests.test_assistida_0089_navegador_cenarios::test_item2_proveniencia_real_sem_candidata_derivada[early_hints] ? requer o pacote h2 no ambiente do ensaio; não é dependência do projeto
- tests.test_assistida_0089_navegador_cenarios::test_item2_recarga_forcada_humana_vem_da_rede ? exige pessoa na janela dedicada para Ctrl+Shift+R; habilite FV_0089_GESTO_HUMANO=1 e acompanhe as instruções (90 s)
- tests.test_assistida_0089_navegador_cenarios::test_item7_segunda_conta_windows_sem_privilegio ? não executável neste notebook: não existe segunda conta Windows e o titular não é administrador; não criar conta nem elevar privilégio
