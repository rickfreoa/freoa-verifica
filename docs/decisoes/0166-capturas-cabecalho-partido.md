# 0166 — Capturas das páginas com cabeçalho institucional partido

Data: 2026-12-28. Task tcap1. Decisão do Fable por delegação do titular
(trito3x6f, item 3, e divisão da task tepi2 em tcap1 e tepi3). Acrescenta à
lista fechada da decisão 0148, no molde da 0161.

**Esta decisão não muda regra de epígrafe** (isso é a 0167). `identity.py`, a
versão do parser e `CORTE_0162` permanecem. Com o parser atual, as três
fixtures saem com epígrafe vazia.

## URLs acrescentadas à importação offline da 0148

- https://www.planalto.gov.br/ccivil_03/_ato2011-2014/2011/lei/l12431.htm
- https://www.planalto.gov.br/ccivil_03/_ato2011-2014/2013/lei/l12846.htm
- https://www.planalto.gov.br/ccivil_03/_ato2011-2014/2014/lei/l12973.htm

São as páginas-base que o conector resolve, sem rede, para as três leis (primeira
candidata não compilada). Nenhuma outra conferência do recibo muda.

## Capturas e proveniência

Três requisições de página, uma por lei e uma tentativa cada, por
`transport.capturar_navegador` em home temporário. Instrumento externo:
`C:\dev\tmp\140\epigrafe-partida-script\capturar_partida.py` (cópia ajustada de
`C:\dev\orq\capturar_2023.py`). Registro:
`C:\dev\tmp\140\epigrafe-partida-registro.json`; pares originais em
`C:\dev\tmp\140\epigrafe-partida\`. Formato `navegador_0098_avulsa`, versão
1.4.0rc4, commit `34b1985c0f9c32fd8ec562208aa82d108b6d01b7`. Respostas 200, URL
final igual à pedida, User-Agent com a identificação do projeto, robots 404.

Portão de CPU (média de 60 s ≤ 50%, nenhum navegador de sessão assistida) antes
de cada captura: 37,8% (12.431), 39,8% (12.846, na 3ª medida) e 47,8% (12.973,
na 10ª medida).

| Lei | Instante UTC | Bytes | SHA-256 do corpo | SHA-256 do recibo |
| --- | --- | ---: | --- | --- |
| 12.431/2011 | 2026-12-28T11:54:59.636317+00:00 | 245577 | f276906c5cf92423eee2a24e925c11bd6f9602d97c8bba495658e94db135528c | 9e00337a471d187841798bb9d11186cec48d17a2b56f43fc958848e77a9a4cb0 |
| 12.846/2013 | 2026-12-28T12:09:17.680527+00:00 | 85989 | 5fffee25e9ef8a5cccd1b71f88dcceafc4441618ed1edb3aeedeb9a91e856198 | 16d0b5c4a3f04f7c4273318dd0c0a554dc708ef45752a127509702bd3185663d |
| 12.973/2014 | 2026-12-28T13:06:05.102444+00:00 | 403209 | 5f6f097cef76bdcdec5936678ea32eaf19d8d58b9f025d38b469b26612fa0b33 | a4e0080e205ebeec6cab5c8f47dd3ec284755666101e0ad3f3be8e2d362c21d4 |

Importação só por `scripts/capturar_fixture.py --importar-offline`, com as chaves
`planalto_lei_{12431_2011,12846_2013,12973_2014}_0098`, categoria
`captura_real`, sem edição de bytes. Nenhuma captura recusada.

## Forma observada

Nas três páginas o cabeçalho não está em `<p>`: são `<h1>`, `<h2>` e `<h3>`
dentro de `<header>`, seguidos do `<p>` da linha do ato. O parser do Planalto
entrega à regra de epígrafe quatro linhas consecutivas, sem vazio entre elas
(conferido nas três; `tests/test_capturas_0166.py` intercepta essa sequência
no próprio parser):

| Bloco | 12.431 | 12.846 | 12.973 |
| --- | --- | --- | --- |
| `h1` | Presidência da República | idem | idem |
| `h2` | Casa Civil | idem | idem |
| `h3` | Subchefia para Assuntos Jurídicos | idem | idem |
| `p` | LEI Nº 12.431, DE 24 DE JUNHO DE 2011. | LEI Nº 12.846, DE 1º DE AGOSTO DE 2013. | LEI Nº 12.973, DE 13 DE MAIO DE 2014. |

O roteiro de conferência falava em "parágrafos". O instrumento copiado lia só
`<p>` e por isso registrou `epigrafe_confere: false` nas três; o registro não foi
alterado. A conferência foi refeita sobre os blocos na ordem do documento, que é
o que o produto lê: três pedaços, um por bloco, na ordem, depois a linha do ato,
sem bloco vazio nem texto estranho entre eles. Os arquivos
`*.paragrafos.json` externos contêm apenas os `<p>`.

## Cobertura de regressão (D5, rodada 3)

As capturas desta decisão continuam na categoria `captura_real`. Os casos
registrados em `tests/test_capturas_0166.py` são excluídos da seleção `NORMAS`
da suíte de estabilidade normativa: a identidade declarada é nula por desenho
com o parser atual. A suíte da 0166 verifica essa identidade nula e a exclusão
para cada captura, além de conferir que todas as demais candidatas continuam
selecionadas, inclusive as capturas anteriores da 0148 e da 0161.

A seleção não depende do resultado do parser. Uma perda inesperada de identidade
numa norma comum continua falhando na asserção original de estabilidade. Não há
mudança de regra do produto, de categoria, de bytes ou de proveniência das fixtures.
A futura 0167 deverá atualizar conjuntamente essa classificação e sua cobertura.
