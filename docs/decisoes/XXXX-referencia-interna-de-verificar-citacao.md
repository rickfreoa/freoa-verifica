# XXXX — Referência interna de verificar_citacao fora da assinatura pública

Data: 2026-12-11. Origem: issue #76, decisão do Fable.

## Regra

1. `Verifica.verificar_citacao` tem só `citacao, trecho, data, modo, proposicao`. `_path` e `_cite` saem da assinatura pública.
2. O corpo (com a conversão de URN) passa a `_verificar_citacao_com_referencia`. O método público delega com referência nula. `verificar_texto` chama o privado.
3. O privado recusa com `ValueError` a referência que não seja a da própria entrada: `_cite.raw` diferente de `citacao`, `_path` diferente de `_cite.path`, ou `_path` sem `_cite`.
4. Nenhum caminho de dados muda: resolução, trava, comparação e recibo ficam como estavam.

## Porquê

Pela API pública era possível entregar uma citação e a referência extraída de outra obra, e obter `identity: verified` com a evidência de uma e a citação de outra. A referência passa a existir só dentro de `verificar_texto`, que a extrai da própria entrada.

## Efeito em testes

Testes que substituem `verificar_citacao` na instância para interceptar `verificar_texto` deixam de interceptá-lo, porque `verificar_texto` já não passa pelo método público.
