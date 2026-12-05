# 0111 — Interpretação por modelo na ingestão (emenda à regra 7)

Estado: aceita. Proposta do titular (05/12/2026), decisão do Fable por delegação (mesma data; desenho da 1.5.0,
seção 12.1), ratificada pelo titular em 05/12/2026.

## Contexto

A regra 7 do `AGENTS.md` proíbe modelo generativo em qualquer caminho de execução, inclusive parse e atribuição de
estado (decisão 0067). O titular propôs usar a interpretação de texto por modelos de IA nos casos duvidosos, por ser
mais barata que cobrir por código toda a cauda de formatos. O Fable concluiu que a interpretação por modelo (IM)
compra cobertura, não segurança: reduz custo onde conferir é mais barato que achar e só desloca o risco onde não há
conferência de conteúdo.

## Decisão

1. **Onde pode rodar.** Só na ingestão e na manutenção (carga, renovação, reprocessamento de derivados). Nunca na
   consulta: o pacote `freoa_verifica/interpretacao/` não é importado pelo servidor MCP nem por `service.py` (teste de
   isolamento de import); o SDK é extra opcional.
2. **Escopo admitido.** Cláusula de vigência marcada `clausula_ilegivel` ou ato com leitura incompleta (Task L2.4 do
   plano da 1.5.0, condicional à medição da cauda). Citação dentro de documento oficial capturado, na ingestão.
3. **Escopo recusado.** Identidade do documento, robots, regra 3, situação de súmula ou tese; delimitação estrutural
   que vira `verified` (fecho, regulamento anexo, texto de ato alterado: continua código, N8); citação escrita pelo
   usuário; época nova de formato no produto (responde `unavailable(epoca_nao_prevista)`; o modelo só redige proposta
   de regra, que entra por PR com fixture e teste).
4. **O modelo propõe; o código confere o conteúdo.** Saída estruturada e ancorada em trecho literal da captura; o
   código relê prazo e alcance dentro do trecho, exige cobertura exaustiva dos dispositivos e recalcula datas pela LC
   95. Sem conferência plena, o campo de resultado fica nulo e a proposta vai em `proposta_nao_conferida`, com a marca
   `interpretacao_por_modelo`; nunca `verified`. A saída não tem texto livre que chegue ao usuário; o documento vai
   ao modelo como dado delimitado (regra 5).
5. **Modelo e recibo.** Sonnet, versão fixada, leitura única; concordância entre modelos nunca promove estado; sem
   Ollama. Recibo da interpretação: modelo e versão, hash do prompt, da entrada e da saída, data. Mesma entrada e mesmo
   prompt não são reinterpretados. Só texto oficial público vai ao modelo; nenhuma consulta do usuário. Orçamento
   mensal configurável com disjuntor. Derivado de IM é expurgável pela marca.
6. **Testes.** Nenhuma chamada a modelo no CI (respostas gravadas). O conferidor rejeita 100% de um lote de saídas
   ancoradas e erradas produzido pelo Grok. A amostra do Sol mede utilidade; o erro zero é garantido pela conferência
   determinística. Casos do gabarito e da Porta J não servem para ajustar prompt.
7. **Promoção a código.** Padrão com mais de 50 ocorrências (limite revisto a cada release) ou qualquer erro de IM
   detectado vira regra de código com teste de regressão.

## Consequência

A regra 7 do `AGENTS.md` passa a ressalvar esta decisão. Reversível: sim; revogar a 0111 expurga os derivados
marcados `interpretacao_por_modelo`.
