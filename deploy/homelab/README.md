# Coleta no home lab e publicação atestada

Coleta, bruto e backup ficam no home lab com IP doméstico. A consulta remota vai para ../consulta/. A pseudonimização é futura: não enviar dados pessoais à caixa de entrada nem à nuvem antes da aprovação do acervo derivado. Os timers e manifestos desta pasta preservam os comandos da tarefa 1.

Requer GitHub CLI com `gh attestation verify`; a versão do APT pode não ter
esse subcomando. Preparar uma versão compatível por canal administrativo
aprovado antes de instalar. O preflight falha explicitamente se não houver
suporte, sem dispensar a attestation nem trocar o mecanismo de confiança.

O provisionamento não foi executado contra provedor. A decisão
`docs/decisoes/XXXX-coletor-em-servidor-fixo.md` é **proposta**, não autorização
de ativação. Um marco depende de suíte verde e auditor sem bloqueador.

## Preparação e ordem

1. Obter aprovação da proposta e resolver a questão de mudança operacional de host.
   Manter um único host ativo; não testar fontes recusadas a partir de outro host.
2. Criar dois repositórios distintos. Informar seus nomes em `PACOTE_REPO` (o
   principal público que já publica a wheel) e `CAIXA_REPO` (caixa de entrada).
   Inicializar a caixa com um commit; nenhum código da caixa será executado.
3. No home lab dedicado, manter a sessão SSH inicial aberta e acesso de console
   do home lab disponível. O perfil OpenSSH desta implantação usa porta 22.
   A política UFW substitui regras anteriores: entrada negada, apenas OpenSSH,
   saída permitida. Não aplicar a máquina que hospede outros serviços.
4. Copiar estes scripts/unidades de um commit revisado para diretório de root,
   com ancestrais de root, sem escrita por grupo/outros e sem links. Instalar
   os parâmetros fora do checkout, em `/etc/fvcoletor/parametros.env` (root 0644).
   O exemplo contém campos obrigatórios vazios; não é executável como configuração.
   Não usar `source`: o formato é literal e rejeita expansão de shell.
5. Criar `/etc/fvcoletor/administradores.json`, root 0600, array não vazio de
   objetos com `usuario` e `chave`. Cada pessoa tem conta própria e exatamente
   uma chave Ed25519 (inclusive hardware `sk-ssh-ed25519`); sem comentário na
   chave. Não há chave de exemplo versionada. Chaves compartilhadas são recusadas.
   O script confere a chave com `ssh-keygen`, configura `authorized_keys` e sudo
   sem senha por conta individual; nunca habilita senha ou root no SSH.
6. Produzir e revisar fora do servidor um lock de Playwright para Python 3.12
   no Ubuntu 24.04: todas as dependências transitivas com `==` e hashes SHA-256.
   Indicar o caminho absoluto em `PLAYWRIGHT_LOCK` e a versão em
   `PLAYWRIGHT_VERSAO`. O script instala com `--require-hashes`; não há resolução
   de versão solta. Esse lock é parâmetro operacional, não um hash inventado.
   Chromium é o empacotado por essa versão, com dependências do Playwright;
   versão e SHA-256 do executável constam no registro local e por coleta.
7. Criar token fine-grained exclusivo da caixa, apenas **Contents: read/write**
   e metadados obrigatórios, sem outro repositório e sem escopos Actions,
   Administration, Workflows ou acesso ao principal. Guardá-lo somente em
   `/etc/fvcoletor/caixa-token`, root 0600. Systemd entrega uma cópia via
   `LoadCredential`. Não colocar token nos parâmetros, histórico ou checkout.
8. Executar `sudo bash provisionar.sh /etc/fvcoletor/parametros.env`.
   Reexecução reutiliza instalação atestada e hashes quando corretos e só
   atualiza configurações divergentes. A wheel da versão fixa e seu lock seguem
   o mecanismo de `scripts/instalar-freoa-verifica.sh`: attestation obrigatória,
   workflow emissor, tag, runner hospedado e pip com hashes. Não há opção de
   dispensar proveniência. Downloads administrativos de distribuição/envio usam
   curl/gh como os scripts de release; coleta de fontes continua no transporte
   do produto, sem modificação.
