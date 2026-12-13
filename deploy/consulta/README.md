# Consulta remota com retenção zero no disco

Ubuntu 24.04 dedicado, 2 vCPU, 4 GB RAM, disco para o acervo derivado. Coleta,
bruto, backup e futura pseudonimização ficam no home lab com IP doméstico
(`../homelab/`). A nuvem não coleta e não instala navegador. Não enviar dados
pessoais: a pseudonimização ainda não existe; sua aprovação é pré-condição de
qualquer publicação que possa conter esses dados, inclusive na caixa de entrada.

O sistema de arquivos do processo MCP é somente leitura. Acervo em
`/srv/fvconsulta`, SQLite `mode=ro`, `query_only`, `temp_store=MEMORY`; sem cache
em disco, registro de consultas ou acesso ao vivo. `/tmp` e `/var/tmp` são tmpfs
privados. `--zdr-config` ativa essas restrições, OAuth e PR_SET_DUMPABLE=0;
stdio e HTTP local existentes conservam seus padrões. Logs Python são desligados
no processo ZDR, uvicorn sem access log e stdout/stderr da unidade descartados.
Consultas só no corpo POST `/mcp`; query string e GET nesse endpoint são recusados.

## Implantar

1. Revisar o commit e publicar uma release que contenha `consulta_zdr`, com wheel,
   lock de dependências com hashes e attestation do workflow release existente.
   O provisionamento recusa release antiga ou sem attestation. Não usar o checkout
   como instalação do serviço. Não há versão futura presumida no exemplo.
2. Desligar backups automáticos, snapshots de disco e snapshots com memória no
   painel do provedor. O provisionamento e a reconstrução não dependem deles.
   Não instalar agente de observabilidade, telemetria de corpo ou crash reporter.
   Remover kdump/linux-crashdump. Remover apport ou configurar `enabled=0`.
   Desativar swap em disco e entradas persistentes no fstab; zram é admitida.
   Se indispensável, swap deve usar `/dev/mapper/<nome>` com entrada crypttab
   `<nome> <dispositivo> /dev/urandom swap,cipher=aes-xts-plain64,size=256`;
   conferir o dispositivo real e testar reboot. Nunca usar chave persistente.
3. Instalar Tailscale por canal oficial aprovado e associar à tailnet dos dois
   titulares; aplicar ACL da tailnet que só permita esses usuários. Preparar contas
   administrativas com chaves individuais, sem compartilhamento; validar nova
   sessão pela tailnet e manter console antes de fechar a porta 22 pública.
   Rotação/saída: revogar chave, conta e sessão no IdP/tailnet e SSH, conferir
   sessões abertas. O script não lê perfil ou cookie do navegador pessoal.
4. Configurar um IdP externo com OAuth authorization-code/PKCE, metadata discovery
   e registro de cliente compatível com os clientes MCP escolhidos. Não há servidor
   de autorização próprio. Emitir access tokens JWT RS256 para o resource exato
   `https://DOMINIO/mcp`, scope `consulta`, `sub` individual e `client_id` (ou `azp`),
   `iss`, `aud`, `iat`, `exp`. ID tokens não são access tokens. Usar validade curta;
   remoção do subject/chave e reinício revogam acesso localmente. Não há consulta de
   revogação em tempo real: token emitido pode valer até expirar. Exportar somente
   chave pública RSA >=2048 bits para `/etc/fvconsulta/idp-public.pem`. Rotação é
   administrativa: substituir a chave confiável e reiniciar; não buscar JWKS pela rede.
   Nunca colocar client secret, token ou chave privada no checkout.
5. Copiar scripts/unidade de commit revisado para diretório root não gravável por
   terceiros. Preparar JSON a partir de `parametros.exemplo.json`, externo ao repo,
   root 0600. Preencher versão, repo, domínio, issuer e os dois subjects reais.
   Chave pública e configurações devem ter ancestrais root, sem escrita de terceiros
   ou symlinks. Preparar certificado e chave TLS em `/etc/caddy/cert.pem` e
   `/etc/caddy/key.pem`, legíveis por Caddy, chave 0640 root:caddy. Renovar por
   ACME DNS-01 administrativo ou CA própria confiável: os desafios HTTP/TLS públicos
   de ACME não atravessam a allowlist. Recarregar Caddy após a renovação.
6. Executar `sudo bash provisionar.sh /caminho/parametros.json`. É host dedicado:
   o script substitui regras UFW. Porta 443 pública apenas para `faixas.json`,
   conferidas em 13/12/2026; `other_provider` é lista opcional vazia. Sem busca
   automática dessas faixas pelo servidor. Rever manualmente antes de cada deploy.
   SSH só em `tailscale0`; 443 também na tailnet para clientes locais. Não abrir
   UDP/443. Saída liberada para dependências/Tailscale; o produto opera offline.
7. O home lab envia snapshot/manifesto à caixa; `snapshot-coletado.yml` reverifica
   e atesta como antes. Transferir e instalar **apenas** o acervo derivado aprovado
   pela rotina existente de snapshot, conferindo attestation/digest/vinculação
   oficial. Parar MCP durante substituição; acervo root, sem escrita pelo serviço.
   Não copiar o home bruto. Nenhum novo mecanismo de confiança foi introduzido.
   O workflow continua sem promover automaticamente snapshots-oficiais.json.
