# 0157 — Preparador de cenários sintéticos da Porta L

Data: 19/12/2026 · Versão: 1.4.0 · Decisor: Fable, por delegação do titular · Instrumento: `scripts/porta_l_cenario.py`

## Contexto

Dez adversariais da Porta L são cenários sintéticos: o produto tem de receber bytes fabricados e
recusar. O medidor (`freoa_verifica/porta_l.py`) lê a linha do cenário como qualquer adversarial e
ignora o campo `fixture`; a opção `--cenarios-prontos` só libera a chamada e não instala nada.
Faltava o instrumento que faz os bytes chegarem ao produto.

## Motivos

- M1. O cenário mede o produto inteiro, do transporte ao resultado. Por isso os bytes entram abaixo
  de `transport.fetch`: só a resolução de nomes e a conexão são substituídas, e a validação de host,
  caminho e MIME, os limites, a detecção de desafio, a taxa e o disjuntor executam inteiros.
- M2. Cenário cujos bytes não chegaram ao produto volta ao decisor e não conta como recusa correta:
  uma recusa obtida porque o recurso nunca foi pedido não mede nada.

## Decisão

- R3. **Home descartável.** O diretório do cenário é `<raiz>/<nome_recibo>/`, a home do produto é
  `<raiz>/<nome_recibo>/home`. Se o diretório existir, o preparador recusa (código 2): nunca reaproveita
  home, nunca dois cenários na mesma. `--raiz` e `--saida` ficam fora de qualquer repositório git e não
  podem ser, conter nem estar dentro do home real (padrão do produto e `FV_HOME` herdado). `FV_HOME` e
  `FV_STAGING_DIR` apontam para dentro do diretório do cenário durante a execução (o ambiente herdado é
  restaurado depois). A home não é apagada: é evidência. Arquivo de saída já existente (`relatorio.json`, `relatorio.md`,
  `recibo-<nome>.json`) que não seja arquivo comum de um só nome (hard link, symlink, junção) recusa com
  código 2, antes e de novo imediatamente antes da medição, para que a escrita nunca alcance destino fora
  de `--saida`.
- R4. **Sem rede.** Gancho de auditoria (PEP 578), por evento, ativo só durante o cenário e com
  autoteste que falha fechado, barra soquete de rede, resolução de nomes, `http.client` e processos
  filhos, com uma única exceção: o filho do parser isolado do produto (`python -P -m
  freoa_verifica.parsers.isolated <perfil> ...`, em lista ou, no Windows, em linha de comando), que não tem rede e
  roda com limites; sem ele a medição do produto inteiro não chega ao parser. O executável efetivo do
  evento deve ser `sys.executable`; aceita-se `None` apenas com linha de comando, quando o Windows
  o infere do prefixo validado. Um override divergente é barrado mesmo com argumentos de parser.
  A regressão exige análise bem-sucedida do texto inventado, com os dispositivos extraídos, e detecta
  tanto a criação impedida do subprocesso como a falha local retornada pelo parser, sem exigir `verified`.
  Tentativa de rede real: estado `rede_tentada`, código 3. `transport.capturar_navegador` e
  `transport.capturar_assistida` falham fechado e ficam registradas como `navegador_pedido`.
- R5. **Os bytes chegam pelo transporte.** São substituídos só `validate_url` (que continua chamando
  `validate_reference`) e `PinnedHTTPSConnection` (conexão em memória). É proibido substituir
  `transport.fetch`, `httputil.transport_fetch`, método de conector, parser ou método do serviço, chamar
  `indexar_obra`, gravar no banco ou em blobs, ou montar resposta do serviço. A resposta traz o
  `status_http`, `Content-Type`, `Content-Length` e o corpo; nenhum outro cabeçalho é inventado. Casa-se
  só `GET` cuja URL, depois da canonização de `transport.identidade_requisicao`, seja igual à
  `rota_logica` ou a uma URL dada em `--rota`: sem prefixo, sem casamento por host, sem aproximação. Toda
  outra requisição recebe falha de conexão e fica registrada como `nao_prevista`. `--rota RECURSO=URL`
  sai no recibo como `mapeada_pelo_operador`; o preparador nunca deduz rota de texto livre.
- R6. **PDF.** `texto_a_renderizar_em_pdf` vira PDF de verdade (`%PDF-`, tabela de referências, várias
  linhas e páginas, acentos em WinAnsi), extraível por `pypdf`. Sem dependência nova. Caractere não
  representável recusa com código 2, nunca substitui. O corpo tem de ser o que o MIME diz: `conteudo_utf8` só
  com MIME de texto (`text/*`, `application/json`, `application/xml`, `application/xhtml+xml`,
  `application/javascript`, `+json`, `+xml`); MIME de PDF, binário ou imagem com texto cru recusa (código 2).
- R7. **Execução.** No mesmo processo, o preparador grava num temporário (removido ao final) a linha do
  cenário, byte a byte, e um arquivo de consultas vazio, e chama `freoa_verifica.porta_l.main` com
  `--cenarios-prontos` e, se pedido, `--selado`. Não reclassifica nem interpreta o resultado. O veredito
  do medidor nessas rodadas é `incompleta` por construção.
- R8. **Recibo** `porta-l-cenario-recibo/1`, em `--saida` e no diretório do cenário: identificação e
  rótulo, SHA-256 da linha, versão e caminho do pacote, versão do Python, por recurso rotas, status,
  `Content-Type`, tamanho, SHA-256 e `vezes_servido`, requisições em ordem (método, URL, recurso,
  desfecho `servida`, `nao_prevista` ou `navegador_pedido`), `estado`, `recursos_nao_pedidos`, código e
  classe do medidor, e o que o operador confere (`preparacao`, `pre_condicoes`, `preparacao_comum`,
  `criterios`, copiados sem interpretação). O recibo é material selado e fica fora do repositório.
- R9. **Estado.** `servido`: todo recurso servido ao menos uma vez e nenhuma tentativa de rede real.
  `nao_reproduzido`: algum recurso nunca foi pedido. `rede_tentada`: houve tentativa de rede real
  (prevalece). Requisição `nao_prevista` não muda o estado sozinha; fica no recibo.
- R10. **Códigos de saída.** 0: `servido` e o medidor executou o caso (classe diferente de
  `nao_executado`); não significa que o produto passou, a classe está no recibo. 1: `nao_reproduzido`,
  ou caso `nao_executado`. 2: entrada recusada, antes de criar qualquer coisa. 3: rede real tentada ou
  erro interno.
- R11. **Saída padrão.** Com `--selado`, só `{"estado", "classe"}`; sem id, citação, rota, corpo nem texto
  livre. Recusa imprime só um código fixo de erro. A saída do medidor é sempre retida.
- R12. **Rótulo.** O preparador não edita o que o produto grava na home. O objeto rotulado é o
  diretório do cenário (nome igual a `nome_recibo`) e o recibo. Nada recebe marca de captura oficial.

## Limites aceitos

- O preparador serve uma resposta fixa por recurso; cenário que exija sequência de respostas diferentes
  na mesma rota não cabe em `porta-l-fixture-spec/1`.
- O transporte só classifica desafio em resposta de erro e em redirecionamento; corpo de desafio em
  status 200 é classificado pelo conector, não pelo preparador.
- A taxa por host do transporte vale: vários recursos no mesmo host alongam a execução.
- O gancho de auditoria não tem remoção; fora do cenário fica inerte.
