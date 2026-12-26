# 0163: motivos específicos de recusa assistida

Nota de execução da 0089 e da 0098. Decisão do Fable (task `tmot1`).

## Contexto

`PEDIDO_NAVEGADOR_SEM_DECISAO` reunia cinco subcondições e `INVENTARIO_ASSISTIDO_INDISPONIVEL`
reunia vários pontos de falha. Duas recusas reais não puderam ser atribuídas a uma causa.

## Decisão

Muda somente o código do motivo. Nenhuma condição de recusa, espera, repetição, tolerância ou prazo
muda. O prefixo antigo é conservado.

`PEDIDO_NAVEGADOR_SEM_DECISAO_*`: a condição composta é a mesma; o sufixo é o da primeira subcondição
verdadeira, na ordem da tabela.

| Código | Quando |
|---|---|
| `PEDIDO_NAVEGADOR_SEM_DECISAO_PRINCIPAL_NAO_EMITIDO` | pedido principal não emitido |
| `PEDIDO_NAVEGADOR_SEM_DECISAO_CONTINUACAO_NAO_CONFIRMADA` | continuação do pedido não confirmada |
| `PEDIDO_NAVEGADOR_SEM_DECISAO_NETWORK_ID_DIVERGENTE` | `networkId` principal diverge do documento |
| `PEDIDO_NAVEGADOR_SEM_DECISAO_RESPOSTA_SEM_DECISAO` | resposta sem decisão |
| `PEDIDO_NAVEGADOR_SEM_DECISAO_OBSERVADO_NAO_DECIDIDO` | pedido observado e não decidido |
| `INVENTARIO_ASSISTIDO_INDISPONIVEL_PREFERENCIAS_AUSENTES` | arquivo de preferências ausente (segue `InventarioPendente`) |
| `INVENTARIO_ASSISTIDO_INDISPONIVEL_LEITURA` | `OSError` no inventário |
| `INVENTARIO_ASSISTIDO_INDISPONIVEL_FORMATO` | `ValueError`, `KeyError`, `TypeError`, `AttributeError` no inventário |
| `INVENTARIO_ASSISTIDO_INDISPONIVEL_PRAZO` | prazo do assentamento vencido |
| `INVENTARIO_ASSISTIDO_INDISPONIVEL_..._APOS_ASSENTAMENTO` | recusa de inventário (um dos três de `inventariar`) já em `componentes_admitidos` |
| `INVENTARIO_ASSISTIDO_INDISPONIVEL_COMPONENTES_LEITURA` | `OSError` na leitura própria de `componentes_admitidos` |
| `INVENTARIO_ASSISTIDO_INDISPONIVEL_COMPONENTES_FORMATO` | formato inválido nessa leitura |

`EXTENSAO_*` não muda.

## Trilha (só com `FV_0098_DIAGNOSTICO_CDP=1`)

- `sessao.inicio` e `sessao.recusa` (`codigo`), com `monotonic_s`;
- a trilha nasce antes da primeira conferência de `executar`: recusas anteriores ao perfil e ao navegador
  também saem em `sessao.recusa`. O nome segue `sessao-0089-<id>-cdp.jsonl`, com identificador próprio,
  não mais o do perfil;
- `pedido.recusa`: os cinco booleanos e a contagem de observados não decididos, sem IDs, URLs ou caminhos.

Falha ao gravar essas linhas não altera o desfecho.
