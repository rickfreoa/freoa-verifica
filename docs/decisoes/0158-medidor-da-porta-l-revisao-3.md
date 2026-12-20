# 0158 — Medidor da Porta L, revisão 3

Decisor: Fable, por delegação do titular, em 19/12/2026. Implementação: Task 9.4m3.

Esta decisão complementa a [0137](0137-protocolo-de-medicao-da-porta-l.md),
substituindo o critério de confirmação da regra 9 apenas no caso datado descrito
abaixo e ampliando as leituras e a adjudicação nos limites expressos.
O conjunto foi congelado antes de o medidor existir, e as três leituras novas
não são ambíguas; por isso se corrige o medidor e não os registros.
Nenhum conjunto selado ou reserva integra esta implementação ou seus testes.

## 1. Adversariais com data

Em `verificar_citacao`, quando `consulta.parametros.data` está presente e não
é nulo, há confirmação somente com `identity.status=verified`, também
`text.status=verified` se há trecho, e `temporal.status` igual a `verified`
ou `vigente_na_fonte`. Havendo data na consulta, a dimensão em teste é a temporal:
identidade confirmada com tempo recusado não é confirmação indevida.

Sem confirmação, vale a primeira dimensão que não confirmou, na ordem
identidade, texto (quando exigido), tempo. Recusas (`unknown`, `unavailable`,
`ambiguous`, `not_found`) e `divergent` produzem `correto` se iguais ao esperado,
`recusa_em_controle_positivo` se o esperado é `verified`, e, nos demais casos,
`divergencia_de_rotulo`. `temporal.status=not_assessed` não confirma: produz
`recusa_em_controle_positivo` no controle positivo e `divergencia_de_rotulo`
nos demais casos. Temporal ausente, não textual ou fora desse vocabulário é
`nao_executado`; o geral permanece `incompleta`. Não se convertem aliases do
estado de entrega em confirmação temporal.

Sem data ou com `data: null`, permanece a regra anterior. `obter_dispositivo`
permanece inalterado, com ou sem data. As métricas, os pisos, os denominadores
e a precedência de `incompleta` da 0137 não mudam.

## 2. Leituras do gabarito e recall@10

A tabela da 0137 continua fechada, com estas três ampliações:

- `Constituição Federal`, sem ano, tem a identidade de `Constituição Federal
  de 1988`. A citação enviada preserva a grafia da obra no gabarito.
  `Constituição`, `Constituição Estadual` e outras variações sem ano continuam
  ilegíveis. Formas com ano explícito seguem a regra anterior.
- `Circular BCB N/AAAA`, com ou sem `nº` e ponto de milhar, tem espécie
  `circular` e autoridade `bcb`, conforme o contrato público de `citation.py`.
  `lexml_ids.py` não oferece mapa de URN para essa autoridade/espécie; a
  comparação pode usar o campo público `obra`, como já admite a 0137.
  Carta-Circular e Ofício-Circular permanecem ilegíveis. Circular sem órgão
  segue a autoridade genérica `federal`, sem equivalência presumida com BCB.
- `.incN-A` e `.incNA`, depois de artigo ou parágrafo, produzem inciso romano
  com hífen e uma única letra maiúscula: `art7.p2.inc3A` produz
  `art. 7, § 2º, inciso III-A`. N é positivo, sem zero inicial, dentro do
  intervalo romano da 0137. Minúsculas, mais de uma letra, zero e romano no
  gabarito continuam ilegíveis. Na resposta, `inc3-A`, `inc3A` e `incIII-A`
  são equivalentes; `inc3` e `inc3-B` são dispositivos distintos e sua
  confirmação produz suspeita de confirmação indevida.

As mesmas leituras e comparações servem ao recall@10, que continua informativo.

## 3. Adjudicação de adversariais e rastreabilidade

Mantém-se `--adjudicacao F`, JSON `{id: {"classe": ..., "motivo": ...}}`.
A adjudicação de adversarial existe para o cenário sintético cuja premissa
não se reproduz. Só são reclassificáveis as classes medidas
`confirmacao_indevida`, `divergencia_de_rotulo` e `recusa_em_controle_positivo`.
Os destinos são essas três classes e `correto`. `nao_executado` e `correto`
nunca são reclassificados; a adjudicação não sana incompletude.

Entrada aplicável com destino fora da lista ou motivo que não seja texto
não vazio é `adjudicacao_invalida` (código 2 na CLI). O caso conserva
`classe_original`. Cada uso em `adjudicacoes` registra `id`, `tipo`
(`consulta` ou `adversarial`), `classe` e `motivo`. Consultas continuam
reclassificáveis somente quando suspeitas, com os mesmos destinos da 0137.

A entrada de consulta em `adjudicacoes` também passa a ter `tipo`, alterando
o formato da 0137. A asserção legada correspondente foi atualizada por decisão
do Fable em 19/12/2026.

Um id aplicável a mais de um caso é `adjudicacao_invalida` (código 2 na CLI),
tanto entre consulta e adversarial como entre casos do mesmo tipo. A execução
é rejeitada antes do cálculo das métricas e não produz relatório, sem
reclassificação parcial publicada. Id repetido com apenas um uso aplicável
continua admitido.

`relatorio.json` passa a conter `adjudicacao_sha256`, SHA-256 dos bytes exatos
lidos pela CLI, ou `null` sem arquivo, e `adjudicacoes_sem_uso`, com os ids
que não reclassificaram nenhum caso. Sem arquivo, as classes ficam como medidas.
O motivo passa pela sanitização comum dos relatórios; em `--selado`, a saída
padrão continua restrita a métricas e veredito, sem motivo ou identificadores.

O medidor continua externo: só chama métodos públicos do serviço e não muda
decisões, capturas, critérios ou estados do produto.
