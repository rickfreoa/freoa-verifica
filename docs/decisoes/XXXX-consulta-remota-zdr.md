# Consulta remota ZDR e coleta no home lab

Estado: registro de implementação da arquitetura informada pelos titulares em
13/12/2026; validação operacional e aprovação do marco pendentes.

Referência: tarefa 2, base 7cd0196; decisões 0048, 0080, 0097, 0067 e 0089 preservadas.
Coleta e bruto ficam no home lab/IP doméstico. Não há troca de rota para superar
recusa. A proposta de coletor em provedor fixo da tarefa 1 não foi aprovada e fica
superada quanto ao local pretendido; seus utilitários passam a deploy/homelab.

A nuvem só recebe acervo derivado aprovado, pelo caminho caixa/reverificação/
attestation existente. Pseudonimização é futura: dados pessoais não podem ser
enviados à caixa ou à nuvem antes desse gate. Não se altera critério de verified,
transporte de captura, recibos, aritmética temporal ou contratos das ferramentas.

Modo explícito --zdr-config: MCP HTTP com OAuth delegado ao IdP, validação local
RS256, issuer/audience/expiração/escopo e dois subjects. Read-only/offline existente
e SQLite em memória para temporários. Sem logs de consultas/resultados, sem dumps,
filesystem estrito e tmpfs; Caddy local termina TLS. Stdio conserva comportamento.
Faixas públicas Anthropic são parâmetro datado, sem atualização automática;
identidade do usuário depende de OAuth, não da faixa. Tailnet para administração
e clientes locais. Não há backup do host de consulta.

Canário local é necessário, insuficiente para Linux: canário real e auditor sem
bloqueador precedem liberação. Hipervisor, provedor do modelo, persistência nos
clientes e perda de perícia com journal RAM permanecem limites declarados.
