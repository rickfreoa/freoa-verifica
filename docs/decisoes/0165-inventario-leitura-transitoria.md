# 0165: falha de leitura do inventário antes da linha de base é reesperada

Nota de execução da 0089 §2.2 e da 0163. Decisão do Fable (task `tinv1`). Vale para a sessão assistida
e para a rota 0098, que usam a mesma `Vigilancia`.

## Contexto

Uma sessão da carga parou com `INVENTARIO_ASSISTIDO_INDISPONIVEL_LEITURA` antes da linha de base,
depois de outras terem passado. A ausência de preferências já era reesperada; um `OSError` era fatal na
primeira ocorrência. A causa real não foi provada: a classe da exceção não é registrada.

## Decisão

1. Antes da linha de base, `OSError` no inventário é inventário pendente: a leitura inteira é refeita
   na chamada seguinte.
2. O prazo é o mesmo (`PRAZO_INVENTARIO_INICIAL_S`). Vencido, o motivo é
   `..._LEITURA` se a última pendência foi falha de leitura, e `..._PRAZO` nos demais casos.
   O prazo vale também para a pendência surgida depois de uma leitura completa e antes da linha de
   base: ela só se resolve com leitura boa antes do prazo. Isso alcança a ausência de preferências,
   que antes, nesse caso, aceitava a recuperação tardia. Pendência resolvida no prazo não limita o
   instante da linha de base.
3. Leitura que falha não liga `inventario_lido` nem forma linha de base. A linha de base só nasce de
   uma leitura completa e bem-sucedida. Os 10 s de assentamento seguem contados como antes.
4. `EXTENSAO_DESEMPACOTADA`, `EXTENSAO_INTERCEPTADORA` e `..._FORMATO` continuam imediatas.
5. Depois do assentamento nada muda: `componentes_admitidos` e `barreira` recusam na hora.

Motivos públicos, ordem dos códigos da 0163, recibo, portão, robots, teto, taxa e 0097 não mudam.

## Testes alterados

Em `tests/test_assistida_0089_ambiente.py`, `test_manifesto_indisponivel_ou_invalido_nao_aguarda` e
`test_manifesto_componente_nas_preferencias` exigiam recusa imediata nos casos de `..._LEITURA`
(manifesto ausente). Passam a exigir pendência sem linha de base e a mesma recusa, com o mesmo código,
no prazo. Os casos de `..._FORMATO` não mudam.
