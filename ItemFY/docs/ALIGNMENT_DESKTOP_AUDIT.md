# Frente 2 — auditoria desktop

## Problemas observados no código-base

1. A grade da home tinha uma coluna secundária com largura mínima rígida; isso apertava texto em telas intermediárias.
2. Os painéis da home e da área do entregador misturavam cantos muito retos com raios distintos sem uma escala comum.
3. Botões tinham alturas/paddings diferentes conforme a classe e, em grupos, faltava espaço óptico consistente entre texto e ícone.
4. O formulário de cadastro era estreito para conteúdo de empresa, mas não tinha escala clara entre layout de duas colunas e layout mobile.
5. A navegação de topo precisava de espaçamento consistente entre links e ações.
6. A home tinha várias secções úteis, porém faltava uniformidade de largura e alinhamento entre hero, strip, princípios, etapas, públicos, privacidade, FAQ e CTA final.

## Correções aplicadas

- Wrapper desktop centralizado em 1260 px; texto jurídico limitado a 760 px.
- Hero em grid flexível `minmax(0, …)`, sem coluna fixa excessiva e com gap baseado em `clamp()`.
- Faixa de início com duas colunas de ação e título separado em tablets largos; três colunas em desktop maior.
- Painéis de públicos e cards com raios graduados de 18–28 px.
- Botões padronizados: 48 px base, 54 px no tamanho grande, gap interno de 10–11 px e padding horizontal de 22–25 px.
- Formulário desktop com duas colunas de tamanho igual e campo de largura completa quando indicado.
- Cartões de cadastro de entregador, painéis de configuração e superfícies de operação usam raios comuns.
- Footer com uma linha de links legais e laboratório, sem esconder navegação importante.

## Breakpoints revisados estaticamente

| Largura | Comportamento esperado |
|---:|---|
| 861 px | Hero muda para uma coluna e formulários continuam com largura de leitura |
| 1024 px | Home tem duas colunas de ação na faixa inicial e duas colunas na área de públicos |
| 1280 px | Hero dividido; texto e arte têm larguras controladas |
| 1440 px | Conteúdo permanece limitado e centralizado, sem esticar até as bordas |
| 1920 px | Wrapper mantém largura máxima, evitando linhas longas e cartões superlargos |

## Limitação de evidência

A revisão desktop é estática. Não foi possível capturar screenshots renderizados nesta sessão nem verificar o comportamento físico em diferentes monitores.
