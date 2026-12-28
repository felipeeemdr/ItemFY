# ItemFY — Auditoria de segurança

**Escopo:** revisão estática do código local fornecido, esquema SQLite, templates, JavaScript, uploads, autenticação, sessão, autorização de rotas, fluxo de entrega e invariantes de concorrência. Não foi executado teste contra serviços externos ou infraestrutura de terceiros.

## Achados validados no código e correções aplicadas

### S1 — Tentativas de login sem limitação
- **Risco anterior:** tentativas ilimitadas permitiam brute force online contra contas locais.
- **Correção:** contadores persistentes no SQLite, chaves derivadas por HMAC, 5 falhas por combinação de e-mail + origem e 30 falhas por origem em 15 minutos; bloqueio de 15 minutos. Contas inexistentes passam por uma verificação bcrypt fictícia para reduzir enumeração por diferença de tempo. A resposta continua genérica.
- **Limite:** a chave de origem usa `REMOTE_ADDR`; não confia em `X-Forwarded-For`. Atrás de proxy, configure um proxy confiável antes de interpretar IP encaminhado. O rate limit local não substitui WAF ou proteção distribuída em produção.

### S2 — PINs de quatro dígitos sem trava de tentativas
- **Risco anterior:** brute force dos códigos de retirada, coleta e entrega.
- **Correção:** 5 erros bloqueiam a etapa do PIN por 15 minutos; a tentativa é contada e o estado fica no SQLite.
- **Limite:** o PIN permanece com quatro dígitos por compatibilidade do fluxo. Para operação de maior risco, considere seis dígitos, expiração por etapa e confirmação adicional.

### S3 — Sessões não revogadas após troca de senha
- **Risco anterior:** outras sessões existentes poderiam permanecer válidas até expirar.
- **Correção:** coluna `SESSAO_VERSAO`, verificada em cada requisição autenticada; a troca de senha incrementa a versão e invalida os cookies anteriores.
- **Limite:** sessões anteriores a esta migração recebem a versão atual na primeira requisição após a atualização, para preservar compatibilidade. Depois dessa migração, a revogação funciona por versão.

### S4 — Conta de entregador podia abrir rotas de usuário/empresa
- **Risco anterior:** o redirecionamento no login não impedia acesso manual a outras URLs.
- **Correção:** filtro de rota mantém contas com perfil de entregador no portal operacional, liberando apenas central, expediente, entregas, configurações, segurança, notificações e saída.

### S5 — Um entregador poderia tentar aceitar pedidos concorrentes
- **Risco anterior:** a checagem de pedido ativo ocorria antes do UPDATE; duas requisições concorrentes podiam passar pela checagem inicial.
- **Correção:** triggers SQLite impedem que a mesma conta de entregador fique ligada a duas entregas ativas (`ACEITA`, `COLETADO`, `EM_ROTA`). A rota trata o conflito e informa que há entrega em andamento.

### S6 — Fotos dos itens servidas diretamente em `/static`
- **Risco anterior:** qualquer pessoa com o caminho do arquivo poderia tentar abrir uma imagem sem passar pela autorização do objeto.
- **Correção:** novas fotos vão para `private_uploads/items`; rota autenticada permite acesso apenas ao proprietário ou a participante de uma correspondência do item; migração move arquivos legados quando consegue confirmar o caminho e existência.
- **Atenção:** depois da migração, confira se `static/uploads/items/` está vazio. Se houver arquivo legado que não pôde ser movido por permissão/arquivo bloqueado, não publique a pasta até tratá-lo.

### S7 — Ausência de headers de proteção do navegador
- **Correção:** CSP, `X-Content-Type-Options`, `Referrer-Policy`, `X-Frame-Options`, `Cross-Origin-Resource-Policy`, `Permissions-Policy` e `Cross-Origin-Opener-Policy`. HSTS e cookie `__Host-` só são ativados quando `ITEMFY_COOKIE_SECURE=1` em HTTPS.
- **Nota:** CSP libera os CDNs utilizados (unpkg e Google Fonts), além de tiles OpenStreetMap e Nominatim. Se o provedor mudar, atualize a allowlist em vez de abrir `*`.

### S8 — Verificador de banco confundia dados reais de demonstração com cenários fictícios
- **Risco anterior:** se o usuário criasse itens manualmente nas contas prontas, o `check_database.py` podia falhar por detectar registros vinculados às contas.
- **Correção:** agora valida estrutura, chaves estrangeiras e perfis de acesso; itens, chats, matches e pedidos criados manualmente são permitidos e preservados.

### S9 — Password spraying com variação de e-mail
- **Risco anterior:** o contador limitado apenas à combinação e-mail/origem podia ser contornado tentando muitos e-mails diferentes a partir da mesma origem.
- **Correção:** limite adicional por origem (30 falhas/15 minutos), além do limite por e-mail + origem (5 falhas/15 minutos), ambos persistidos no SQLite.
- **Limite:** em produção atrás de NAT/proxy, esse limite deve ser calibrado para não bloquear usuários legítimos que compartilham a origem; use WAF/rate limit distribuído na borda.

