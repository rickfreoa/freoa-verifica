# 0172 - Ausência atestada na fonte: CF, art. 195, § 18

Data: 01/01/2027. Exercício da decisão humana prevista na 0034, por delegação do titular ao Fable.

## Fato

A página-base da Constituição no Planalto (sha256 `c206bbc32889646a9f8c78025488b68801751204bd652e84bf6bc80270a32e3c`, capturada em 02/01/2027 UTC) passa do § 17 ao § 19 do art. 195. A compilada traz o § 18 sem tachado (EC 132/2023), e o § 19 da página nova remete a ele. Pela 0034, a omissão impedia a promoção da captura.

## Regra

1. Lista fechada `store.repo.AUSENCIAS_ATESTADAS`, por obra e (escopo, caminho), com uma só entrada: CF/1988, `("", "art195.par18")`.
2. Em `avaliar_monotonia`, o caminho atestado não conta como perda nem integra o conjunto vigente. Indexação e renovação seguem a mesma regra.
3. O caminho atestado integra sempre os caminhos conhecidos da obra. A consulta a ele nunca autoriza `DISPOSITIVO_INEXISTENTE`.
4. Qualquer outra perda, sozinha ou com o § 18, continua rebaixando a captura.
5. Nada se desmarca: captura já rebaixada continua rebaixada.
6. A lista não atesta vigência, revogação nem texto. Entrada nova exige decisão própria.
7. Se a fonte restituir o § 18, a captura é promovida normalmente e o dispositivo volta a ser lido.
8. A obra que a indexação põe no resolver leva os mesmos caminhos conhecidos da obra reconstruída do banco (`avaliar_monotonia`). O processo que indexou e o home reaberto respondem igual.
9. Se um ancestral do caminho pedido é conhecido e falta no documento servido, a resposta é `ESTRUTURA_DIVERGENTE_ENTRE_CAPTURAS`, nunca inexistência: a página que omite o pai nada prova sobre o filho. Completa a rede de segurança da 0034 e vale para toda obra.
