A enumeração federal suspensa deixava o núcleo sem fila. `acervo indexar-federal --nucleo` resolve agora cada entrada não pendente por normas.leg.br e insere somente candidatos cuja URN traga data completa e identidade coincidente, literalmente devolvidas pela fonte.

Entradas pendentes não geram requisições. Indisponibilidade interrompe o lote, retomadas preservam linhas existentes e marcas de captura, e cada inserção usa SAVEPOINT próprio. Resultado incompleto retorna `parcial`, exit 2. A alteração não cria obras, capturas ou selos; sem a flag, o caminho anterior permanece.

Validação focal: 84 testes passaram com cópias temporárias dos dois arquivos da Task 3.1 disponíveis em `origin/main`. Cinco mutações em memória foram detectadas. Auditoria independente Sol: APROVA, condicionada à validação dos consumidores. Resultados ampliados e limitações constam no relatório.

Pendência de integração: esta base não contém `data/nucleo_titular.json` nem `tests/test_nucleo_titular.py`. Esses arquivos não foram adicionados ou alterados, conforme o escopo. Integrar a Task 3.1 antes do aceite; numerar a decisão XXXX. Nenhuma execução ao vivo, commit ou push.

Consumidores: 1.315 passed, 65 failed, 18 skipped. Controle na base reproduziu as 33 falhas de agendamento/sondas e uma do navegador; restri??es de sandbox, destino de tempor?rios e enumera??o de processos impedem o aceite integral neste ambiente. Ruff catraca: exit 0.
