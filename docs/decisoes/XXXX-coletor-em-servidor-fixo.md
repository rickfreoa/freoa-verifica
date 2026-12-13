# XXXX — Coletor em servidor fixo

Estado: **proposta**. Data: 13/12/2026. Registro pelo Desenvolvedor, sem aprovação
do titular e sem autorização de ativação de fonte ou avanço do marco.

Propõe-se transferir apenas a coleta pública para um servidor próprio contratado
em provedor brasileiro, Ubuntu 24.04 LTS. Consulta permanece local, por MCP stdio
sobre snapshot integral. Não haverá serviço de consulta no servidor.

O host será fixo e único por vez, com o mesmo User-Agent identificado da 0048.
Não se habilita outra rota de captura nem se altera `verified`, transporte,
recibo, modalidade de acesso ou contrato público. Chromium instalado não constitui
aprovação de navegador automatizado: continuam as exigências fonte a fonte da
0097 e a 0080 para Câmara; a sessão assistida das 0067/0089 continua interativa.

Troca de host somente por razão operacional documentada (falha de equipamento,
capacidade ou término contratual), nunca para ocultar origem ou superar recusa.
Registrar motivo, instantes de desligamento e ativação, hashes de machine-id,
provedor e IP de saída nos registros operacionais externos ao repositório.
Preservar o estado de bloqueios e recusas na migração. Não manter coletores ativos
em paralelo. Recusa observada em um host nunca é retestada em outro para superá-la;
não se apagam bloqueios nem se reabre fonte automaticamente na restauração.

Teste de provedores antes da contratação somente mede disponibilidade geral,
sem fonte recusada como alvo de seleção. Registra recusa como recusa, sem mudar
User-Agent, IP ou rota, sem perfil pessoal, CAPTCHA, proxy ou simulação humana.
Não equivale a nova autorização de fonte. A implantação depende da decisão
do titular sobre a compatibilidade desse procedimento com a 0097.

Questão aberta ao titular: escolher provedor pelo resultado de teste de
disponibilidade é compatível com a 0097, ou tal escolha já configura seleção de
origem para superar recusa? Até decisão, não selecionar provedor pela aceitação
das fontes nem realizar teste comparativo para esse fim.

O host consta apenas do manifesto lateral por execução, vinculado ao digest do
snapshot. Não há proposta de alteração dos recibos nesta implementação. Assinatura
e publicação ficam fora do servidor, após reverificação no repositório principal.
A assinatura protege a chave; não garante que servidor comprometido tenha
capturado conteúdo autêntico. A bateria determinista é necessária, mas não prova
autenticidade contra falsificação coerente de todos os bytes pelo coletor.
