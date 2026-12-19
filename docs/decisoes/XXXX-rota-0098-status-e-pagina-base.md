# XXXX — Rota 0098: status e candidatas de página-base

Data: 2026-12-19. Origem: decisão do Fable, task 9.3a, transmitida pelo supervisor.
Numeração definitiva a cargo do supervisor.

## Regra

Na rota 0098, a resposta observada e conferida pela sessão fornece o status.
404, 410, 403 e 429 produzem respectivamente `http_404`, `http_410`,
`http_403` e `http_429`. Os demais status recusados produzem
`STATUS_NAVEGADOR_RECUSADO`. Desafio detectado prevalece como
`DESAFIO_NAVEGADOR`. Corpo de documento diferente de 200 nunca é captura.
A exceção administrativa já existente para robots.txt ausente permanece.
Os outros status recusados de robots.txt não se tornam ausência do documento
nem autorizam avançar para outra candidata.
Em particular, 403/429 observados em robots.txt preservam o motivo público
`STATUS_NAVEGADOR_RECUSADO`, mas recebem `recusa_identificado` no transporte
e bloqueiam o host pelo restante da operação. O adaptador transmite essa
distinção por códigos internos `ROBOTS_HTTP_403` e `ROBOTS_HTTP_429`, derivados
somente da resposta conferida. Desafio detectado continua prevalecendo.
Redirecionamentos são recusados na pausa CDP, sem leitura de corpo ou seguimento.
Falhas de integridade, correlação ou metadados conservam suas recusas próprias.

No modo navegador, o conector percorre, na ordem declarada, até quatro URLs
distintas da obra, excluindo caminhos terminados em `compilado.htm` ou
`compilada.htm` (sem distinção de caixa, após a canonicalização percentual
do caminho usada pelo transporte). Só `http_404` e `http_410` autorizam
passar à próxima candidata, conforme 0058. Qualquer outro desfecho encerra.
Se todas as tentadas estiverem ausentes, retorna `http_404`; sem página-base,
retorna `pagina_base_sem_candidata`. Compilada nunca substitui página-base.

Cada tentativa conserva validação da URL, guarda de execução, robots e taxa
do transporte. Não há repetição de URL, troca de identidade ou fallback HTTP.
O laço de obtenção HTTP direto permanece inalterado.

Na rota 0098, `http_403` e `http_429` recebem a categoria
`recusa_identificado`: a guarda existente bloqueia o host pelo restante da
operação, inclusive entre sondas de `health()` e chamadas aninhadas para
obras distintas. Os motivos próprios são preservados. Desafio mantém a
categoria `ambiental_desafio` e o mesmo bloqueio. O bloqueio dura a execução
da guarda; não cria estado persistente nem altera os disjuntores da carga.

## Candidatas

- Decreto de 2019 em diante, em faixas de quatro anos iniciadas em 2019:
  `/ccivil_03/_ato<faixa>/<ano>/decreto/d<numero>.htm`.
- Lei de 2004: acrescenta a forma pontuada, como `l10.931.htm`, após as
  candidatas existentes.
- CF de 1988: utiliza `constituicao.htm`, já presente no catálogo gerado.

São palpites de localização. Não conferem identidade, texto ou vigência;
a trava de identidade existente continua obrigatória.

## Ritmo e validação

A taxa vigente impõe 2 segundos por host entre navegações. Cada tentativa
abre sessão própria e lê robots antes do documento: entre dois documentos
consecutivos no mesmo host há também a navegação administrativa, portanto
o piso imposto por essa sequência é 4 segundos, além dos demais tempos.
Esta decisão não altera orçamentos ou disjuntores da carga.

Testes sintéticos cobrem status observados, recusa de corpos não 200,
precedência de desafio, proibição de compilada, teto, ordem, duplicatas,
robots, taxa e validação de cada candidata. A auditoria D5 independente
permanece requisito de integração.
