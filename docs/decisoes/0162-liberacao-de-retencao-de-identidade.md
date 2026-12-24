# 0162 — Liberação registrada de retenções por identidade não declarada

Data: 23/12/2026. Decisão normativa do Fable, implementada na task tret1.

## Motivo e alcance

O piloto de 23/12/2026 encontrou retenções por `identidade_nao_declarada`.
Esse motivo expressa o juízo da regra de epígrafe da versão que o gravou.
Corrigida a regra pela decisão 0161, admite-se levantar a quarentena por
decisão registrada, nunca em silêncio ou por rotina. A causa individual de
cada retenção não é reconstituída.

O corte é fixo: `CORTE_0162 = "2026-12-27T03:00:00+00:00"`. São elegíveis
somente linhas cujo motivo seja exatamente `identidade_nao_declarada` e cujo
instante seja estritamente anterior ao corte. Datas inválidas são preservadas.
Nenhum outro motivo é liberado, inclusive `identidade_do_item_divergente`,
`resultado_ambiguo`, `ausente_na_fonte`, `pagina_base_sem_candidata`, `sem_rota`
e `adct_ausente_na_captura`. O prazo normal de sete dias não muda.

## Operação explícita

`acervo carregar --fase nucleo|leis --liberar-retencoes-de-identidade
--decisao "texto"` aplica a decisão antes da fila normal. Aceita `--limite 0`.
Decisão ausente, vazia ou composta só de espaços produz
`ValueError("decisao_necessaria")` e erro na CLI, sem remoção.
O JSON de carregar acrescenta `retencoes_liberadas`, lista de URNs ordenada,
vazia sem a flag ou sem linhas elegíveis. Uma segunda chamada não duplica
registros de linhas já removidas.

A liberação não consulta orçamento ou disjuntor, não emite requisição e não
marca captura. `FV_OFFLINE` permite o registro e a liberação, mas impede
tentativas de captura. Home somente leitura recusa a liberação.
Os itens voltam à fila normal, sujeitos a pré-voo, orçamento e confronto de
identidade. Uma retenção nova começa com uma tentativa e data nova.

## Persistência e atomicidade

A carga não possuía histórico de reabertura. O diário de autorizações é
`carga-liberacoes.jsonl` no home, com acréscimo por linha de urn, motivo,
data e tentativas originais, decisão, instante e versão do pacote.

Um arquivo e o SQLite não compartilham commit. Por isso a aplicação conserva
também um recibo idêntico na tabela `meta` já existente, com chave
`carga_liberacao_0162:<sha256 do registro JSON canônico>`. Não há alteração
de esquema. Esse recibo e a remoção são confirmados na mesma transação
`BEGIN IMMEDIATE`; o diário recebe flush e fsync antes do commit.
Falha de escrita impede qualquer remoção. Enquanto a transação ainda está
ativa, falha da operação tenta restaurar o tamanho anterior do diário sob o
lock e reverte o lote e os recibos. Interrupção depois de um commit efetivo
preserva o diário, o lote aplicado e os recibos confirmados.

Se o processo for encerrado depois do fsync e antes do commit, o diário pode
conter uma autorização ainda não aplicada. Só o recibo em `meta` confirma sua
aplicação. A chamada explícita seguinte com a mesma decisão reutiliza essa
autorização sem duplicá-la. Um diário ilegível impede a liberação; não há
reparo silencioso nem aplicação automática de autorizações pendentes.

## Evidência

`tests/test_0162_liberacao_retencao_identidade.py` cobre T1–T10, CLI, datas com
offset, orçamento negado, falha de fsync, rollback do lote e reaplicação de
autorização durável cujo commit foi interrompido, interrupção depois de commit
efetivo e escrita concorrente depois do rollback. Dados e capturas de teste
são sintéticos e usam somente homes temporários.
