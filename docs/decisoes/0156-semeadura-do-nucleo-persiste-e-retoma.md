# 0156 — Semeadura do núcleo persiste o progresso e retoma

## Causa

`fv acervo indexar-federal --nucleo` chamava `semear_nucleo` e saía sem
`conn.commit()`. As linhas semeadas ficavam em transação aberta e o
`conn.close()` as descartava. Provado com resolvedor falso e o arquivo real do
núcleo: 50 semeados no resumo, 0 linhas no banco numa conexão nova. O teto por
chamada (12) tornava a semeadura de 48 itens impossível em qualquer número de
invocações, pois nada era retido entre elas.

## Regra

1. O comando confirma (`conn.commit()`) o que `semear_nucleo` semeou, completo ou
   parcial, antes de decidir o código de saída. Exit 0 só com `completo`;
   parcial segue exit 2 com `status: parcial`.
2. A chamada seguinte retoma: item já presente conta em `presentes` e não gera
   consulta. Nenhuma chamada refaz consulta de item persistido.
3. `semear_nucleo` não muda: não confirma a transação do chamador. Exceção que
   escape dela não confirma nada (o `close` descarta). O comando abre `BEGIN`
   explícito antes de chamar `semear_nucleo`: uma transação por invocação. Sem ele,
   na retomada (CF/ADCT já presentes, nenhum INSERT abre transação), o `RELEASE`
   do savepoint externo confirmaria cada item antes da exceção.
4. Teto por chamada (12), intervalo mínimo, robots e portão inalterados. Sem
   laço de repetição no comando: uma invocação, uma chamada pública, um teto.

Linha semeada é candidato: sem captura, sem selo, sem efeito em `verified`. O
formato do JSON de saída não muda. O caminho sem `--nucleo` (Senado) não muda.

## Por que o teto fica em 12 (0085)

O teto limita a pressão sobre a fonte por invocação. Com persistência, o núcleo
de 48 consultas converge em 4 invocações sem elevar a taxa nem o teto; subir o
teto trocaria a convergência por rajadas maiores contra a fonte, o que a 0085
veda.
