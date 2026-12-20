# 0159 — Renovação do núcleo pelo Planalto

Task 9.3c, decisão normativa delegada ao Fable; numeração pelo supervisor.
Revê o item 6 da decisão 0138 e a vedação à renovação da decisão 0144
exclusivamente para itens do núcleo com marca admissível da Task 9.3b.

## Escopo e fronteira

`renovar_acervo` separa em `nucleo_planalto` as obras candidatas que têm
item do núcleo marcado no índice federal, com captura admissível e servida.
A separação antecede o limite do lote. Essas obras não entram em `renovadas`,
`falhas` ou `sem_renovacao` da renovação geral e não são recapturadas pela
Câmara ou pelo normas.leg.br. Fora desse conjunto, a renovação existente
permanece inalterada.

`carga.renovar_nucleo(svc, conn, orcamento, dias)` seleciona essas marcas
quando a captura tem pelo menos `dias` dias ou a obra tem renovação pendente.
Reutiliza `_capturar`, a seleção explícita do Planalto e a rota 0098. CF e
ADCT, quando marcados, compartilham uma captura, uma permissão `renovacao`
e um registro de desfecho no orçamento por diploma. O orçamento persistido
é o mesmo da carga: `orcamento_planalto.json` no home explícito do serviço.

## Preservação e confirmação

A vista privada da captura reutiliza `_capture_work` sem alterar o serviço
compartilhado. Antes de indexar, confere recibo, fonte, URLs, identidade,
quarentena, monotonia estrutural e presença do ADCT nos itens aplicáveis.
Retenção ou bytes idênticos devolvem a captura anterior sem indexar uma
substituta. A rotina não apaga nem rebaixa capturas.

Uma resposta nova aguarda em memória o registro do orçamento. Depois,
indexação, `_conferir` de todos os itens, troca das marcas e baixa da
pendência compõem uma única transação SQLite. Os commits internos da
indexação são subordinados ao commit dessa transação; nenhuma conexão
externa vê a captura nova antes da marca correspondente. A admissibilidade
e as marcas anteriores são reconferidas sob bloqueio de escrita antes da
indexação. Falha na indexação, conferência, marca, baixa da pendência ou
commit desfaz toda a transação; falha no orçamento impede sua abertura.
Não há exclusão nem rebaixamento de captura anteriormente confirmada.
Falha, retenção e bytes idênticos
mantêm a marca, a captura servida e eventual pendência. Retenções ficam em
`carga_retencao`. Sinal posterior à captura nova permanece pendente.
Nada aqui atribui `verified` ou infere vigência.

## Interrupções e manutenção

Offline, somente leitura, rota desligada, disjuntor já aberto e permissão
negada adiam sem captura. Teto interrompe com `orcamento`. HTTP 403, 429 ou
desafio registram a resposta no orçamento, abrem o disjuntor e encerram o
lote. Falha de fonte também interrompe e sinaliza falha; adiamento não é
falha nem execução concluída.

A abertura percentual também é conferida imediatamente após o registro do
orçamento, mesmo quando a resposta atual é 200 e na última obra do lote.
Essa abertura registra falha e encerra antes da promoção, preservando captura,
marca e pendência anteriores, inclusive em bytes idênticos ou retenção.
Não se faz nova reserva para consultar o disjuntor. A execução que o abriu
sinaliza falha na manutenção e na semana; uma execução posterior que o
encontre aberto continua sendo apenas adiada, sem captura.

`manter_acervo` chama a etapa depois de `renovar_acervo`, sob guarda própria,
e grava o resultado na chave aditiva `nucleo` de `manutencao.json` e do
histórico. O agregado considera falhas dessa etapa e só considera progresso
as obras efetivamente consultadas. Separar uma obra para o núcleo não é
progresso. O leitor da semana admite a chave nova, preservando a leitura
das linhas anteriores e considerando falhas do núcleo mesmo quando o
indicador agregado da linha for falso.

A revalidação pelo normas.leg.br continua sendo sinal e pode marcar
pendência; não substitui o texto do núcleo. Captura sob demanda, busca,
semente e saúde permanecem fechadas ao Planalto. Não se altera transporte,
conectores, política da rota nem o orçamento. Permanecem as decisões 0097
e 0098, inclusive a proibição de contornar recusas.
