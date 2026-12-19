# 0153 — Notas de release não são desafio

Data: 19/12/2026 · Versão: 1.4.0 · Complemento à 0045

## Contexto

O instalador recusou uma release oficial porque suas notas citavam marcadores de desafio.
As três correções anteriores perderam validação estrita do JSON ou garantias do detector comum.

## Decisão

- N1. Só o valor de `body` da raiz fica fora da varredura de marcadores de corpo, em resposta
  200 com JSON estrito da release da tag pedida (`v<__version__>`), raiz objeto, `assets` lista
  e `body` texto, nulo ou ausente. A reserialização sem esse campo deve ser codificável em UTF-8.
- N2. Todo o restante do documento é varrido: chaves e valores em qualquer profundidade,
  inclusive os demais campos da raiz e o conteúdo de `assets`.
- N3. Cabeçalho de borda (`_HEADER_MARKERS`) é sempre desafio e prevalece sobre a leitura
  do corpo pelo detector, inclusive com corpo ilegível. A transformação não propaga falha de leitura.
- N4. Qualquer dúvida mantém a detecção completa sobre o corpo original: JSON inválido,
  truncado, com lixo, constante não JSON (`NaN`, `Infinity`, `-Infinity`), chave duplicada
  em qualquer profundidade (após decodificar escapes), aninhamento excessivo, tipo errado,
  outra tag ou status diferente de 200. Surrogate solto em qualquer campo, inclusive nas
  próprias notas, também mantém a detecção integral.
  Na rodada 2, a isenção também exige bytes exatamente iguais ao texto em UTF-8 e,
  fora do membro `body` da raiz, grafia ASCII sem escapes JSON nem `<`. Os membros
  são localizados com o decodificador JSON após a validação estrita, sem regex de validação.
  Isso impede a reserialização de criar scripts filtráveis, alterar a precedência dos
  marcadores ou perder marcadores existentes apenas na vista dos bytes originais.
- N5. O detector comum continua sendo o único. O desfecho é
  `Unavailable("desafio_<tipo>", "ambiental_desafio")`, com evidência sobre o corpo original,
  `url_final` quando houve redirecionamento e bloqueio dos hosts na guarda. O parâmetro
  `corpo_de_desafio` integra a política e a revalidação de capturas; com `sink` é ignorado.
- N6. `challenge.py`, `_BODY_MARKERS`, `_HEADER_MARKERS` e `ASSINATURAS_VERSAO` não mudam.

## Limite aceito e escopo

O campo `marcador` da evidência continua calculado sobre o corpo original, como em `main`.
Pode nomear um marcador citado nas notas quando o desafio veio de outro campo ou de cabeçalho;
o motivo (`reason`) e a categoria continuam corretos.

A transformação é função de módulo, estável por identidade, aplicada só à API da release.
Asset binário e checksum não recebem o parâmetro. Nenhuma alteração nas notas publicadas,
na política de acesso às fontes ou no contrato MCP/REST.

Recusa conservadora adicional: releases legítimas em outras codificações, com Unicode,
escapes ou `<` fora das notas voltam à detecção integral e podem ser recusadas por marcadores
nas próprias notas. Unicode, escapes e Markdown dentro do valor de `body` continuam admitidos
em UTF-8. A restrição não usa tabela de marcadores nem detector paralelo; amplia a dúvida de N4.
