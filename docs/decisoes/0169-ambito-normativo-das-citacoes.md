# 0169 — Âmbito normativo declarado nas citações

Data: 30/12/2026. Regra aprovada pelo Fable para a 1.4.0 final.

## Regra

O âmbito é aplicado a toda ocorrência com `kind == "norma"` e
`work.authority == "federal"`, inclusive constituições, nomes e apelidos da
base ou reconhecidos com `apelidos_novos=True`.

L é uma única expressão compilada, sem distinção de maiúsculas, com fronteira
de palavra nas pontas, sem prefixo opcional de espaços e sem quantificador
aninhado. Entre palavras fixas usa `\s+`. Suas famílias são:

1. **L1:** estadual, estaduais, municipal, municipais, distrital, distritais.
2. **L2:** Estado de/do/da/dos/das seguido de uma palavra; Município
   de/do/da/dos/das seguido de uma palavra. A palavra seguinte não pode ser
   Direito, Defesa, Sítio, Exceção, Emergência, Calamidade, Necessidade, Coisas
   ou Guerra. Também: deste/desse/neste/nesse/este/esse Estado ou Município;
   Distrito Federal.
3. **L3:** todas as alternativas de `_TERRITORIAL_NA_FRASE`, compostas por seu
   atributo `.pattern`, sem duplicar seu catálogo na implementação.
4. **L4:** paulista, paulistano, paulistana, mineiro, mineira, fluminense,
   carioca, gaúcho, gaúcha, baiano, baiana, catarinense, paranaense,
   pernambucano, pernambucana, cearense, goiano, goiana, capixaba, paraibano,
   paraibana, potiguar, alagoano, alagoana, sergipano, sergipana, maranhense,
   piauiense, paraense, amazonense, acreano, acreana, rondoniense, roraimense,
   amapaense, tocantinense, sul-mato-grossense, mato-grossense, brasiliense.
5. **L5:** Assembleia Legislativa, Câmara Legislativa, Câmara de Vereadores,
   Prefeito, Prefeita, Prefeitura, Governador, Governadora, Vereador,
   Vereadora, Vereadores.

**L6** é separado e distingue maiúsculas: AC, AL, AP, AM, BA, CE, DF, ES, GO,
MA, MT, MS, MG, PA, PB, PR, PE, PI, RJ, RN, RS, RO, RR, SC, SP, SE, TO.
A sigla não pode ser precedida nem seguida de letra ou dígito. De seu início
recua-se em código sobre espaços, no máximo um separador entre `-`, `–`, `—`,
`/`, `(`, e novamente espaços, obtendo p. Sem separador, exige-se ao menos um
espaço. L6 marca a ocorrência quando `início ≤ p ≤ fim`, inclusive quando a
sigla se encontra dentro do span com dispositivo anexado.

A janela **W = 300** considera o início de cada casamento de L1–L5 em
`[início − 300, fim + 300)`, usando o span final da ocorrência, com o
dispositivo anexado. L6 usa exclusivamente a regra de ligação descrita acima.

A ocorrência marcada recebe `work = None`, `confidence = "provavel"` e a
flag `norma_fora_do_ambito_federal`, sem duplicação. As flags anteriores,
`span`, `raw`, `path` e `apelido_novo` são preservados. Nenhum campo usado
pelas fachadas conserva a identidade federal da ocorrência marcada.

O reconhecimento admite Estadual, Municipal ou Distrital entre a espécie e
o número somente para Lei, Lei Complementar/LC, Decreto, Decreto-Lei e Medida
Provisória/MP. Essa é a única ampliação de gramática. As demais formas não
reconhecidas continuam sem ocorrência, inclusive a forma colada
`Lei 12345/2001-SP`. Não se alteram padrões CVM, CMN, BCB, Circular ou
Carta-Circular.

Fora do âmbito de um marcador, o resultado permanece igual ao da base.
Ocorrências de outras autoridades, decisões, súmulas, temas e processos não
mudam. A decisão 0091 é modificada apenas no ponto em que a Constituição no
âmbito de marcador deixa de conservar chave. Permanecem o desvio de
`_CONSTITUICAO_NAO_FEDERAL` e o rebaixamento constitucional por qualificador
em qualquer ponto do texto, inclusive além de W.

## Aplicação e fachadas

O índice dos inícios de L1–L5 e das posições p de L6 é construído uma vez por
aplicação, com varredura linear do texto. As ocorrências consultam os índices
ordenados por `bisect`. A aplicação ocorre ao fim de `_verificar_cobertura`,
depois do laço existente e sobre o mesmo texto recebido. Não recalcula
offsets nem altera a chave `(cite.span, cite.work)` usada pelo laço.
A aplicação é idempotente: ocorrência sem chave é ignorada.

`resolver_citacao`, `obter_dispositivo`, `historico_dispositivo`,
`verificar_citacao` e `verificar_texto` respondem com identidade `unknown` e
`reason_code = "norma_fora_do_ambito_federal"`; texto e temporalidade ficam
`not_assessed`, com o mesmo motivo. A ocorrência marcada não chama `_resolve`.
Em `verificar_texto`, ela segue diretamente para essa resposta, preservando
o âmbito do texto completo, sem reparsing de `cite.raw` por `verificar_citacao`.

## Recusas assumidas e limites

Assume-se a recusa em excesso por órgão ou ente local na vizinhança,
referência federal coordenada com local, Distrito Federal ou Justiça Estadual
a menos de 300 caracteres, e sigla de UF em texto todo em maiúsculas. Isso
inclui referência expressamente federal vizinha de marcador.

São limites declarados: citação local sem marcador; marcador além de W;
vocabulário fora de L; gentílico municipal fora do catálogo e das alternativas
herdadas de L3; forma colada que o extrator não reconhece. A regra não habilita
fonte de legislação local.
