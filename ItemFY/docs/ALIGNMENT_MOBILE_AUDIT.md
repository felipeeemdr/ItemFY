# Frente 1 — auditoria mobile

## Problemas observados no código-base

1. Abaixo de 760 px os links principais eram simplesmente ocultados. Não existia um menu mobile equivalente, deixando apenas os botões de autenticação.
2. O hero reduzia o título, mas as ações precisavam passar para uma única coluna de largura completa de modo explícito.
3. O painel de jornada usava labels absolutas pequenas; em telas de 320–390 px elas podiam ficar muito próximas das margens e do símbolo.
4. Formulários empresariais e pessoais precisavam de uma coluna garantida, com inputs de 16 px para evitar zoom automático em navegadores móveis.
5. Formulários extensos precisavam de áreas de consentimento fáceis de tocar e ler sem clicar acidentalmente no checkbox vizinho.
6. O footer escondia um bloco de links institucionais; a navegação legal precisava continuar acessível no celular.

## Correções aplicadas

- Menu nativo `details/summary`, com painel de links e alvos de toque de 44 px.
- Gutter coerente de 18 px (14 px em aparelhos muito estreitos), cards e painéis arredondados, sem overflow horizontal intencional.
- CTAs empilhados abaixo de 760 px, largura 100%, altura mínima de 52 px e distância de 11 px.
- Hero tipográfico fluido e ilustração dimensionada com `clamp()`.
- Grids de cadastro passam a uma coluna, com 16 px de fonte nos campos em mobile.
- Consentimentos separados em linhas clicáveis, checkbox nativo e texto com quebra natural.
- Links de termos, privacidade e laboratório permanecem no rodapé mobile.

## Breakpoints revisados estaticamente

| Largura | Comportamento esperado |
|---:|---|
| 320 px | Gutter 14 px, hero em uma coluna, CTAs empilhados, formulários em uma coluna |
| 360 px | Mesma estrutura; rótulos da ilustração mais compactos |
| 390 px | Espaçamento completo e cards com maior respiro |
| 430 px | Menu nativo e conteúdo ainda em uma coluna no hero |
| 620 px | Sem salto para layout desktop; conteúdo mantém coluna única |
| 760 px | Último ponto do menu mobile e dos CTAs empilhados |

## Limitação de evidência

Esta auditoria foi feita lendo o HTML/CSS e verificando breakpoints, propriedades de layout e regras de overflow. Nenhuma captura física de aparelho ou screenshot de navegador foi produzida nesta sessão.
