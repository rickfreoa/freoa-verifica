# 0160 — Prazo após início não é corpo inválido

Data: 22/12/2026. Decisão do Fable por delegação do titular; task tprz1.
Fonte dos fatos: decisão em `C:\dev\orq\estado\t93nf\saida_executor.md`, item (a), sobre
código `1ecdcea` e backups pré-semeadura. Nenhum acesso ao home real ou à rede nesta implementação.

## Fatos registrados pelo Fable

O `acervo manter` agendado já havia gravado o bloqueio do Código Civil às 02:53:31Z de
21/12 (ciclo iniciado às 02:43:20Z, sob rc1). As duas chamadas posteriores da semeadura
não pediram esse recurso à fonte: a primeira durou 6,3 s e pediu só Leis 6.404 e 6.385;
a segunda durou 0,6 s e não emitiu requisição. A repetição apenas consultou o bloqueio.
A URL havia sido obtida 59 vezes, por último em 20/12 às 18:52Z, com o mesmo MIME.
O teto de 30 MiB produziria `transporte_TooLarge`, não o motivo observado.

| Recurso | Bloqueio (UTC, dezembro/2026) | Emissão devida | Intervalo |
|---|---|---|---|
| LC 214/2025 | 17/12 12:44:46 | ~12:43:46 | 60 s |
| CF 1988 | 19/12 00:45:01 | 00:44:01 | 60 s |
| Lei 13.874 | 20/12 06:49:47 | ~06:48:47 | 60 s |
| Código Civil | 21/12 02:53:31 | ~02:52:31 | 60 s |
| CPC | 21/12 14:47:29 | 14:46:29 | 60 s |
| Lei 13.465 | 22/12 06:45:06 | 06:44:06 | 60 s |
| Lei 14.010 | 21/12 10:43:47 | 10:43:47 | 0,4 s — causa não explicada |

Seis bloqueios coincidem com o prazo total de 60 s após status 200. Obtenções bem-sucedidas
variaram entre 0,4 s e 60,05 s. A mensagem do transporte não era persistida: a causa individual
não pode ser reconstituída, inclusive para Lei 14.010. O manter produzia novos bloqueios,
inclusive sob rc2; os itens seguintes do ciclo ficavam indisponíveis (104 a 112 de 113 obras).

## Regra

Altera-se a tabela de barreiras da 0080 §6, corrigida pela 0081 §4, no núcleo comum dos
portões da Câmara e normas.leg.br. (A task a denomina tabela do §6 da 0081.)

| Ocorrência | Tipo/motivo | Categoria | Repetição na chamada | Bloqueio |
|---|---|---|---|---|
| Prazo total vencido após início de resposta | `PrazoAposInicio(RespostaInvalida)` / `transporte_PrazoAposInicio` | `resposta_inesperada` | não | host, `transitoria_1h`, com `ate` |
| Prazo antes de resposta | `Timeout` / `transporte_Timeout` | `fonte_fora` | regra atual do transporte; portão sem repetição | host, 1 h |
| MIME, Content-Type ambíguo, Content-Encoding, framing, Content-Length divergente | `RespostaInvalida` / `transporte_RespostaInvalida` | `resposta_inesperada` | não | recurso, `corpo_ou_mime`, persistente |
| Tamanho ou taxa insuficiente | `TooLarge` ou `TransporteLento` | `resposta_inesperada` | não | recurso, `corpo_ou_mime`, persistente |

O esgotamento do prazo é condição transitória da obtenção, não propriedade do recurso.
`map_transport_error` permanece inalterado. `TransporteLento` não entra na mudança: não há
ocorrência registrada. Nenhum timeout, teto de bytes, intervalo ou teto de chamada muda.

## Reabertura histórica

`NormasPortao.liberar_recursos_de_prazo(decisao)` libera apenas recursos que satisfaçam,
cumulativamente: URL iniciada por `https://normas.leg.br/api/public/normas?`, motivo
`transporte_RespostaInvalida`, classe `corpo_ou_mime`, `evidencia.status == 200` e `desde`
anterior a `CORRECAO_PRAZO = "2026-12-23T03:00:00+00:00"` (23/12, 00h local).
A revisão preserva o bloqueio anterior, cita 0160 e declara **causa não reconstituída**.
Decisão vazia ou só espaços levanta `ValueError("decisao_necessaria")`.

O corte é fixado por decisão e pressupõe que o supervisor remova o agendamento antes dele.
Esta task não verifica nem executa essa remoção. Se ela não ocorrer a tempo, deve-se voltar
ao Fable. Bloqueios no corte ou posteriores ficam intactos; outras instalações com tais
bloqueios não são cobertas. Resposta ainda inválida será bloqueada na próxima obtenção.
A liberação não declara que cada bloqueio foi causado por prazo, nem autoriza contornar
recusa, desafio ou robots; a 0097 permanece integral.

CLI: `acervo abrir-normas-leg --decisao "0160, Fable" --liberar-recursos-de-prazo --json`.
A opção combina com `--liberar-recursos-do-parser`; `recursos_liberados` lista as URLs.
A reabertura do host mantém a regra atual. A semeadura conserva o parcial e pode retomar
após a expiração de uma hora. Sem diagnóstico de rede nesta task; liberação e semeadura
reais dependem da rc3 e do roteiro do supervisor.

## Adendo de 22/12/2026 — leitura bloqueada (tprz2)

O temporizador fecha o soquete para interromper a leitura bloqueada. A exceção crua
resultante ainda era convertida em `RespostaInvalida`, mesmo com `estado.expirou`,
dependendo da corrida com o controlador externo. Aplica-se a tabela acima também a
esse caminho: após início, `TimeoutError`, `estado.expirou` ou `OSError` com relógio
no prazo ou além dele produzem `PrazoAposInicio`, sem repetição e preservando o status
disponível. `estado.lento` mantém precedência; antes do primeiro byte nada muda.

A leitura de desafio, inclusive no redirecionamento, preserva a exceção crua até a
classificação. Cabeçalhos incompletos aceitos pelo parser HTTP após o fechamento do
soquete pelo temporizador também passam pela classificação de prazo. Sem vencimento
marcado, falhas HTTP de framing continuam inválidas mesmo com relógio além do prazo.
MIME, tamanho, codificação e framing já identificados como inválidos não são
reclassificados. Não mudam limites, repetição, versões de parser ou de derivados.

O alcance é o transporte: permanece a precedência específica de status 3xx nos
portões, que os classifica como redirecionamento antes da classe transitória. Os
testes de integração com status 200 e 503 comprovam `transitoria_1h` no host, sem
bloqueio de recurso. Nenhuma regra nova ou alteração dos portões integra este adendo.
