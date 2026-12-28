# Checklist de release ItemFY

## Produto e interface
- [x] Preservar marca, logos por tema, paleta e sistema de ícones já aprovados.
- [x] Remover subtítulos genéricos/repetidos das páginas principais.
- [x] Manter copy essencial de privacidade, segurança e estado.
- [x] Foco visível e `prefers-reduced-motion`.
- [x] Nenhum link vazio `#` encontrado nos templates revisados.
- [ ] Conferir visualmente em navegador desktop e celular no Windows do usuário.

## Integração e dados
- [x] Referências `url_for` apontam a endpoints existentes.
- [x] Formulários POST têm CSRF.
- [x] Política de senha alinhada entre cadastro, alteração e checklist visual.
- [x] Esquema SQL e chaves estrangeiras válidos em SQLite em memória.
- [x] Migrações verificam colunas esperadas.
- [x] Contas de demonstração são preservadas e não recebem cenários fictícios.
- [ ] Executar `check_database.py` no Windows com dependências instaladas.
- [ ] Testar fluxos HTTP reais com Flask.

## Segurança
- [x] Login rate limit por conta/origem e origem.
- [x] PIN rate limit nas etapas de retirada/coleta/entrega.
- [x] Revogação de sessão após troca de senha.
- [x] Autorização para fotos de itens e anexos de chat.
- [x] Trava no SQLite para uma entrega ativa por entregador.
- [x] Headers/CSP e sessão HttpOnly/SameSite.
- [ ] Teste dinâmico autenticado e concorrente no ambiente Windows.
- [ ] Migração de bcrypt para Argon2id com compatibilidade e rehash gradual.
- [ ] Reprocessamento seguro de imagens e varredura de uploads órfãos.
- [ ] Auditoria de dependências/lockfile/SBOM.

## Operação
- [x] Workflow GitHub Actions de qualidade criado.
- [ ] Executar workflow após publicar o código no repositório ItemFY do usuário.
- [ ] Validar mapa com provedor e política apropriados para operação.
- [ ] Implementar HTTPS, hospedagem, backup/recuperação e retenção antes de produção.
