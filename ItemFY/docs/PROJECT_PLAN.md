# ItemFY — Plano de arquitetura, interface e qualidade

**Escopo:** revisão da aplicação local Python/Flask + SQLite existente. A direção visual aprovada (laranja e neutros, logo ItemFY, Lucide e slogan) é preservada. O trabalho evita reescrita ampla sem cobertura de testes.

## Princípios de produto

1. A interface mostra primeiro a tarefa, não explicações sobre a tarefa.
2. Um único sistema visual: escala de espaçamento 4/8 pt, hierarquia tipográfica, raios e elevações consistentes.
3. Sem decoração sem função: gradientes, blur persistente, movimento e ícones só entram quando comunicam estado ou ação.
4. Conteúdo do usuário é texto/dado, nunca HTML executável.
5. O servidor é a autoridade: permissões, estados e transições são verificados no backend e no banco.
6. Migrações SQLite são incrementais, repetíveis e preservam registros existentes.
7. Todo fluxo tem estado de carregamento, vazio, erro e sucesso; botões precisam fazer o que anunciam.
8. Segurança é parte do fluxo de produto, não acabamento posterior.

## Papéis de trabalho coordenados

| Frente | Responsabilidade | Saída / critério de aceite |
|---|---|---|
| 1 — Frontend | Revisar shell, navegação, componentes, responsividade, ícones, estados e acessibilidade. | Mesmo design aprovado; consistência entre as telas; foco visível; redução de movimento respeitada; controles funcionais. |
| 2 — Integração | Mapear formulários, rotas, payloads, permissões e persistência. | Nenhum formulário órfão; validação server-side; SQLite e interface concordam com o estado real. |
| 3 — Pesquisa | Aplicar Aftermark AI + referências GitHub: GOV.UK Design System, Lucide, OWASP ASVS, OWASP Cheat Sheet Series e playbook Vibe Coding. | Decisões rastreáveis a documentação; distinção entre padrão, opinião e requisito. |
| 4 — Arquitetura/implementação | Manter plano único, revisar migrações, implementar mudanças delimitadas e executar testes. | Cada mudança tem motivação, caminho de migração e teste; sem refatoração cosmética de grande risco. |
| 5 — Juiz de qualidade | Reprovar inconsistências visuais, texto supérfluo, fluxos incompletos e regressões. | Gate de qualidade concluído antes do empacotamento. |
| 6 — Segurança ofensiva autorizada | Fazer revisão estática e testes locais controlados de autenticação, sessão, autorização, upload, anexos, PINs e concorrência. | Evidência reproduzível, severidade, impacto e escopo; sem testar terceiros ou sistemas fora do ItemFY. |
| 7 — Remediação | Corrigir apenas achados validados e acrescentar regressões. | Cada achado resolvido tem teste que falha antes e passa depois; riscos residuais registrados. |

> Estes são sete papéis de revisão executados de forma coordenada nesta entrega, não sete agentes autônomos nem sete ambientes de execução independentes.

## Arquitetura atual e limite de refatoração

- Backend: Flask, rotas e regras de domínio concentradas em `app.py`.
- Persistência: SQLite com `schema_itemfy.sql` e migrações incrementais em `initialize_database()`.
- Interface: Jinja, CSS e JavaScript em arquivos separados.
- Anexos de conversa: privados em `private_uploads/chat/`.
- O código principal é monolítico (aproximadamente 2,7 mil linhas após a auditoria). A divisão em blueprints/serviços é recomendada em fase posterior, com testes de caracterização; não foi feita em massa agora para não trocar risco de segurança por uma reorganização extensa sem ambiente Flask disponível para teste integrado.

## Plano de execução

### Fase A — Caracterização

- Inventariar rotas, tabelas, formulários, arquivos e papéis.
- Confirmar persistência e migrações contra banco novo e banco legado.
- Criar contrato de smoke tests e checklist de qualidade.

### Fase B — Interface

- Preservar cores, logos, navegação lateral e linguagem de ícones aprovada.
- Remover fundos translúcidos/blur persistentes do topo e da barra de salvar.
- Garantir fallback tipográfico, estados visíveis, responsividade e `prefers-reduced-motion`.
- Manter a densidade do conteúdo baixa: rótulo, campo, ação e feedback; sem subtítulos que apenas repetem a tela.

### Fase C — Integração e persistência

- Todas as ações mutáveis via POST com CSRF.
- IDs de objetos sempre validados contra o usuário autenticado.
- Transições de devolução validam o estado atual e a parte autorizada.
- Guardas no banco protegem invariantes de concorrência.
- Fotos de itens deixam de ficar diretamente acessíveis pela pasta pública.

### Fase D — Segurança

- Limitar tentativas de login por conta/origem e por origem (proteção contra password spraying), além de PIN.
- Invalidar sessões antigas após troca de senha.
- Forçar a conta de entregador a permanecer no portal específico.
- Aplicar cabeçalhos de segurança, CSP e cache privado.
- Testar autorização de anexos e imagens por participante.

### Fase E — Juiz e release

- Compilar Python e templates.
- Executar teste de esquema, constraints, formulários e rotas.
- Conferir ZIP, caminhos, scripts, documentação e BAT.
- Registrar explicitamente o que não pôde ser executado no ambiente.

## Critérios de saída

- [x] Esquema novo cria as tabelas e passa na verificação referencial; migrações foram revisadas estaticamente. **Execução integrada em Windows permanece pendente.**
- [x] Três contas de acesso permanecem disponíveis; o verificador aceita registros criados manualmente.
- [x] Guardas de rota e portal do entregador estão presentes e foram revisados estaticamente.
- [x] Rotas de anexos validam participação no chat; teste estático dos controles.
- [x] Rota de mídia privada exige autenticação e autorização por item.
- [x] Cinco tentativas inválidas de PIN bloqueiam o fluxo por 15 minutos; teste de integração em Windows pendente.
- [x] Limites persistentes por conta/origem e por origem estão implementados.
- [x] Trigger SQLite bloqueia duas entregas ativas para o mesmo entregador.
- [x] Todos os 20 formulários POST encontrados incluem token CSRF.
- [x] Revisão de copy e controles redundantes concluída nas páginas principais.
- [ ] Integração executada no Windows antes de usar em operação real (pendente).

## Não objetivos desta entrega

- Implantar produção pública, processar pagamentos, fornecer rastreamento GPS em tempo real, oferecer atendimento 24/7, verificar CNH/CNPJ em bases oficiais ou substituir provedor de mapas/roteamento.
- Alegar certificação OWASP, pentest externo ou garantia de “projeto perfeito”.
