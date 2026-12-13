# 0102 - Citação composta e inciso em romano não canônico não confirmam dispositivo

Status: aprovada. Decisor: Fable (por delegação do titular), 04/12/2026. Continua a 0094 (marcas defensivas do
extrator: `complemento_de_dispositivo_apos_a_norma`) e segue a linha conservadora da 0091: na dúvida, a ferramenta
não confirma.

## Problema

O colega estpoc (issue #67, §1 e §2) mostrou que `extract` emitia como `exata` um caminho que o texto não escreveu:

- **Citação composta.** `art. 4º e art. 8º, § 2º da Lei nº 8.069/1990` saía `art4.par2` (o parágrafo do art. 8º
  pendurado no art. 4º); `art. 4º e art. 8º da Lei nº 8.069/1990` saía só o art. 4º, metade do que foi citado.
- **Inciso em romano não canônico.** `art. 88, inciso IIV` saía `art88.inc5`; `art. 88, IIII`, `art88.inc4`: o
  conversor de romano aceitava o que a numeração romana não escreve.

Reproduzidos na main (1.4.0a13) pela triagem da Task 0.2: nenhum commit posterior à 1.4.0a10 tocou `citation.py`.

## Decisão

1. **Citação composta.** Se o `raw` da citação escreve `art. N` mais de uma vez e o caminho tem parágrafo, inciso ou
   alínea, ou se saíram menos citações do que artigos escritos, a citação deixa de ser `exata`: `confidence` vira
   `provavel` e `flags` ganha `CITACAO_COMPOSTA` (`"citacao_composta"`).
   Conta-se cada ocorrência, com ordinal e sufixo (`art. 4º-A` não é `art. 4º`). Repetir o artigo com
   dispositivos distintos (`art. 109, inciso I e art. 109, inciso II`) é composição; a repetição literal
   (`art. 4º e art. 4º`) também rebaixa, recusa em excesso aceita por ser rara e fail-closed. Na rodada 1
   da auditoria a contagem passou a artigos distintos, o que liberou `art109.inc1` como `verified` na
   composição do mesmo artigo (rodada 2, bloqueador); a contagem por ocorrência é a correção.
2. **Inciso não canônico.** A guarda confere o grupo do match que efetivamente originou o inciso contra
   `int_to_roman(N)`, incluindo a parte romana de componentes com sufixo (`incN-A`). A validação acompanha o
   caminho até a criação da citação; sem origem validada, a citação vira `provavel` com a marca
   `INCISO_NAO_CANONICO` (`"inciso_nao_canonico"`). Romanos de capítulo, alínea ou anexo não validam o inciso.
3. A validação romana roda na associação do dispositivo em `extract`; a guarda de composição roda depois
   da marca da 0094, só sobre citação com caminho e `exata`. O `provavel` da
   citação leva a fachada a `ASSOCIACAO_REQUER_CONFERENCIA`, nunca a `verified`.
4. Não são alcançadas, e continuam `exata`: `arts. 3º e 4º da Lei X` (duas citações), `§ 2º do art. 8º`,
   `art. 1º, § 1º, I, a`, `art. 4º ou art. 8º, inciso II, da Lei X` (o trecho da citação é só o do segundo
   artigo), `ART. 150, VI, C` (alínea em maiúscula não é inciso) e `inciso I do caput do art. 16`.

## Fundamento

1. **Só restringe.** A regra só troca `exata` por `provavel` e acrescenta marca; não cria caminho, não move texto e
   não toca `service.py`, `verify.py`, MCP ou contrato. Não pode produzir `verified` a mais, desde que a contagem seja por ocorrência (ver item 1 da Decisão). A triagem sondou doze
   formas corretas de citar: nenhuma mudou, exceto `art. 186 e art. 927, parágrafo único, do Código Civil`, que
   emitia o parágrafo do art. 927 no art. 186 (o caminho errado, que é o objetivo corrigir).
2. O caminho confirmado tem de ser um dispositivo que o texto escreveu (regra 1 do AGENTS.md: `verified` exige
   âncora reproduzível e confronto efetivo).
3. Simetria com a 0094: lá o `provavel` vem de complemento do dispositivo depois da norma; aqui, de composição ou
   de romano que o texto não escreve.

## Adendo: resíduos N1 e citação única N2 (Task 2.4)

A Task 2.4 cobre os casos anteriormente excluídos, sem ampliar a gramática exata.
Os sete casos N1 em `tests/test_citacao_composta_pendencias_n1.py` passam a testes
normais, preservando suas asserções e as duas formas legítimas obrigatórias.

- Mais de uma ocorrência de artigo rebaixa mesmo quando o número de saídas coincide:
  `art. 4 e art. 8 e 9` pode emitir dois caminhos e ainda omitir o intermediário.
- Lista de artigos com subdivisão compartilhada rebaixa; não se distribui um parágrafo
  como exato a todos os artigos de `arts. 3º e 4º, § 1º`.
- Listas de incisos, inclusive com rótulo compartilhado (`inciso I e II`,
  `inc. II, III`, `incisos I, II e III`) e sufixos, rebaixam com `citacao_composta`;
  não se exige repetir o rótulo para detectar a composição. Listas sem rótulo
  também rebaixam: conjunção entre romanos ou vírgula seguida de romano com duas
  ou mais letras; preserva-se a alínea em `VI, C`. A alínea não pode
  ser confirmada no primeiro inciso quando foi escrita depois do segundo.
- Romano minúsculo ou de caixa mista, com ou sem rótulo, perdido na conversão
  rebaixa com `inciso_nao_canonico` (incluindo `iI` e as combinações de `LXXVIII`);
  a guarda não normaliza nem promove o inciso.
- Na rodada D5 r3, a guarda sem rótulo cobre todas as combinações de caixa de
  romanos com duas ou mais letras. Uma letra solta ainda pode ser alínea;
  `ART. 150, VI, C` conserva a confiança anterior.
- Alíneas concorrentes no mesmo nível rebaixam com `citacao_composta`, inclusive
  letras soltas, aspas, rótulos abreviados e repetições. Depois de retirar o inciso
  efetivamente selecionado, `I, C, alínea a` contém duas alíneas: não se confirma C
  ignorando a explícita posterior. A ordem inversa também rebaixa. A contagem usa
  fronteiras de palavra para preservar `inciso I do caput do art. 16`.
- Um artigo anterior descartado, ligado por `e` e separado apenas por tokens de
  dispositivo, rebaixa com `citacao_composta`. Abrange o primeiro artigo com inciso,
  ordinal antes de sufixo e caput omitido. A guarda não atravessa prosa nem `ou`.
  A leitura dos tokens é sequencial: dígitos seguidos de prosa inválida não podem
  provocar retrocesso exponencial. Há regressão de extração em processo com prazo limitado.
- Em `parse_one`, escolher uma obra sem caminho quando a extração também tem um
  dispositivo deixa a obra `provavel`, com `dispositivo_nao_selecionado`. Preserva-se
  a seleção anterior, sem confirmar o artigo descartado. Caso literal do issue #67:
  `Lei nº 6.404, de 1976 (art. 999 da LSA, § 2º)`.

Somente confiança e marcas mudam; caminhos, spans e textos continuam os anteriores.
Na rodada D5 r2, o confronto com captura real demonstrou que `verify.verificar`
ignorava essas marcas, embora a fachada já as respeitasse. A guarda de saída e
persistência do verificador passa a abranger `citacao_composta`,
`inciso_nao_canonico` e `dispositivo_nao_selecionado` quando a confiança é
`provavel`: identidade confirmada vira `unknown`, texto `not_assessed` e temporal
`unknown`, com `ASSOCIACAO_REQUER_CONFERENCIA`. Evidências e estados já negativos
são preservados. Esta correção alcança `verify.py`, além do escopo inicial de
`citation.py`, para fechar o `verified` indevido reproduzido pela auditoria.
`ART. 150, VI, C, DA CONSTITUIÇÃO FEDERAL` e `inciso I do caput do art. 16`
continuam exatas. Uma obra citada sozinha também conserva a confiança anterior.
A reconstrução integral das listas e a ampliação da gramática ficam de fora: resíduos
ambíguos exigem conferência. O adendo implementa o critério conservador delegado
na Task 2.4; não declara concluída a auditoria independente do delta.

## Cobertura total

Task 2.4w: modelo fechado adjudicado pelo Fable. Esta seção prevalece sobre
as heurísticas históricas acima. A implementação separa `_lexico_cobertura`,
`_agrupar_cobertura`, `_verificar_span`, `_verificar_vizinhanca` e
`_verificar_entrada`, chamadas por `_verificar_cobertura`.

### Princípios

P1. A cobertura só altera citação de norma que chega `exata`. Nunca promove,
nunca muda caminho, obra, superfície ou span; não acrescenta flags à que já
chega `provavel`.

P2. O caminho confirmado deve ser o que o texto escreveu para aquela citação.
Referência não emitida pelo extrator é perda de cobertura, não confirmação.

P3. A suíte preexistente é o piso. Uma forma que teste de `origin/main` exige
exata ou sem flags conserva o comportamento anterior por regra estreita,
identificada abaixo pelo teste. Nenhuma outra exceção é admitida.

### Léxico fechado

Comparação sem caixa nem acento, exceto a exigência expressa de caixa do romano.
OBRA é a superfície reconhecida, opaca. RÓTULO: `art`, `art.`, `artigo(s)`,
`arts.`, `§`, `§§`, `parágrafo(s)`, `inciso(s)`, `inc.`, `alínea(s)`, `al.`,
`letra`, `item`, `itens`, `caput`, `anexo(s)`. Plural fica marcado.

VALOR: número ordinal (`º`, `ª`, `°`), com sufixo opcional, sempre; `único`
após rótulo de parágrafo; número sem ordinal apenas após rótulo ou em
continuação. Romano é palavra inteira de I/V/X/L/C/D/M, com sufixo opcional:
maiúsculo sempre, com minúscula apenas após rótulo ou em continuação. Letra
entre aspas ou parênteses, ou após rótulo de alínea, sempre; letra solta
diferente de a/e/o, sempre. A/e/o soltas somente em continuação e seguidas
de vírgula, fim da janela, fechamento ou do/da/dos/das + OBRA. Continuação
significa outro VALOR anterior separado apenas por vírgula ou coordenação.

SEQUÊNCIA: `seguintes`, `ss.`, `segs.`, `et seq`. FRACO: vírgula, hífen e
demais sinais que não sejam fronteira; do/da/dos/das/de/no/na/nos/nas/em/ao/aos;
o/a/os/as; seu/sua/seus/suas; coordenação e/ou/a/até/c/c/bem como/combinado com.
FRONTEIRA: ponto que não seja abreviatura, interrogação, exclamação, quebra
de parágrafo, travessões —/– (R15) e PROSA. PROSA é qualquer outra palavra.
Tokens fracos sozinhos nunca rebaixam a vizinhança.

### Grupos e condições

Rótulo de artigo abre grupo novo, salvo ordem ascendente com do/da/no/na
imediatamente antes e grupo corrente apenas com átomos abaixo de artigo.
Grupo com artigo é de artigo; sem ele é órfão. Rótulo define o nível;
sem rótulo, romano é inciso se o grupo ainda não tem inciso, letra única
é alínea. Ambiguidade rebaixa.

C1. No span de `extract` e `parse_one`: exatamente uma OBRA e um grupo,
no máximo um átomo por nível, rótulos singulares, nenhuma coordenação,
SEQUÊNCIA ou PROSA entre átomos. Sinais somente vírgulas e aspas/parênteses
emparelhados em torno da letra de alínea. Caminho reconstruído igual ao emitido.
Romano não canônico ou minúsculo: `inciso_nao_canonico`; lista, plural ou
coordenação: `citacao_composta`; demais resíduos: `residuo_de_dispositivo`.
Exceção só em `extract`: lista pura de artigos sob um rótulo, ligada por
vírgula/e, se o conjunto emitido no mesmo span e obra igualar o reconstruído.

C2. Em `extract` com caminho: percorrer FRACOS dos dois lados até FRONTEIRA,
outra OBRA ou span de outra citação emitida. RÓTULO, VALOR ou SEQUÊNCIA
alcançados rebaixam com `residuo_de_dispositivo`. Tolera-se somente grupo
vizinho de artigo com rótulo explícito, quando a própria citação também tem
esse rótulo e o separador contém e/ou/c/c/bem como/combinado com, sem
parêntese, colchete ou chave. Vizinho não emitido é perda de cobertura (P2).
Fracos restantes antes da fronteira não rebaixam.

C3. Em `extract` sem caminho: mesmo percurso; átomo alcançado produz
`dispositivo_nao_selecionado`. Sem átomo, símbolos/prosa não alteram confiança.

C4. Em `parse_one`: C1 mais entrada inteira. PROSA e fim de oração não
delimitam a procura de átomos externos. RÓTULO, VALOR ou SEQUÊNCIA fora do
grupo rebaixam, sem tolerância C2. Duas obras distintas produzem
`citacao_composta`; superfícies repetidas da mesma obra não. Sem caminho,
qualquer átomo dá `dispositivo_nao_selecionado`. Uma obra, sem átomo, com
prosa ou símbolos permanece exata (adjudicado).

C5. Todas as quatro flags estão em `FLAGS_CONFIANCA_CITACAO`, junto de
`complemento_de_dispositivo_apos_a_norma`, emitida pela associação anterior
à cobertura (0094). A guarda em `verify.py` impede identidade verified e texto avaliado, devolvendo
`unknown / ASSOCIACAO_REQUER_CONFERENCIA` e `not_assessed` antes de persistir.
Resultados já negativos são preservados.
Na rodada 3, a guarda abrange toda citação de norma com confiança
`provavel`, inclusive sem flags e sem apelido novo. P1 continua impedindo
que a cobertura acrescente flags a essas associações: a ausência de flag
não comprova que o caminho selecionado cobre o dispositivo escrito.
A guarda roda antes do recibo SQLite e não altera decisões judiciais sem
as flags ou o marcador de apelido já abrangidos anteriormente.
Conclusões negativas de texto e tempo conservam estado, motivo e evidência;
somente estados `verified` ou `not_assessed` são substituídos nessas dimensões.
Uma norma exata por P3 também passa pela guarda se a extração da sua
superfície emitir mais de um par obra/caminho: confirmar o primeiro não
confirma a lista. Não há nova expressão regular nem lista de formas ruins.

C6. Nenhuma promoção nem mudança de caminho/obra exatos contra `citation.py`
de `2b1a377d32fef9314d7b474d9ee53e5e02b10154`. Somente o gerador lê Git;
T4 lê a fixture sintética e não usa Git nem rede. A fixture inclui matriz,
controles, T7, T9–T11, literais anteriores e corpus R15; nunca é editada à mão.

### Formas adjudicadas por teste anterior

- `tests/test_apelidos_de_uso_corrente.py::test_padrao_desligado_e_identico_ao_da_base[arts. 3º e 4º da Lei nº 8.069/1990]`:
  por P3, `parse_one` conserva `art3`, `exata` e flags vazias somente
  para a sequência de tokens `arts.`, `3º`, `e`, `4º`, `da`,
  `Lei nº 8.069/1990`. Exige lista pura e caminho selecionado `art3`.
  A entrada inteira continua sendo examinada por C4; complemento externo
  não é dispensado. Não se estende a outras obras, artigos ou listas.
- `tests/test_cf_adct.py::test_extrator_adct` e
  `tests/test_cf_adct.py::test_verifica_cf_art60_trecho_adct_nao_verified`:
  a superfície ADCT (ou seu nome por extenso) conserva o prefixo `adct/`
  ao reconstruir o caminho; não se troca pela parte permanente da Constituição.
- `tests/test_r14.py::test_same_norm_scope` e
  `tests/test_r15.py::test_all_audit_cases[C019/C080]`: `do Capítulo` seguido
  de romano dentro do span qualifica o artigo, sem componente no caminho.
- `tests/test_r15.py::test_canonical_case[P0444/P0888/P1332/P1776]`:
  um único artigo ligado por `e` ao seu único caput não é lista de dispositivos.
- `tests/test_0094_citacao.py::test_formas_sem_complemento_continuam_exatas`:
  `art. 5º da CF/88, caput` conserva `art5`; a tolerância é restrita ao
  caput posterior sem delimitadores, após vírgula, nesse artigo da Constituição.
- `tests/test_apelidos_de_uso_corrente.py::test_apelido_novo_nao_altera_nada_do_que_o_extrator_de_sempre_emite`:
  na primeira passada, grupo externo de artigo associado exclusivamente a
  um apelido inativo não altera a citação ativa. Exige um só grupo, artigo
  explícito, sem prosa, fronteira, plural, resíduo ou nível duplicado.
  Prosa e átomos independentes não são ocultados pelo apelido inativo.

### Fica de fora

O extrator não amplia sua gramática nem emite o vizinho tolerado por C2.
Átomo atrás de prosa em `extract` fica fora da janela. Obra sem átomo com
símbolos não perde confiança. `art. 4º-A` permanece recusado, sem promoção
do caminho truncado. `art. 100, VIII` não confirma: a captura real o marca
revogado, e a guarda temporal permanece intocada.

Permanece conflito de asserções entre
`test_apelidos_de_uso_corrente.py::test_padrao_desligado_e_identico_ao_da_base`
(lista pura da Lei 8.069/1990 exata em `parse_one`) e C4/T1/testes r2/D5,
que exigem recusa da mesma entrada. Na rodada 3 aplica-se a precedência
P3 expressamente determinada pela task, com a exceção estreita acima.
O teste preexistente passa; as asserções novas conflitantes são preservadas
e permanecem vermelhas até adjudicação pelo Fable. Na rodada 2:
`test_r2_lista_pura_nunca_confirma_apenas_primeiro`, para
`arts. 3º e 4º da Lei nº 8.069/1990`, sem padding e sem opt-in, exige
`provavel` e `citacao_composta`; o teste anterior exige `exata` e flags
vazias para a mesma chamada. Não há resultado que satisfaça ambos.
O Fable precisa autorizar a compatibilização do teste novo com P3 ou
revisar a precedência. A forma adjudicada é uma limitação explícita de
`parse_one`, não prova de cobertura integral dos dois artigos. O verificador
detecta os múltiplos caminhos pela extração e não confirma nem persiste
como verified apenas o primeiro artigo; os oito testes de recibo da lista
continuam exigindo abstenção, sem alterar suas asserções.

Outros conflitos reproduzidos, mantidos visíveis em testes sem enfraquecer
asserções:

- T1 exige recusa de `100 e 101 da Lei 6.404/1976`: ambos os números sem
  rótulo não são VALOR pelo léxico fechado. Exige também recusa de
  `a até B do inciso I do art. 100 da Constituição Federal`, embora `a`
  inicial e `até` sejam FRACOS e não haja átomo externo a B na janela.
  Não se acrescenta regex de forma ruim para contrariar o léxico.
- `test_r4_obra_sem_caminho_com_atomo_escrito` exige a flag de cobertura em
  `Lei 6.404/1976, §§ 1º e 2º`, mas a associação já a entrega `provavel`
  sem flags. P1 proíbe acrescentá-la. O conflito da asserção com P1
  permanece, mas a guarda agora bloqueia também a norma provável sem flags.
  A lacuna da
  flag da 0094 foi corrigida na rodada 2: toda citação provável com
  `complemento_de_dispositivo_apos_a_norma` passa pela guarda, sem depender
  do nível do complemento ou do delimitador. A cobertura não acrescenta
  flags a essas citações. A regressão
  `test_r2_complemento_posterior_nao_persiste_texto_do_artigo` confronta o
  texto real de art109, com quatro níveis e três fechamentos, e confere
  identidade, texto e temporal também no recibo SQLite.
- `test_parse_one_audita_entrada_inteira[zebra]` exige recusa de prosa
  externa sem átomo reconhecido. C4 exige procurar átomos, não proibir prosa.

Essas divergências impedem declarar a task aceita. A suíte vermelha não é
atribuída ao ambiente nem apresentada como falha preexistente da main.


## Autoria

Defeito e correção do colega estpoc (issues #67, PRs #68), incorporados sobre a 1.4.0a13 com testes (30 casos do PR)
e esta decisão, que faltava (AGENTS.md, regra 8).

## Testes

`tests/test_citacao_composta_e_inciso_invalido.py` (PR #68); `tests/test_citacao_composta_pendencias_n1.py`
(pendências N1 e duas formas legítimas que não podem ser rebaixadas);
`tests/test_citacao_composta_fachada_com_fonte.py` (com fonte: a simples dá `OBRA_E_CAMINHO_OK`, a composta
`ASSOCIACAO_REQUER_CONFERENCIA`).
