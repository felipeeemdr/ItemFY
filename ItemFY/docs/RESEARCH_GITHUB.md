# Pesquisa GitHub — padrões de interface, `CLAUDE.md` e `DESIGN.md`

**Data da consulta:** 28 de dezembro de 2026  
**Objetivo:** extrair práticas reutilizáveis de instruções de agentes e contratos de design publicados no GitHub, sem copiar a aparência ou a stack de outros produtos.

## 1. `CLAUDE.md`: instruções que tornam o trabalho repetível

### `oguzhaanferli/ai-agent-team-mobile-app/CLAUDE.md`
[Arquivo consultado](https://github.com/oguzhaanferli/ai-agent-team-mobile-app/blob/main/CLAUDE.md)

Informações extraídas:
- Documentação de agente começa pelo mapa real do repositório e identifica onde ficam design, frontend, backend, testes e decisões.
- O fluxo de desenvolvimento separa design, backend, frontend e integração; as fases têm gates de qualidade antes de avançar.
- Convenções e decisões precisam ser documentadas, e o agente líder revisa as entregas das áreas.
- Acessibilidade é critério de projeto: contraste mínimo 4.5:1 para texto normal, navegação por teclado, alvos de toque adequados e comportamento de responsividade.

O repositório propõe React Native/Node/PostgreSQL, que **não foi importado** para o ItemFY. O que foi aproveitado é disciplina de trabalho, rastreabilidade e gate de qualidade.

### `tonehq/tone/frontend/CLAUDE.md`
[Arquivo consultado](https://github.com/tonehq/tone/blob/dev/frontend/CLAUDE.md)

Informações extraídas:
- Instruções específicas do frontend devem apontar para a documentação de design, componentes compartilhados e fluxo das páginas.
- A implementação deve reutilizar componentes e serviços existentes, não duplicar comportamentos.
- Requisitos e estados dos componentes devem ser testáveis; o texto da documentação precisa corresponder ao comportamento real.

Aplicação no ItemFY: o `CLAUDE.md` local determina ler `DESIGN.md`, mapear rota/template/formulário antes de alterar e validar contratos do backend antes de concluir.

## 2. `DESIGN.md`: contrato visual em vez de prompts vagos

### `google-labs-code/design.md`
[README e especificação consultados](https://github.com/google-labs-code/design.md)

Informações extraídas:
- O formato mantém tokens YAML legíveis por máquina (cores, tipografia, raios, espaçamento, movimento e componentes) e uma explicação em Markdown sobre o motivo e o uso.
- Os tokens são a fonte de valores; a prosa explica intenção e aplicação.
- A ferramenta descrita valida referências, ordem das seções, tokens não utilizados e pares foreground/background.
- O exemplo de lint mostra a checagem de contraste WCAG AA em componentes.

O projeto apresenta o formato como alpha; por isso o ItemFY adota a estrutura documental, mas não afirma validação formal do esquema nem depende do CLI para executar.

### `praveen-christuraj/hydrocarbon-accounting-otms/frontend/DESIGN_SYSTEM.md`
[Arquivo consultado](https://github.com/praveen-christuraj/hydrocarbon-accounting-otms/blob/main/frontend/DESIGN_SYSTEM.md)

Informações extraídas:
- O design system é a única fonte de verdade para decisões de aparência e interação.
- Tokens semânticos são definidos centralmente; não se espalham valores de cor em componentes.
- Anti-padrões identificados: cartões idênticos em toda a tela, gradientes sem função, glassmorphism, hover com salto, excesso de uppercase, emojis e sombras onipresentes.
- A hierarquia deve vir da tipografia, alinhamento, superfícies e estados claros.
- Movimento é limitado a feedback de estado e deve respeitar movimento reduzido.

A aparência navy do projeto não foi copiada. O ItemFY mantém o seu laranja e a sua marca.

## 3. Guias de frontend e anti-padrões de UI gerada

### `tuanldas/superteam/docs/specs/skills/frontend-design.md`
[Arquivo consultado](https://github.com/tuanldas/superteam/blob/main/docs/specs/skills/frontend-design.md)

Informações extraídas:
- A revisão prioriza acessibilidade e interação antes da decoração.
- Texto normal deve ter contraste de pelo menos 4.5:1 e texto grande/elementos visuais essenciais pelo menos 3:1, quando aplicável.
- O guia recomenda no máximo duas famílias tipográficas principais, uma escala de espaçamento de 4px e suporte a `prefers-reduced-motion`.
- Estados de hover, foco, ativo, desabilitado e carregamento fazem parte do componente; não são acabamento opcional.
- O guia sinaliza padrões artificiais recorrentes, como tipografia genérica, espaçamento mecânico entre todas as seções e animação sem valor funcional.

### `Miosa-osa/canopy/docs/02-frontend-design.md`
[Arquivo consultado](https://github.com/Miosa-osa/canopy/blob/main/docs/02-frontend-design.md)

Informações extraídas:
- Base monocromática e um único acento permitem que o conteúdo carregue a hierarquia.
- Tipografia expressiva dá personalidade; fontes mono devem ter função, não decoração.
- Tema escuro deve ser desenhado separadamente, não gerado por inversão automática.
- Movimento deve comunicar execução, estado ou carregamento; bounce, parallax e teatro de rolagem são evitados.
- A página precisa manter a informação importante onde a pessoa espera encontrá-la.

A preferência de tema do Canopy não foi imposta ao ItemFY; aqui os dois temas foram desenhados como pares equivalentes.

## 4. Diretrizes do usuário incorporadas

A referência fornecida pelo usuário — **Vibe Coded Websites Report, Aftermark AI** — orienta o trabalho a evitar aparência genérica, inconsistência, excesso de decoração, ícones/avatares intercambiáveis, hierarquia ruim, responsividade incompleta e controles que parecem funcionais mas não são. A preferência já estabelecida no projeto é manter interfaces simples, intencionais e práticas, evitando iniciais e ícones genéricos e textos explicativos desnecessários.

## 5. Tradução para o ItemFY

| Fonte | Decisão no ItemFY |
|---|---|
| `CLAUDE.md` de equipe | Adicionar instruções persistentes, plano por fases e gates de validação. |
| Google `DESIGN.md` | Criar contrato visual com tokens e justificativa em `DESIGN.md`. |
| Design system enterprise | Reduzir cartões/sombras repetitivos; usar tokens e contraste de borda. |
| Frontend design guide | Dois tipos principais, espaçamento 4/8, foco visível e movimento reduzido. |
| Canopy design spec | Uma cor de sinalização, tipografia com personalidade e movimento funcional. |
| Aftermark AI do usuário | Identidade própria, conteúdo direto, sem templates repetitivos ou decoração automática. |

## 6. Limites e honestidade

Os arquivos GitHub são documentos de projetos distintos e guias comunitários; suas recomendações não são automaticamente normas oficiais. O formato Google `DESIGN.md` consultado declara estado alpha. Os princípios foram selecionados e adaptados, não copiados integralmente. Esta pesquisa não constitui auditoria independente nem certificação de acessibilidade do ItemFY.


## Pesquisa complementar — 28/12/2026

### Interfaces comerciais consultadas

- Burger King Brasil: https://www.burgerking.com.br/ e https://www.burgerking.com.br/cardapio — navegação por tarefas (Início, Cupons, Cardápio, Restaurantes, App, Delivery) e catálogo dividido em categorias legíveis. Aplicação no ItemFY: ações de entrada explícitas, hierarquia curta e categorias por intenção, sem copiar a identidade BK.
- McDonald's Brasil: https://www.mcdonalds.com.br/ — escolha inicial entre Peça e Retire e McDelivery, seguida de categorias e lançamentos. Aplicação: oferecer primeiro a decisão que muda o fluxo (retirada ou entrega), antes de expor campos.
- iFood: https://www.ifood.com.br/ — referência de familiaridade de linguagem e fluxo de serviço; o portal de parceiros documentado no relatório oficial organiza pedidos, cardápio, financeiro e avaliações em áreas separadas. Aplicação: separar estados e tarefas operacionais em vez de misturar tudo num painel.

### Repositórios GitHub consultados

- `syrex1013/threatbrowser`, `design.md`: tokens semânticos, princípios de marca, limites de uso da cor de acento, tipografia, espaçamento e regras explícitas para movimento reduzido. https://github.com/syrex1013/threatbrowser/blob/d2b0a76fc9bb870474ecf44f682fd82c95793d12/design.md
- `ZeeshanAli-0704/front-end-system-design`, `case-studies/uber/ride-hailing.md`: fluxo de solicitação dividido em origem/destino, seleção e estimativa, busca por motorista, aceite e acompanhamento; separa estados de correspondência e corrida. https://github.com/ZeeshanAli-0704/front-end-system-design/blob/9151c034721d6aca6f035867df833fb25f87bdc4/case-studies/uber/ride-hailing.md
- `199-biotechnologies/motion-dev-animations-skill`, `examples/scroll-reveal.md`: Intersection Observer, entradas por direção, stagger e possibilidade de reexecutar animação ao reentrar no viewport. https://github.com/199-biotechnologies/motion-dev-animations-skill/blob/main/examples/scroll-reveal.md
- `Josheqani/motion-lab`: continuidade espacial em transições, uso de `transform`/`opacity`, testes de acessibilidade e adaptação a `prefers-reduced-motion`. https://github.com/Josheqani/motion-lab
- `HarrisonCN/Motionary`: catálogo de padrões de movimento com alternativas estáticas e controle de acessibilidade. https://github.com/HarrisonCN/Motionary

### Decisões aplicadas nesta revisão

- A marca volta ao símbolo plano original: ponto, haste e seta geométrica em laranja; o tema escuro usa carvão neutro, sem o verde dominante anterior. Os arquivos de logo anteriores foram mantidos como `itemfy-icon-original-*`.
- A troca de tema deixa de usar wipe circular. Usa crossfade da página quando View Transitions está disponível e transição de cor curta como fallback.
- Scroll reveal não usa mais `once`: a classe de visibilidade é removida quando o elemento sai da área observada, permitindo a animação novamente na reentrada. Conteúdo inserido dinamicamente recebe entrada curta.
- A home recebe escolhas de intenção imediatas (perdi/encontrei), seções editoriais com alternância de superfícies e um laboratório local de interfaces.
- A tela de devolução passa a explicitar três etapas e separa a escolha do tipo de recebimento da definição de endereços e da busca por entregador. O backend de cotação e aceite permanece o existente.
- `/laboratorio` é restrito a conexões loopback e direciona às contas de demonstração já existentes; não cria itens, matches, conversas ou pedidos.

- `buzzkit-dev/buzzkit`, `docs/design.md`: centraliza os tokens visuais, documenta estados estáticos além de hover e exige alternativa sem movimento para `prefers-reduced-motion`. https://github.com/buzzkit-dev/buzzkit/blob/3ab720ebe5d90656b524f6771af6304e229e93a2/docs/design.md


## Pesquisa complementar — index e cadastro (28/12/2026)

- `lenivalestevao/restaurant-menu-landing-page`, `index.html` + `README.md`: header com navegação identificável, ações separadas, conteúdo principal delimitado, footer com grupos de links e estrutura multi-página; o README descreve menu categorizado, FAQ, privacy/terms e menu móvel. Referência: https://github.com/lenivalestevao/restaurant-menu-landing-page/blob/main/index.html
- `ABDULRAFI2007/spicy_hut_website`, `index.html`: estrutura explícita de navegação, secções de menu e localização. Foi usada como referência de agrupamento sem copiar a estética; algumas decisões do exemplo (tabelas repetidas e conteúdo duplicado) foram rejeitadas. Referência: https://github.com/ABDULRAFI2007/spicy_hut_website/blob/main/index.html
- `louiscklaw/react-playlist`, `react-food-cart-tryout/_ref/landing.html`: sequência de onboarding em descoberta, escolha e retirada/entrega; usada apenas como referência de fluxo, pois o arquivo é um template legado com dependências externas. Referência: https://github.com/louiscklaw/react-playlist/blob/master/react-food-cart-tryout/_ref/landing.html
- `Elemento-Modular-Cloud/elemento-website-25`, `forms/signup.html`: checkbox opcional de newsletter separado do checkbox obrigatório de termos e políticas. Adaptado com opt-in desmarcado por padrão. Referência: https://github.com/Elemento-Modular-Cloud/elemento-website-25/blob/main/forms/signup.html
- `buzzkit-dev/buzzkit`, `docs/design.md`: estados estáticos junto de hover/focus, tokens de design e regras para acessibilidade. Referência: https://github.com/buzzkit-dev/buzzkit/blob/3ab720ebe5d90656b524f6771af6304e229e93a2/docs/design.md

### Uso das referências

Os repositórios consultados têm qualidade e escopo variados. Foram extraídos padrões de navegação, agrupamento, hierarquia de conteúdo e consentimento explícito; não foram copiados layout, textos, imagens ou branding. O ItemFY continua com a família tipográfica e paleta previamente aprovadas.