9. Conferir `sudo bash provisionar.sh --verificar /etc/fvcoletor/parametros.env`.
   O modo só consulta; retorna 1 para divergência. Não instala dependência, não
   cria diretórios, não recarrega serviço, não consulta IP externo e usa `-B`
   para não gravar bytecode. Inclui estado efetivo de SSH, UFW, APT, journald,
   contas, hashes, Chromium e timer. Match de SSH condicionado a origem remota
   ainda exige conferência operacional da origem real pelo administrador.
10. Testar nova sessão com **cada** administrador antes de encerrar a sessão
    inicial. O script executa `sshd -t` e verifica política efetiva antes de
    reload (nunca restart de SSH); em falha restaura o drop-in anterior.
    Nenhum comando termina a sessão corrente. Confirmar console/SSH após reboot.

Nenhuma credencial ou conta de provedor é necessária para revisar/testar estes
arquivos. Dependem do operador apenas configuração e implantação reais.

## O que o timer executa

Diariamente às 05:43 UTC, com até cinco minutos de dispersão, como `fvcoletor`
sem shell e sem grupos adicionais. Venv/código/Chromium em `/opt/fvcoletor`, de
root; escrita do serviço só em `/var/lib/fvcoletor`, com temporários nessa pasta.
O serviço não oferece listener; saída é necessária para fontes e caixa.

O runner chama, em ordem, os comandos existentes:

```text
fv acervo manter --json
fv acervo conferir --estrito --gravar-manifesto <saida>/bateria.json --json
fv snapshot export <saida>/snapshot.tar.gz --json
```

Falha de qualquer comando ou JSON cujo status não seja `ok` encerra a sequência
e impede envio. Isso inclui `manter` parcial, que na CLI pode sair com código 0.
O manifesto JSON
fica ao lado da saída, inclusive em falha, e registra argv/código de saída,
início/fim UTC, hostname, hash de machine-id, provedor, IP público de saída
declarado obrigatoriamente, versão do pacote e versão/hash do Chromium.
O digest do snapshot e da bateria ligam os arquivos. IP nunca é obtido por
serviço externo. O transporte, recibos, `captura.py` e contrato D5 não mudam.
O envio tem `envio.json`/`envio.log` próprios, pois acontece depois do fechamento
do manifesto da coleta. Logs e acervo ficam fora do Git e devem ter retenção
operacional e backup; o journald tem teto de 256 MB/14 dias (64 MB em runtime).

**Lacunas:** manter renova acervo já inicializado; não substitui a seleção de
escopo e carga inicial. Existem `acervo indexar-federal` e `acervo carregar
--fase`, mas não são agendados sem decisão de escopo. Não existe captura
assistida não interativa: `sessao` exige TTY e confirmação e nunca entra no
timer. Instalar Chromium não ativa rota automatizada nem autoriza uma fonte.
Preparar o acervo inicial público com os comandos/decisões já autorizados,
preservando bloqueios e recibos. Acervo vazio não é publicável pelo gate.

## Publicação fora do servidor

O runner cria release na caixa contendo exatamente snapshot, checksum,
`manifesto-execucao.json` e `bateria.json`. Ele não recebe chave de assinatura
ou permissão no principal. Falha de envio preserva todos os bytes localmente;
não há retry que substitua assets. Retomar envio desses mesmos quatro arquivos
sob tag nova na caixa é operação administrativa, nunca recaptura para contornar
uma fonte. Não executar mais de um runner manual simultaneamente ao timer.

