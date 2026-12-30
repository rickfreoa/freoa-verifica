# XXXX — Seleção de captura considera só recibo de tipo válido

Complemento da decisão 0112, item 8. Numeração reservada ao supervisor.

1. Uma captura é elegível quando `fetched_at`, `url` e `sha256` são texto e
   `final_url` é texto ou nulo. A camada `store` define uma única expressão SQL
   para esse predicado, compartilhada com a validação dos recibos do snapshot.
2. Apenas capturas elegíveis participam da seleção canônica, ordenação, emissão
   de evidências, corte de acervo, monotonia (0034), derivados, carga, cotejo e
   fila do conector.
3. A seleção não converte, apaga ou reescreve capturas. `capture` permanece
   imutável; não há migração de dados.
4. Obra sem captura elegível recebe o mesmo tratamento de obra sem captura:
   nenhuma dimensão `verified`, nenhuma exceção e resposta serializável em JSON.
5. Acervos cujos recibos são todos de tipo válido conservam os mesmos resultados.
6. A situação cadastral e o aviso de envelhecimento selecionam apenas recibos
   elegíveis. A cobertura do snapshot agrega apenas esses recibos.
7. A exportação exige recibos de tipo válido, assim como a instalação. Se essa
   condição não for satisfeita, retorna `snapshot_recibo_tipo_invalido` antes de
   criar o destino. A origem permanece intacta.

A contagem de capturas inelegíveis em comando de saúde fica para a 1.4.1.