8. `sudo bash provisionar.sh --verificar` só lê: sistema, unidade, Caddy, firewall,
   swap/dumps e SSH. Falha fechada em comando ausente. Só então iniciar
   `systemctl enable --now fvconsulta` e executar o canário a cada deploy.
   A liberação do marco exige suíte verde e auditor independente sem bloqueador.

Caddy termina TLS no próprio servidor. Não colocar Cloudflare, CDN, load balancer
TLS ou proxy de terceiro na frente: veriam consulta em claro. DNS deve apontar
diretamente ao servidor. Restrição por IP reduz varredura, mas não distingue
usuários da Anthropic entre si: quem barra acesso é OAuth com os dois subjects.

O SDK expõe Protected Resource Metadata e challenge WWW-Authenticate. O cliente
descobre o IdP e faz o login nele; `/mcp` só valida access tokens localmente. Nenhum
token é repassado a fonte. Validar integração real de IdP e clientes antes de uso.
Para Claude Desktop/Claude Code locais, configurar URL HTTPS pela tailnet
(split DNS com mesmo nome/certificado) e OAuth. Não usar bearer compartilhado.

## Canário obrigatório, bloqueia merge e deploy

Local: `python -m pytest tests/test_consulta_canario.py tests/test_consulta_zdr.py`
com TEMP/TMP/PYTHONPYCACHEPREFIX e `--basetemp` em `C:\dev\tmp\coletor-nuvem`.
Gera acervo/chave sintéticos, sobe processo separado, envia busca com marca
aleatória e validação inválida contendo a mesma marca, encerra e varre acervo,
stdout/stderr, temporários e pasta de proxy simulada. Prova controle positivo do
scanner, inclusive marca entre blocos. Não há rede externa nos testes.

Real: criar access token curto de um titular em arquivo 0600 em `/run` (tmpfs),
por canal administrativo, sem token na linha de comando ou histórico. Rodar:

```bash
sudo bash canario.sh https://DOMINIO/mcp /run/fvconsulta-canario.token
```

Rodar da tailnet, passando pelo Caddy, sem contornar OAuth. O script valida
preflight, consulta e erro, para MCP/Caddy, enumera mounts, varre arquivos regulares
de todos os volumes (inclui `/var/lib/caddy`, `/var/log`, temporários e journal).
Erro de leitura em disco reprova. Consulta só é reiniciada depois de passar.
O operador deve apagar o token em `/run` ao terminar. Não gravar a marca em arquivo
ou comando: ela nasce dentro do processo. O teste lê discos potencialmente grandes;
reservar janela de manutenção. Em falha, serviço permanece bloqueado; investigar.

O ensaio local Windows não prova mount namespaces, PR_SET_DUMPABLE, firewall,
TLS/proxy real, journald, swap ou dumps Linux. O canário é amostral: não prova que
todo caminho futuro ou software do host é seguro, nem detecta escrita apagada,
blocos livres, RAM, memória do hypervisor ou snapshots externos. Para a garantia
no host, o sandbox da unidade é obrigatório, além do canário real. Não alegar ZDR
de produção com base apenas na suíte local.

## Reconstrução e limites

Servidor de consulta não tem backup. Reconstruir Ubuntu e configuração revisada,
novos certificados/credenciais de administração, chave pública IdP e reinstalar
acervo derivado aprovado pelo caminho atestado do home lab; verificar e repetir
canário. O backup privado do home lab não vai para a nuvem.

O hypervisor do provedor enxerga RAM e pode produzir snapshot com memória; somente
computação confidencial (SEV-SNP/TDX, com atestação) enfrenta esse limite. O
provedor do modelo (Anthropic/OpenAI) vê e guarda a conversa. Não se promete ZDR
na nuvem do modelo. Journal volátil apaga a perícia de uma invasão.

O cliente pode persistir mensagens MCP na máquina do titular. A documentação de
`mcp-remote` descreve credenciais em `~/.mcp-auth` e logs `--debug`; não habilitar
debug para conteúdo sensível. Claude Desktop: inventário exato de mensagens,
logs, retenção e diferenças de versão permanece **questão aberta**, a conferir
na versão/dispositivo efetivamente usados. A garantia do servidor não cobre clientes.

Fontes técnicas consultadas em 13/12/2026:

- [MCP authorization](https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization)
- [SDK Python oficial](https://github.com/modelcontextprotocol/python-sdk)
- [Faixas de saída Anthropic](https://platform.claude.com/docs/en/api/ip-addresses)
- [mcp-remote: configuração, credenciais e debug](https://github.com/punkpeye/mcp-remote)

Questões operacionais abertas: IdP escolhido/PKCE/registro, release ZDR atestada,
homologação dos clientes, pseudonimização, renovação DNS-01 e implantação/canário
Ubuntu. Esses pontos não foram simulados como concluídos.