### S10 — Arquivos órfãos em cadastros de entregador rejeitados
- **Risco anterior:** a foto podia ser gravada antes de concluir validações de CPF, duplicidade ou perfil, deixando arquivos sem referência no banco após um retorno antecipado.
- **Correção:** o upload só é persistido depois das validações que podem rejeitar o cadastro; falhas transacionais removem o arquivo recém-criado.
- **Limite:** permanece necessária uma rotina periódica de varredura de uploads órfãos por falhas abruptas do processo/energia.

## Controles já presentes e confirmados

- CSRF synchronizer token em todos os formulários POST encontrados nos templates.
- Consultas SQL usam placeholders; interpolação observada no SQL dinâmico está restrita a nomes de tabela/coluna definidos pelo próprio código.
- `send_message` verifica se o usuário é participante e o chat está liberado; bloqueia mensagens após match resolvido.
- `message_attachment` verifica a participação no chat, valida prefixo/path e serve anexo como download (`as_attachment=True`).
- Uploads possuem allowlist de extensões, limite de tamanho, verificação de assinatura inicial e nome UUID gerado no servidor.
- Acesso a item (`item_detail`/update status) verifica proprietário.
- Devolução exige que a conta seja parte da correspondência; criação é restrita ao usuário solicitante; estado e modo são verificados.
- O endpoint de status da entrega limita retorno aos dois participantes da correspondência.
- O servidor local inicia em `127.0.0.1`, não em `0.0.0.0`.
- Não foi encontrado uso de `eval()` nem de `|safe`/`Markup()` nos templates/código pesquisados.

## Riscos residuais / não resolvidos

1. **Hash de senha:** bcrypt com custo 12 é mantido por compatibilidade. OWASP recomenda Argon2id para projetos novos; planejar migração versionada de hash, sem quebrar logins legados. Bcrypt limita entradas a 72 bytes.
2. **Imagem:** a aplicação confere extensão, tamanho e bytes iniciais, mas não decodifica/regrava imagens nem limita dimensões em pixels. Para produção, adicione re-encoding com biblioteca de imagem mantida, limite de pixels e análise antimalware quando aplicável.
3. **Dependências:** `requirements.txt` usa faixas de versão e não tem lock/SBOM automatizado. Fixar versão testada e gerar inventário em release de produção.
4. **Geocodificação:** rate limit por usuário é em memória e por processo; cache é SQLite e o Nominatim tem política própria. Não escalar consultas com o endpoint público.
5. **Local-only:** o cookie não usa `Secure` em HTTP localhost. Para qualquer hospedagem externa é obrigatório HTTPS, `ITEMFY_COOKIE_SECURE=1`, segredo exclusivo, proxy confiável e configuração de produção.
6. **Contas de demonstração:** as três contas e a senha compartilhada são conhecidas. Só para localhost/testes; trocar ou desativar seed em produção.
7. **Dados sensíveis:** dados pessoais/empresariais e localização são persistidos em SQLite local sem criptografia integral de disco. Proteger o Windows, backup e ACLs da pasta; não compartilhar ZIP/DB com dados reais.
8. **Mapa e cotação:** coordenadas derivadas da geocodificação e tarifa aproximada não são roteamento viário nem preço de mercado verificado; pagamentos não são processados.
9. **Observabilidade:** falta alerta centralizado, trilha de auditoria de administração, retenção documentada, recuperação de conta e processo de resposta a incidentes.
10. **Teste integrado:** Flask e bcrypt não estavam instalados neste ambiente e a rede de pacotes estava indisponível. A execução real no navegador/Windows permanece pendente.

## Procedimento de reteste no Windows

1. Fazer backup do SQLite e da pasta `private_uploads`.
2. Rodar `INICIAR_ITEMFY.bat` e confirmar `check_database.py` sem erros.
3. Criar um item com foto e confirmar que o arquivo foi gravado em `private_uploads/items` e que o acesso sem login retorna para o login.
4. Entrar como outra conta sem match e confirmar que a mesma foto retorna 404.
5. Entrar nos três perfis e verificar o roteamento da conta de entregador.
6. Testar 5 logins inválidos e confirmar bloqueio temporário; não usar senhas reais no teste.
7. Em um pedido de teste, inserir PIN errado 5 vezes e confirmar bloqueio de 15 minutos; depois repetir com outro pedido para testar os demais contadores.
8. Tentar aceitar duas ofertas em abas/sessões do mesmo entregador; só uma deve permanecer ativa.
9. Alterar a senha em uma sessão e confirmar que outra sessão antiga é redirecionada para login.
10. Verificar headers no navegador/DevTools e confirmar que mapa, fontes e ícones ainda carregam com CSP.

## Revisão complementar — 28/12/2026

- Login: limitação por identidade e origem, além de verificação dummy para e-mails inexistentes; ver detalhes em S1/S9.
- Senha: cadastro e alteração agora compartilham a mesma política: 12 ou mais caracteres, maiúscula, minúscula, número e símbolo, respeitando o limite de 72 bytes do bcrypt. A interface, o checklist dinâmico e o backend validam os mesmos requisitos.
- Cadastro de entregador: a imagem só é persistida após validações preliminares, e é removida se a transação falhar.
- Testes de regressão: 15 testes automatizados passaram; isso é revisão estática e teste unitário, não substitui pentest dinâmico nem revisão externa.
