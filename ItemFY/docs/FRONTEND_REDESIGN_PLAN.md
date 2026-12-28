# ItemFY — Plano de redesign visual e status da execução

**Data:** 28 de dezembro de 2026  
**Base:** pacote `ItemFY_Deep_Review_2026-12-28(2).zip` enviado pelo usuário.

## 1. Direção

Construir uma identidade de produto reconhecível para uma plataforma de recuperação de objetos. A referência visual é sinalização urbana e wayfinding: superfícies de alto contraste, uma cor de sinalização laranja, percurso visual claro e tipografia editorial geométrica. Não imitar a interface de Uber nem uma dashboard SaaS genérica.

## 2. Restrições preservadas

- Flask e SQLite continuam como backend e persistência.
- Não trocar nem reestruturar rotas, formulários, regras de domínio ou schema nesta entrega visual.
- Preservar contas, registros, arquivos privados, `.env`, inicializador BAT e assets originais da marca.
- Preservar a versão clara e escura do símbolo ItemFY, mostrando a correspondente ao tema.
- Preservar a navegação recolhível pelo botão de menu.
- Não adicionar dependências Python ou JavaScript.

## 3. Fases

### Fase A — Caracterização
- [x] Inventariar os 56 arquivos do pacote.
- [x] Ler rotas Flask, templates, CSS, JavaScript e documentação de release.
- [x] Identificar os fluxos centrais e as superfícies visuais existentes.

### Fase B — Pesquisa
- [x] Consultar `CLAUDE.md` no GitHub e extrair convenções de projeto, gates de qualidade, acessibilidade e fluxo de design até integração.
- [x] Consultar `DESIGN.md` e a especificação Google `design.md` para tokens legíveis por máquina, justificativa visual, lint de contraste e controle de regressões.
- [x] Consultar design systems reais e instruções de frontend para anti-padrões, contraste, tipografia, estados e movimento.

### Fase C — Identidade visual
- [x] Definir paleta própria para os temas claro e escuro.
- [x] Definir Space Grotesk para títulos e DM Sans para interface e leitura.
- [x] Criar escala de espaçamento 4/8, raios, elevação, foco e movimento.
- [x] Registrar o contrato visual em `DESIGN.md`.

### Fase D — Implementação
- [x] Criar camada visual carregada após o CSS existente, reduzindo risco de regressão estrutural.
- [x] Redesenhar navegação, página pública, painel, cards de registro, formulários, chat, notificações, fluxos de devolução e central do entregador.
- [x] Preservar as estruturas Jinja e os contratos de rota.
- [x] Reduzir copy redundante e elevar contraste/tamanho de controles e textos.

### Fase E — Qualidade
- [x] Verificar sintaxe dos arquivos estáticos e integridade dos templates Jinja.
- [x] Validar pares principais de contraste com cálculo WCAG.
- [x] Verificar que todas as referências `url_for` continuam mapeadas para rotas existentes.
- [x] Verificar `prefers-reduced-motion` e estados de foco.
- [x] Adicionar testes automatizados de contraste dos pares principais, carregamento da camada de marca e paletas independentes.
- [ ] Revisão visual por screenshot no navegador: a tentativa de abrir Chromium foi bloqueada pela política do ambiente de construção.
- [ ] Smoke test Flask com sessão real no Windows: depende de executar o pacote no computador do usuário, pois Flask e bcrypt não estão instalados no ambiente de construção.

## 4. Critério de aprovação visual

A interface só é aprovada quando a hierarquia é óbvia sem explicações extras; os títulos têm personalidade; superfícies, texto e ações têm contraste forte; estados são distinguíveis sem depender apenas de cor; a navegação e os formulários funcionam em telas estreitas; e o movimento não atrapalha a tarefa nem pessoas com preferência por movimento reduzido.

## 5. Fora do escopo

Não foram alteradas regras de matching, logística, pagamento, autenticação, aprovação de entregadores ou estrutura do banco. Esta é uma revisão visual e de documentação, não uma certificação de segurança nem uma validação de operação comercial.


## Revisão 2 — movimento, home e marca (28 de dezembro de 2026)

A pedido do usuário, a camada visual recebeu uma segunda passada de acabamento. A landing page deixou de ser apenas hero + ilustração e passou a explicar as três etapas, os públicos (pessoa que perdeu / empresa que encontrou), a camada de privacidade e dúvidas frequentes. Não foram inseridas métricas, avaliações ou depoimentos inventados.

A primeira proposta 3D foi rejeitada pelo usuário. A versão atual voltou ao símbolo plano: ponto, haste e seta geométrica em laranja, sem volume ou brilho. O tema escuro usa carvão neutro e a marca mantém preto, branco e laranja. Os assets anteriores estão preservados como `itemfy-icon-original-light.webp` e `itemfy-icon-original-dark.webp`.

A gramática de movimento está documentada em `docs/MOTION_SYSTEM.md` e implementada em `static/motion-polish.css` + `static/motion-polish.js`: transições cross-document com View Transitions em navegadores compatíveis, entrada em cascata por IntersectionObserver, ripple, spotlight, shimmer, magnetic hover em CTAs, feedback tátil, realce/falha de formulário, crossfade do tema, progresso de leitura, acordeões e reveals que reexecutam ao reentrar no viewport. Efeitos de cursor personalizado, parallax amplo, particles e marquee infinito foram deixados de fora por não melhorarem a tarefa central.

### Verificações desta revisão

- [x] 26 testes automatizados aprovados.
- [x] 24 templates Jinja compilados.
- [x] `node --check` em `script.js` e `motion-polish.js`.
- [x] 0 erros de parsing em `style.css`, `brand-system.css` e `motion-polish.css`.
- [x] `py_compile` em `app.py`, `check_database.py` e `manage_couriers.py`.
- [x] Verificações estáticas das âncoras e assets da nova página pública.
- [ ] Screenshot renderizado / revisão visual em browser.
- [ ] Smoke test HTTP e execução do BAT em Windows.

O ambiente não tem Flask nem bcrypt instalados, então não foi possível iniciar o servidor ou fazer screenshot real do HTML renderizado. Portanto, os resultados acima são testes automatizados e estáticos, não uma confirmação de funcionamento visual no Windows.


## Revisão solicitada pelo usuário — 28/12/2026

- Simplificar a marca e retirar o acabamento plástico 3D.
- Aumentar a frequência de fade + slide ao rolar, com reentrada dos elementos.
- Substituir o wipe de tema por crossfade de superfícies.
- Tornar o início mais orientado por intenção, sem alterar a família tipográfica atual.
- Aproximar o fluxo de entrega da clareza de apps de mobilidade, mantendo identidade ItemFY e os serviços reais disponíveis.
- Criar laboratório local para acessar interfaces de pessoa, empresa e entregador com contas existentes, sem cenários de dados fictícios.
