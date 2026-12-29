# 0167 — Cabeçalho institucional partido em parágrafos consecutivos

Data: 2026-12-29. Task tepi3, rodada 2. Acréscimo às decisões 0128, 0161 e
0162, conforme a especificação do Fable. Capturas de referência: decisão 0166,
fixtures `planalto_lei_12431_2011_0098`, `planalto_lei_12846_2013_0098` e
`planalto_lei_12973_2014_0098`, com proveniência em `tests/fixtures/FIXTURES.json`.

As três capturas atestam três blocos consecutivos (`h1`, `h2`, `h3`), entregues
pelo parser como parágrafos: Presidência da República; Casa Civil; Subchefia
para Assuntos Jurídicos. Não se alteram os bytes nem o manifesto.

## Regra

Além dos literais inteiros já admitidos, `epigrafe_propria` pode consumir uma
única sequência de exatamente três parágrafos consecutivos e não vazios,
começando no primeiro parágrafo não vazio ainda não consumido. A junção por
um espaço, normalizada por `_normalizar_cabecalho`, deve ser exatamente um
literal Planalto da lista fechada da 0128/0161. Nenhuma entrada é acrescentada.
O literal da CVM não pode ser partido. Presidência da República e Casa Civil
isoladamente não são cabeçalhos admitidos.

Não se admite sequência partida após consumir qualquer literal inteiro.
Após a sequência partida, o próximo parágrafo não vazio é o candidato a
título: não se pula outro cabeçalho inteiro ou partido. Vazios antes da
sequência e entre ela e o ato mantêm o tratamento anterior.

Recusam-se sequência incompleta, pedaços fora de ordem ou repetidos, vazio ou
parágrafo estranho entre os pedaços, junção que seja apenas prefixo de um
literal, junção que dependa da linha do ato, literal inteiro seguido de
pedaços e duas sequências partidas. Prosa, inclusive a que cita um ato,
continua recusada; exigir data mantém a mesma semântica.

Os literais com Secretaria-Geral e Secretaria Especial para Assuntos Jurídicos
também podem ser partidos em três blocos por esta regra. Não há captura real
partida desses dois literais: sua cobertura nova é sintética e rotulada.
R1 a R6, gramática, prefixos e normalização da 0128 ficam intactos.

## Versão, corte e limites

O parser Planalto passa de 1.2.15 para 1.2.16. O limiar de compatibilidade
`parts >= (1, 2, 10)` não muda; modelos 1.2.15 persistidos continuam compatíveis.

`CORTE_0162` passa a `2026-12-28T12:00:00+00:00`: a regra de epígrafe foi
corrigida de novo e a carga ficou vedada entre a parada de 28/12 e a instalação
da rc5. Só retenções anteriores ao corte e com motivo
`identidade_nao_declarada` são elegíveis. Diário, recibo em `meta`, atomicidade
e prazo de sete dias não mudam.

O extrator de sinais da 0124 permanece intacto; silêncio não prova revogação
nem vigência. A atualização da classificação transitória das capturas 0166
e da seleção da estabilidade normativa depende da resolução do conflito entre
o aceite da task e sua lista de arquivos proibidos; isso é pendência ao Fable.
