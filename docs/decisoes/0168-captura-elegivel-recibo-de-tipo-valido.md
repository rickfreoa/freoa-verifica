# 0168 — Seleção de captura considera só recibo de tipo válido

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
8. Direção do leitor: quem seleciona, ordena, data, conta para cobertura ou emite
   campo do recibo considera só captura elegível. Quem restringe (conferência de
   proveniência, marca de caminho vetado, unicidade de julgado ou exclusão de
   manifesto) considera todas as capturas. Captura inelegível nunca retira restrição.
9. Em leitor que restringe, campo necessário à conferência fora do tipo conta
   como restrição presente ou produz `unavailable`. Nunca conta como recibo
   permitido nem levanta exceção não tratada.
10. Recibo permitido, que afasta uma restrição, é somente o elegível.
11. Todo acesso SQL à tabela `capture` em `freoa_verifica/`, fora de
    `store/migrations/`, consta de inventário testado com a classe do leitor.

12. Em leitor que restringe, a presença de captura inelegível equivale à da mesma
    captura marcada. A restrição cede apenas a recibo permitido (item 10). Quando
    existe recibo permitido, a leitura é admitida como seria se todos os recibos
    tivessem tipo válido. Em tabela `capture` que não tem as colunas do predicado
    (esquema anterior às migrações), o leitor de contagem de cobertura não aplica
    o predicado e não levanta exceção.

A contagem de capturas inelegíveis em comando de saúde fica para a 1.4.1.
