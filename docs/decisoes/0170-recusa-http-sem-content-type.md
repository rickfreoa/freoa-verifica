# 0170 — Recusa HTTP sem Content-Type na rota 0098

Data: 2027-01-01. Origem: decisão do Fable trito3x7f, task tct1.
Acrescenta à 0154 e à nota de execução da 0098 sobre robots e cookies.

## Regra

Na `SessaoNavegador`, somente status 403, 404, 410 e 429 não admitidos
para a URL, com nenhuma ocorrência de `Content-Type`, podem passar pela
conferência de cabeçalhos para chegar à recusa por status. O método da sessão
tem padrão `False` em `SessaoPortaAssistida`; a lista fechada existe somente
na sessão automatizada. A sessão passiva da 0089 permanece inalterada.

Não se admite captura: `admitida` permanece `None`, nenhum corpo ou recibo
é publicado e a memória é liberada. A interpretação dos bytes serve à
detecção de desafio e à conferência de interpretabilidade, nunca ao parse
de documento. Corpo vazio nesses casos é recusado pelo status.

Todas as provas de origem, TLS, IP, framing, tamanho, contadores, cookies,
confronto Fetch × ExtraInfo e igualdade dos status continuam obrigatórias
antes da recusa por status. Desafio em cabeçalhos ou corpo prevalece como
`DESAFIO_NAVEGADOR`; corpo não interpretável produz
`INTERPRETACAO_ASSISTIDA_INVALIDA`, nunca ausência na fonte. O status vem
somente da resposta conferida, nunca de texto de exceção ou de URL.

200, 5xx e demais status sem o cabeçalho continuam produzindo
`CONTENT_TYPE_ASSISTIDO_INVALIDO`. Cabeçalho presente vazio, duplicado ou
inválido não recebe a exceção. O tratamento administrativo já existente do
404 de `robots.txt` não muda, inclusive o descarte de seu corpo.

Para documento, a recusa interna é `HTTP_403`, `HTTP_404`, `HTTP_410` ou
`HTTP_429`, propagada pelo transporte conforme a 0154. Para `robots.txt`,
403 e 429 produzem os códigos internos `ROBOTS_HTTP_403` e `ROBOTS_HTTP_429`,
com motivo público `STATUS_NAVEGADOR_RECUSADO`, categoria
`recusa_identificado` e bloqueio do host. 410 administrativo produz
`STATUS_NAVEGADOR_RECUSADO`. Nenhuma recusa administrativa autoriza avançar
de candidata.

Candidatas, ordem, limite de quatro, taxa, orçamento, disjuntor e tabela
`_FALHAS` permanecem inalterados. A correção permite que esses mecanismos
recebam o status recusado: só ausência de documento autoriza a próxima
candidata; 403/429 interrompem e abrem o disjuntor existente na carga.

## Regressão e integração

O teste `test_r4_documento404_sem_content_type_continua_recusado` conserva
a exigência de recusa e `admitida is None`; apenas o código esperado muda
de `CONTENT_TYPE_ASSISTIDO_INVALIDO` para `HTTP_404`.

A matriz da 0170 usa eventos sintéticos HTTP/1.0, com `connection`,
`content-length` e `server`, salvo os cenários de cabeçalhos adicionais.
Exercita também transporte, conector, guarda e carga reais com mensagens
sintéticas. Não prova comportamento do navegador real.

O merge depende do passo 2 da trito3x7f: trilha diagnóstica com 404 ou 410
sem `content-type` na etapa `documento`, além do parecer independente D5
sem bloqueador. Os testes offline não substituem essa evidência.
