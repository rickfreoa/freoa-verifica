# 0171 — Dispositivo fora do parágrafo

Data: 2027-01-02. Acréscimo à decisão 0091, conforme task tpar2 do Fable.

## Decisão

Somente no perfil Planalto, antes da lxml, adiar para imediatamente depois
do `</p>` explícito o fechamento de `font`, `b`, `strong`, `i`, `em`, `u`
ou `small` que case com abertura anterior ao `<p>`. A transformação move
somente as tags de fechamento, conservando os textos e sua ordem.

Todas as condições são necessárias:

- Há `</p>` explícito antes de qualquer outra tag de bloco.
- Não há caractere de palavra entre `<p>` e o primeiro fechamento adiado.
- O texto começa por parágrafo, parágrafo único, inciso ou alínea reconhecido
  por `_classify_line`, sem aspas iniciais. Artigo não é admitido por esta regra.
- O corpo sem notas editoriais contém ao menos três letras.
- `_SEGUNDO_DISPOSITIVO` não encontra outro dispositivo.
- Não estão abertos `s`, `strike`, `del`, `q`, `blockquote` ou estilo
  `line-through` no início do parágrafo; não há `q` dentro dele.
- Nenhum outro fechamento interno casa com abertura anterior ao parágrafo.

Se faltar condição ou falhar a leitura léxica, não há adiamento. O parágrafo
reparado percorre o fluxo comum: não ganha guardas particulares de link,
citação ou composição. Deve produzir os mesmos caminhos, textos, tachado
e anotações do parágrafo íntegro equivalente.

Texto solto nunca é recuperado. Mantêm-se as admissões da 0091 e da 0094.
Somente no Planalto, uma corrida em linha fora dos parágrafos e dos blocos
já admitidos gera `DISPOSITIVO_FORA_DA_ARVORE` na posição documental se
começar por parágrafo, parágrafo único, inciso, alínea ou artigo com inicial
maiúscula, ou se `_SEGUNDO_DISPOSITIVO` casar. Tag de bloco encerra a corrida.
Remissão minúscula como `art. 45 da Lei` não gera marca. O escopo é sempre
`provision`, inclusive sem artigo corrente (`path=None`).

`a )` equivale a `a)` em todos os padrões de rótulo do parser, inclusive a
divisão do caput. Isso não transforma rótulos no meio da frase ou `(a )`.

Na sentinela de índice, consideram-se inicialmente todas as âncoras até 999.
As de número ≥ 100 são descartadas somente quando, para todas elas, `n // 10`
é âncora e artigo lido, e nem `n - 1` nem `n + 1` são âncoras. Se qualquer uma
falhar, nenhuma é descartada. Aplicam-se depois o teto de 400 e os limiares
anteriores; as demais causas de `TRUNCATED` permanecem.

Não há exceção por lei, URL ou número de artigo. `PARSER_VERSION=1.2.17` nos
dois parsers e `DERIVED_VERSION=15` exigem reconstrução dos derivados antigos.
A compatibilidade `>= (1, 2, 10)` permanece.

## Validação

Regressões sintéticas em `tests/test_dispositivo_fora_do_paragrafo_0171.py`,
com paridade, limites, fachada, isolamento do perfil e reconstrução. Evidência
da main, comparação do corpus e resultados dos consumidores ficam na pasta
de saídas do orquestrador. O aceite D5 depende de auditoria independente.
