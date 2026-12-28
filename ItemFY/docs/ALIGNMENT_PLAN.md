# ItemFY — plano de alinhamento e acabamento responsivo

**Base:** `ItemFY_Editorial_Redesign_v2.zip`  
**Data:** 28 de dezembro de 2026  
**Direção:** preservar DM Sans + Space Grotesk e a identidade laranja/preto/branco, mas remover aparência excessivamente quadrada. Priorizar alinhamento óptico, ritmos de espaçamento, leitura por dispositivo e formulários acessíveis.

## Organização em três frentes especializadas

Esta execução foi organizada em três trilhas com escopos e critérios separados. Elas são papéis de trabalho coordenados nesta revisão, não três instâncias autônomas de IA.

### Frente 1 — Auditoria mobile

Responsável pelo uso entre 320 e 760 px.
- Conferir uma única linha de alinhamento lateral em todas as telas estreitas.
- Evitar títulos órfãos, texto comprimido, botões estreitos e campos em duas colunas.
- Conferir navegação mobile, alvos de toque, formulários longos e rodapé.
- Breakpoints de inspeção estática: 320, 360, 390, 430, 620 e 760 px.
- Resultado detalhado: `ALIGNMENT_MOBILE_AUDIT.md`.

### Frente 2 — Auditoria desktop

Responsável por tablets largos e monitores.
- Conferir largura máxima, balanço entre colunas, alinhamento de headings e continuidade das grelhas.
- Conferir nav desktop, CTAs, formulários de duas colunas, cartões de entregador e telas de operação.
- Evitar conteúdo largo demais, linhas longas e elementos desalinhados por largura mínima rígida.
- Breakpoints de inspeção estática: 861, 1024, 1280, 1440 e 1920 px.
- Resultado detalhado: `ALIGNMENT_DESKTOP_AUDIT.md`.

### Frente 3 — Direção, plano e controle de qualidade

Responsável por ler o plano antes de cada alteração, conciliar as duas auditorias e reprovar regressões.
- Mantém este plano como fonte de verdade.
- Confere que mudanças mobile e desktop não divergem em espaçamento, tipografia, marca e semântica.
- Confere rotas, CSRF, persistência de consentimento, migração SQLite e telas legais.
- Mantém a lista de gates e registra limitações sem afirmar testes que não foram executados.
- Resultado detalhado: `ALIGNMENT_QA_ORCHESTRATION.md`.

## Decisões de design

- Fontes mantidas: Space Grotesk para títulos e DM Sans para UI e leitura.
- Controles com raio de 13 px, painéis 22 px, cards 18 px e blocos de destaque 28 px.
- Ações usam alturas coerentes, ícones com espaçamento explícito e gaps consistentes.
- A página inicial mantém a narrativa existente, mas corrige largura, hierarquia, alinhamentos, mobile nav e links institucionais.
- O cadastro exige aceite explícito dos Termos de Serviço e da Política de Privacidade.
- Consentimento para novidades por e-mail é opcional, sem pré-seleção, e separado do aceite obrigatório.
- O SQLite registra data/hora e versão dos termos; o opt-in de e-mail tem booleano e data/hora independentes.
- A seleção de e-mail não ativa envio automaticamente. A instalação atual não tem provedor de campanha configurado.

## Gates de aprovação

- [x] Abrir a nova versão exata e inventariar HTML, CSS, JavaScript, Flask, SQLite e testes.
- [x] Fazer auditoria separada mobile e desktop.
- [x] Corrigir alinhamento, padding de botões, grids e geometria dos componentes.
- [x] Adicionar menu de navegação real para dispositivos móveis.
- [x] Adicionar termos e privacidade com rotas funcionais.
- [x] Tornar aceite obrigatório no servidor, não apenas no browser.
- [x] Armazenar preferência de e-mail separadamente e por opt-in.
- [x] Rodar suíte automatizada e validação de templates nesta revisão.
- [x] Conferir pacote final e atualizar README/documentação.
- [ ] Inspeção visual em navegador desktop/mobile e execução do BAT no Windows: bloqueados neste ambiente (navegador recusou `localhost` e `file://`; Flask/bcrypt ausentes).

## Mudanças fora do escopo

- Não alterar regras de correspondência, logística, cálculo de tarifas ou autorização de usuário.
- Não ativar serviço de envio de e-mails nem fingir que está configurado.
- Não inserir itens, matches, conversas ou pedidos fictícios.


## Resultado de validação desta revisão

- Suíte automatizada: 32 testes aprovados.
- Python: compilação de `app.py`, `check_database.py` e `manage_couriers.py` aprovada.
- Jinja: 27 de 27 templates compilados.
- JavaScript: 6 arquivos passaram em `node --check`.
- CSS: 4 folhas passaram no parser `tinycss2`.
- A inspeção em navegador real e o BAT no Windows não foram executados; não são considerados gates aprovados.
