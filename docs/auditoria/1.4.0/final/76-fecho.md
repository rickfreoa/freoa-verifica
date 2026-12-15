# Task 76f — bloqueada por divergência de I1

Data: 15/12/2026. Executor desta sessão: Codex. Base e HEAD conferidos:
`69abd99f6b2816d1c5798297701af65e4b3a7fa0` (`origin/main`), ramo `feat/140-t76f`.
Nenhum commit ou push. Não há aceite D5 nem fechamento da issue.

## Decisão de execução

A regra 7 da task determina: se I1 ou I3 falhar, não editar `service.py`, parar e
relatar exemplos mínimos ao Fable. I1 falhou nos três cenários. Não se implementou
a guarda, nem se alterou `citation.py`. Nenhum teste existente foi editado.

Reprodução reduzida, com home vazio, offline e a fixture `proibir_rede`:

```text
art. 3 do CC e art. 3 da Resolução CVM 160/2022
```

Para a referência do CC, a saída de `verificar_texto` relata obra
`WorkKey("federal", "lei", "10406", 2002)`, caminho `None`, confiança `provavel`.
O espião de `_resolve` observa essa mesma obra com caminho `art3` na citação do
chamador. A extração do texto completo restringe o caminho; a reextração isolada
de `art. 3 do CC` produz `art3`. A chamada real é executada, sem substituir seu
resultado. O teste confirma também que essa referência **não** saiu `verified`.
O achado prova divergência de I1, não confirmação cruzada.

`_resolve` não recebe caminho na sua assinatura. Para observar obra e caminho,
o espião registra o argumento `work` e a variável `cite.path` do chamador mais
próximo. A fachada pública é envolvida apenas para separar as chamadas de cada
citação. Cada lote é confrontado com a sua referência relatada, nunca com o
conjunto de todas as referências. Não há tolerância de ano, obra ou caminho.

## Corpus e cenários

Gerador: `tests/corpus_verificar_texto.py`, semente 76, tabela fechada de dez
formas, dez grafias de obras, artigos 1–48, URNs e casos nominais adicionais.
Material sintético gerado em memória para testar vínculo, não fonte jurídica.
Duplicatas são eliminadas preservando a ordem antes do embaralhamento.
Serialização: JSON UTF-8, `ensure_ascii=False`, separadores `,` e `:`, LF final.

- Textos únicos: **4.756**.
- SHA-256: `084292cf5c2f40d73d8ac41ddde97c89afd91103b1ef31c6b9c05431b8edc8ac`.
- A: acervo vazio.
- B: capturas reais `planalto_lei_6404_1976` e `cvm_resol_160_consolid_docx`,
  reutilizadas de `tests/test_verify.py`, com bytes intactos e metadados do manifesto.
- C: B com `data="2026-12-01"`; não existe gate de apelidos no serviço desta base.

A vinculação dessas duas fixtures ao número #134 não foi confirmada por marcador
literal nos testes. Não se adicionou captura sintética do ECA ao acervo. Esta
preparação de B/C não constitui validação completa do cenário solicitado.

Na execução final, A/B/C falham já no **primeiro texto de 4.756**:
`art. 22 da CC e art. 22 da Resolução CVM 160/2022`. Caminho observado `art22`,
relatado `None`, obra CC em ambos. O nominal acima confirma que o problema também
ocorre com a preposição usual `do` e artigo 3.

I3 e a ausência de `verified` em todo A **não foram validadas integralmente**:
a execução para na primeira divergência I1. O corpus completo não foi executado;
não há medida integral para decidir o limiar de 180 s ou adoção de amostra.

Na preparação anterior à fixação do hash, B/C também expuseram diferença de ano:
`a do art. 39 da RCVM 160` chega à resolução com ano 0 e é relatada com ano 2022.
Não foi introduzida tolerância para essa promoção. Esse achado preliminar é
secundário; o bloqueio final reproduzido é o caminho do CC.

## Verificação executada

No diretório `C:\dev\w\t76f`:

```powershell
.venv\Scripts\python.exe -X utf8 -m pytest tests/test_issue76_corpus.py tests/test_issue76_fecho.py tests/test_issue76_referencia_interna.py tests/test_garantias_estruturais.py -q -p no:cacheprovider --basetemp C:\Users\rfreoa\AppData\Local\Temp\t76f-pytest --durations=5
```

Resultado: **4 failed, 26 passed in 59.53s**, exit 1.

| Grupo | Resultado |
|---|---|
| Hash e contagem | 1 passed |
| I1/I3 no corpus A/B/C | 3 failed por I1; I3 integral NOT RUN |
| Reprodução nominal CC | 1 failed por I1 |
| `test_issue76_referencia_interna.py`, intacto | 18 passed |
| `test_garantias_estruturais.py`, intacto | 7 passed |

Tempos principais: B 9,49 s; C 6,45 s; guarda estrutural de rede 8,74 s;
teste existente dos esquemas MCP/REST 8,46 s; preparação do índice estrutural 7,70 s.

```powershell
.venv\Scripts\python.exe -X utf8 scripts\ruff_catraca.py
.venv\Scripts\python.exe -X utf8 -m ruff check tests/corpus_verificar_texto.py tests/test_issue76_corpus.py tests/test_issue76_fecho.py
```

Ambos exit 0. Ruff: `All checks passed!`.

A primeira preparação acusou duplicatas no gerador; foram eliminadas e o total
ampliado antes de fixar o hash. Essa falha do teste do gerador não é achado no
produto. Nenhuma asserção foi removida ou enfraquecida.

## Pendências e restrições de entrega

- Fable deve decidir como tratar a divergência contextual de caminho e a igualdade
  literal diante da promoção de ano. A exceção limitada de `service.py` não foi usada.
- Guarda de obra, referência forjada, conjunção restritiva, regressões restantes,
  diferencial e chamadas MCP/REST ponta a ponta: **NOT RUN / não implementados**
  após a parada obrigatória. O teste existente de esquemas não prova ponta a ponta.
- Diferencial `12e3d8f^1` × `12e3d8f`: **NOT RUN**.
- Diferencial `origin/main` × cabeça: **NOT RUN**.
- Decisão 0147 não criada: não se registra como implantada uma guarda inexistente
  nem como afastado um vetor ainda não testado. Auditoria D5 pendente.
- Escrita de `C:\dev\orq\estado\t76f\relatorio.md` negada com `PermissionError`.
  `commit.txt`, `pr_corpo.md` e `relatorio.md` não foram entregues no estado.
  Não se criaram substitutos desses arquivos no worktree.
- O padrão Windows do `conftest.py` criou inicialmente três diretórios em `.tmp`:
  `pytest-2f312ac9629b4119`, `pytest-aecb0178774542dc`, `pytest-fa85212ada4848e4`.
  A política automática bloqueou a remoção desses diretórios, mesmo após conferir
  os caminhos absolutos, com mensagem `blocked by policy`. Permanecem como desvio
  operacional a limpar pelo orquestrador; a execução final usou TEMP fora do checkout.

Arquivos adicionados: este registro, `tests/corpus_verificar_texto.py`,
`tests/test_issue76_corpus.py` e `tests/test_issue76_fecho.py`. Os testes novos
preservam falhas reproduzíveis para decisão; **não integrar como fecho verde**.
