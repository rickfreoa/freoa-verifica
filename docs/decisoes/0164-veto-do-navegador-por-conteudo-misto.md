# 0164 — Veto do navegador por conteúdo misto

Data: 2026-12-26. Nota de execução da 0098, por decisão do Fable na task tveto1.

## Regra

Um pedido observado sem decisão do Fetch deixa de integrar o conjunto de
observados não decididos em `resultado()` somente quando, para o mesmo par
`(sid, requestId)`, todas as seis condições são satisfeitas:

1. `sid` é a sessão de navegação.
2. Houve exatamente um `Network.requestWillBeSent`, com esquema `http`,
   `type` diferente de `Document` e sem `redirectResponse`.
3. Houve `Network.loadingFailed` posterior com `blockedReason` exatamente
   `mixed-content`.
4. Nunca houve `Network.requestWillBeSentExtraInfo`, antes ou depois da falha.
5. Nunca houve `Fetch.requestPaused` com esse `networkId`.
6. Nunca houve evento de resposta, dado ou término. A guarda existente continua
   fatal, inclusive após o veto, sem considerar o veto uma autorização de resposta.

Tipo ausente, vazio ou malformado não prova subrecurso. Falha anterior ao pedido
ou com motivo incompatível impede a exceção; outro evento posterior não apaga
essa informação. Repetição do pedido também impede a exceção.

`mixed-content` é o único motivo aceito por esta decisão: representa o veto do
próprio navegador ao recurso HTTP em contexto seguro, com ausência de evidência
de envio aferida pelas condições cumulativas acima. Não se generaliza essa
inferência a CSP, origin, inspector, other, CORP ou qualquer outro motivo.
Ausência de falha e presença de ExtraInfo conservam a recusa
`PEDIDO_NAVEGADOR_SEM_DECISAO_OBSERVADO_NAO_DECIDIDO`.

As outras quatro subcondições e a precedência dos códigos da 0163 permanecem.
Portão, robots, teto, taxa, decisão 0097, prazos, demais recusas e formato do
recibo permanecem intactos. O veto não registra autorização em
`pedidos_decididos`; apenas exclui o próprio par do conjunto não decidido.

## Estado e diagnóstico

O histórico por pedido é cumulativo entre robots e documento, com reserva via
`_reter`. Contagem de eventos satura em dois, suficiente para detectar repetição;
valores descritivos são projetados em enumerações, sem reter URLs no estado novo.

Somente com `FV_0098_DIAGNOSTICO_CDP=1`, a recusa de pedido inclui até 32 linhas
`pedido.nao_decidido` com esquema, tipo CDP, `will_be_sent`, `extra_info`,
`loading_failed`, `canceled`, `blocked_reason` e etapa. Esquemas permitidos:
https, http, data, blob, file, about, outro e desconhecido. Tipos e motivos
desconhecidos são projetados como outro; ausências como desconhecido ou nulo,
respectivamente. Etapa identifica robots ou documento na primeira observação.
No sucesso com veto, `pedido.vetado_pelo_navegador` informa a contagem cumulativa.
Essas linhas não incluem URLs, IDs ou caminhos. Falha de gravação não altera o
desfecho. A configuração e a trilha anterior continuam sob o gate existente.

## Validação

`tests/test_veto_navegador_0164.py` usa eventos CDP sintéticos, declarados e
gerados no próprio teste, para a matriz de admissão, recusa, ordem, correlação,
retenção e diagnóstico. Não houve exercício do comportamento real do Chromium.
As suítes 0163, 0098 e de garantias estruturais verificam as guardas preservadas.
