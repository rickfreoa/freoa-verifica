# 0161 — Cabeçalho institucional do Planalto de 2023

Data: 2026-12-25. Task tepi1. Decisão do Fable por delegação do titular,
registrada em `C:\dev\orq\estado\trito3x1f\saida_executor.md`, itens (a), (c)
e task tepi1. Acrescenta às listas fechadas das decisões 0128, 0124 e 0148.

## Regra e limite

Admite-se na epígrafe própria somente o novo parágrafo institucional
normalizado: `Presidência da República Casa Civil Secretaria Especial para
Assuntos Jurídicos`. As duas capturas abaixo atestam o mesmo literal.
Permanecem R1–R6, a gramática de ato, a normalização e os prefixos da 0128.
Outro cabeçalho futuro continuará recusando até ser atestado e admitido.

Na 0124 acrescentam-se o componente `Secretaria Especial para Assuntos
Jurídicos` e o composto acima. A fronteira das fatias passa de quatro para
cinco componentes: `[:5]` continua significando componentes, `[5:]` compostos.
A conferência de repetição e a ordem institucional permanecem intactas.

Na importação offline da 0148, além da URL da CF, admitem-se exatamente:

- https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2023/lei/l14711.htm
- https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2024/lei/l14801.htm

Não se altera nenhuma outra conferência do recibo nem se autoriza nova rede.

## Capturas e proveniência

Pares originais fornecidos pelo supervisor em
`C:\dev\tmp\140\epigrafe-2023\`, com nomes
`planalto_lei_14711_2023_0098.{html,recibo.json}` e
`planalto_lei_14801_2024_0098.{html,recibo.json}`.
Instrumento externo: `C:\dev\orq\capturar_2023.py`;
autorização e condições externas: registro do Fable citado acima.
Registro externo de execução: `C:\dev\tmp\140\epigrafe-2023-registro.json`.
Para 14711 e 14801, respectivamente, registra primeira tentativa, exit 0,
`epigrafe_confere: true`, portões de CPU 35,4% e 30,3%, zero navegadores
pendentes e instantes locais 18:06:20 e 18:07:47 de 25/12/2026.
Formato `navegador_0098_avulsa`, versão 1.4.0rc3, commit
`6a9443cd00d565b1bd66b6b7a93aa7f51a08364c`.
Os recibos registram resposta 200, URLs finais iguais às pedidas,
User-Agent identificado e robots 404. Nenhuma captura foi realizada pela task.

| Chave | Instante UTC | Bytes | SHA-256 do corpo |
| --- | --- | ---: | --- |
| planalto_lei_14711_2023_0098 | 2026-12-25T21:06:20.800930+00:00 | 218171 | 99f31296e5ad5e3af739b338ecfa4e3a91713939ae14867d6d237db47e85c31f |
| planalto_lei_14801_2024_0098 | 2026-12-25T21:07:47.672915+00:00 | 57480 | 79105342cbacb9bae56459c6449aca9af623f6cd067b55cde87a954dd8e1a91c |

Importação exclusivamente por `scripts/capturar_fixture.py --importar-offline`,
com as chaves acima. O manifesto guarda recibo original integral, seu hash,
hash do corpo e categoria `captura_real`; os bytes não foram editados.

Hashes SHA-256 dos recibos originais, respectivamente:
`ef250b16bcf374a07f06685259ff92ad43c075f61e43bb3fb34bc25fba774fe0` e
`5d640b458b7ff5d5527d6b73892eda841251b40a18cafd9bfb195cb2d28ff2ac`.

## Conferência manual e regressão

Depois do parágrafo institucional, as epígrafes normalizadas são
`LEI Nº 14.711, DE 30 DE OUTUBRO DE 2023` e
`LEI Nº 14.801, DE 9 DE JANEIRO DE 2024`.
Identidades esperadas: lei federal 14711/2023, data 2023-10-30;
lei federal 14801/2024, data 2024-01-09.

Na 14.711, a nota `Vigência` e a indicação de promulgação de partes vetadas
não declaram revogação: o extrator da 0124 devolve `None`.
Na 14.801, `Vigência encerrada` aparece junto da remissão à MP 1.303/2025:
o resultado é `Indicio(sinal_cabecalho_nao_resolvido)`, nunca evidência de
revogação da lei. Nenhum dos resultados afirma vigência por silêncio.

O piloto de 23/12/2026 reteve ambas as leis por `identidade_nao_declarada`.
A task reproduziu epígrafe vazia e `IDENTIDADE_NAO_DECLARADA` na captura,
antes da inclusão do literal. Não houve confirmação indevida nesse piloto.
Esta decisão não apaga retenções nem modifica quarentena; a liberação pertence
à decisão 0162 e à execução posterior pelo supervisor.

O título produzido pelo parser muda de vazio para a epígrafe própria.
Por isso o perfil Planalto passa de 1.2.14 para 1.2.15; a versão do parser
HTML compartilhado permanece intacta. O teste de reabertura de modelo 1.2.14
persistido demonstra compatibilidade pela regra `parts >= (1, 2, 10)` de
`service.py`, sem alterar esse consumidor nem exigir reprocessamento da rc3.
