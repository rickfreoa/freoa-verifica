# XXXX — Núcleo com histórico e captura servida

Data: 2026-12-19. Task 9.3b. Numeração reservada ao supervisor.

## Definição de “com histórico” (item c da decisão do Fable)

Um item do núcleo conta somente com captura da release instalada pela rota
0098, modalidade `navegador_automatizado`, recibo conferido e status 200;
página-base cujo caminho, na URL inicial e na final, não termine em
`compilado.htm` ou `compilada.htm`; todas as conferências anteriores de
origem, identidade, bytes, modelo e monotonia; e a mesma captura servida por
`_rebuild_from_db`. Para o ADCT, continuam obrigatórios cabeçalho e dispositivo
com texto. Captura legada, de snapshot, compilada ou deslocada não conta.

`com_redacao_anterior` é a quantidade de dispositivos com duas ou mais
redações no modelo persistido, não uma inferência de vigência. Histórico é
somente o que a página oficial conserva. Redação anterior ausente da fonte
continua `redacao_anterior_ausente_na_fonte`, nunca inferida. Zero em diploma
cuja página tenha marcação de tachado deve voltar ao Fable. Emendas
constitucionais como obras próprias continuam na 1.4.1.

Este incremento não captura o home real, não certifica a release instalada,
não produz `verified` e não consulta vigência. Aplica a conferência do recibo
persistido; instalação e certificado continuam sendo provas operacionais.

## Revisão pontual da 0141

Na retomada local, recibo de navegador deixa de ser condicional: modalidade
diferente, snapshot ou recibo inválido dão `captura_legada`. Página compilada
dá `pagina_compilada`. Captura que não seja a servida dá
`captura_nao_servida`. Continuam válidos os motivos anteriores quando falha
uma conferência anterior, como origem, vínculo com a obra ou quarentena.

Retomada e cobertura usam `_conferir`. Capturas locais inadmissíveis não são
marcadas e não dispensam a tentativa de rede. Se o resultado da tentativa
também for inadmissível, retém-se o motivo. A retomada admissível ocorre
antes de pré-voo, limite e orçamento. Commit continua sendo pré-requisito da
marca. Marca antiga que deixe de conferir permanece intacta, mas não conta;
a carga não apaga nem substitui essa marca.

Para não duplicar o critério de seleção nem alterar `service.py`, a carga
usa uma visão do serviço sobre a conexão existente, em somente leitura,
e chama o próprio `_rebuild_from_db`. Essa visão não abre nem fecha conexão,
não inicializa home e não executa reparo de anos.

## Tabela fechada de indisponibilidades

`planalto:http_403` e `planalto:http_429` registram abertura do disjuntor e
interrompem, sem retenção. `http_404` e `http_410` retêm como
`ausente_na_fonte`. `pagina_base_sem_candidata` retém com esse próprio motivo
e segue a fila. `STATUS_NAVEGADOR_RECUSADO`, assim como motivo desconhecido,
continua interrompendo como `fonte_indisponivel`. Não se extraem códigos de
mensagens compostas. A interpretação dos status na rota é da Task 9.3a.

## Detalhe aditivo da cobertura

`nucleo.itens` contém uma entrada por linha do arquivo do núcleo, na mesma
ordem, inclusive identidades pendentes. Campos: `rotulo`, `estado`,
`capture_id`, `url`, `fetched_at`, `sha256`, `modalidade_acesso`,
`dispositivos`, `com_redacao_anterior`.

`estado` é `ok` somente para marca admissível; caso contrário é o motivo da
conferência, a retenção conhecida ou `pendente`. Entrada com `conferir=true`
permanece pendente. Metadados identificam a captura marcada, inclusive
quando recusada; sem marca são nulos. Contagens vêm do modelo dessa captura;
sem modelo legível são zero, sem converter o estado em `ok`. CF e ADCT
compartilham a captura e contam os dispositivos de seus respectivos escopos.

O denominador permanece o arquivo inteiro e o numerador permanece o número
de entradas identificadas com marca admissível. Os critérios de carga 2 e
de universo não enumerado da 0141 não mudam. A CLI já serializa o retorno
integral da cobertura e não precisa de alteração.

## Validação

Testes offline com homes temporários e capturas sintéticas rotuladas no
gerador. Cobrem recibos, snapshot, URLs, captura servida, marca antiga,
monotonia, quarentena, identidade, continuidade da fila, disjuntor, retomada,
commit, CF/ADCT, 50 itens e limite zero. Nenhuma fixture real é alterada.
Contagens e limites da execução estão no relatório da task; testes locais
não substituem auditoria D5 nem prova contra a fonte real.