No principal, configurar `COLETOR_CAIXA_REPO` como variável e
`CAIXA_LEITURA_TOKEN` como secret fine-grained de **Contents: read**, somente
da caixa. Preparar o ambiente `snapshot-publicacao` e suas regras de revisão.
O workflow só valida/publica na main. Agenda e `workflow_dispatch` selecionam
a última release publicada da caixa; ausência de arquivo ou falha aborta.

`snapshot-coletado.yml` chama a mesma CI reutilizável da release, instala o
produto do commit confiável, baixa só os quatro assets, confere manifesto,
formato, hashes internos/externos, esquema pelo instalador do produto e S4
estrita antes/depois de instalação em home limpo. Não roda scripts da caixa.
`validar_publicacao.py` compõe funções existentes de snapshot/S4; não implementa
outro extrator ou instalador. Snapshot sem blobs suficientes também falha S4.

Um artifact imutável deste run transporta os bytes aprovados para job distinto.
Só esse job tem `contents: write`, `id-token: write`, `attestations: write` e
`actions: read`. O mesmo `attest-build-provenance` de release.yml atesta
snapshot **e manifesto como anexo**, além de bateria e relatório de reverificação.
Somente depois cria release no principal sob `snapshot-coleta-<sha256>`.
Não substitui release/assets existentes: segunda publicação do mesmo digest
falha fechada, preservando a publicação anterior. Não altera a release do pacote.

A assinatura fora do servidor protege a chave, **não protege o conteúdo contra
servidor comprometido**. A defesa do conteúdo é a reverificação no workflow;
ela detecta inconsistências, não falsificação coerente de banco, recibos e
manifestos pelo servidor. Auditar fontes continua necessário.

Publicar um asset assinado não o inclui automaticamente no catálogo embutido
`snapshots-oficiais.json`. Essa promoção/vinculação continua com o orquestrador
e auditoria existentes. O gate usa `aceitar_nao_vinculado=True` somente no home
descartável de validação, nunca muda o contrato de instalação do usuário.

## Pessoas e chaves

Entrada: gerar chave individual no computador da pessoa; incluir conta/chave no
JSON externo, executar provisionamento, testar SSH e sudo em sessão separada.
Administradores têm sudo completo; alterações de parâmetros exigem root.

Rotação: conservar a sessão e console, preparar chave nova, substituir a chave
da pessoa no JSON, reaplicar e testar a nova chave antes de descartar a antiga.
`authorized_keys` fica exatamente com a chave declarada; não concatena chaves.

Saída: retirar a pessoa do JSON, reaplicar (AllowUsers deixa de autorizá-la),
revogar chave/token na origem, remover o sudoers individual
`/etc/sudoers.d/fvcoletor-<usuario>`, validar com `visudo -cf /etc/sudoers`,
expirar/bloquear a conta e remover sua chave. Fazer isso por outro administrador;
o provisionamento não apaga conta/home nem encerra sessões existentes. Conferir
sessões remanescentes pelo procedimento humano de desligamento.

## Backup e restauração

Parar o timer, aguardar `fvcoletor.service` ficar inativo e copiar integralmente
`/var/lib/fvcoletor` (banco, blobs, recibos, bloqueios e saídas), configuração
de `/etc/fvcoletor` e registro de instalação em armazenamento externo cifrado.
Credenciais não acompanham snapshot público. Registrar hashes do backup,
versão, razão operacional e identidade do host em registro privado. Não copiar
perfil pessoal ou material de cliente. Retomar timer após backup consistente.

Restauração: desligar coletor anterior e impedir execução concorrente, obter
autorização de troca operacional, provisionar o novo host com mesmas versões,
parar timer, restaurar dados conferidos por hash e dono `fvcoletor`, renovar token
da caixa e verificar todo o estado. Preservar recusas e escopos: nunca remover
bloqueio ou rodar comando de reabertura automaticamente. Rodar S4 offline e
conferir o manifesto antes de retomar timer. O próximo manifesto registrará o
novo host. Nenhum teste de restauração ou coleta real foi executado nesta tarefa.
