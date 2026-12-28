---
version: "1.0"
name: "ItemFY — Wayfinding de segunda chance"
description: "Sistema visual para uma plataforma de recuperação e devolução de objetos."
colors:
  light:
    page: "#F3F0E8"
    surface: "#FFFEFA"
    surface-raised: "#FFFFFF"
    surface-muted: "#E7E3D8"
    surface-strong: "#D8D2C5"
    ink: "#171A16"
    text-secondary: "#465047"
    text-muted: "#5F685F"
    line: "#C8CBC1"
    line-strong: "#8C968B"
    accent: "#F66B32"
    accent-text: "#A83B13"
    accent-soft: "#FFE3D4"
    success: "#176B4A"
    success-soft: "#DCEFE4"
    info: "#245E79"
    info-soft: "#DFECF2"
    danger: "#B23A32"
    danger-soft: "#F7E4E0"
  dark:
    page: "#101010"
    surface: "#191919"
    surface-raised: "#1D241F"
    surface-muted: "#242424"
    surface-strong: "#333333"
    ink: "#F5F5F5"
    text-secondary: "#C6C6C6"
    text-muted: "#A5A5A5"
    line: "#3D3D3D"
    line-strong: "#707070"
    accent: "#FF6B00"
    accent-text: "#FF8A32"
    accent-soft: "#3A2417"
    success: "#83D5A6"
    success-soft: "#203B2B"
    info: "#91C6DF"
    info-soft: "#1F3440"
    danger: "#FF9088"
    danger-soft: "#3B2321"
  sidebar:
    background: "#191919"
    foreground: "#F5F5F5"
    muted: "#A5A5A5"
    border: "#354138"
    active: "#FF6B00"
typography:
  display:
    fontFamily: "Space Grotesk"
    fontSize: "clamp(2.25rem, 4vw, 3.75rem)"
    fontWeight: 700
    lineHeight: 1.02
    letterSpacing: "-0.055em"
  heading:
    fontFamily: "Space Grotesk"
    fontSize: "1.75rem"
    fontWeight: 650
    lineHeight: 1.15
    letterSpacing: "-0.04em"
  body:
    fontFamily: "DM Sans"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.55
  label:
    fontFamily: "DM Sans"
    fontSize: "0.875rem"
    fontWeight: 650
    lineHeight: 1.3
  data:
    fontFamily: "DM Sans"
    fontSize: "0.875rem"
    fontWeight: 650
    fontFeature: "tabular-nums"
rounded:
  control: "8px"
  panel: "12px"
  feature: "18px"
  pill: "999px"
spacing:
  1: 4px
  2: 8px
  3: 12px
  4: 16px
  5: 20px
  6: 24px
  8: 32px
  10: 40px
  12: 48px
  16: 64px
motion:
  micro:
    duration: "130ms"
    timingFunction: "cubic-bezier(0.2, 0.7, 0.2, 1)"
  state:
    duration: "220ms"
    timingFunction: "cubic-bezier(0.2, 0.7, 0.2, 1)"
  page:
    duration: "360ms"
    timingFunction: "cubic-bezier(0.16, 1, 0.3, 1)"
  entrance:
    duration: "620ms"
    timingFunction: "cubic-bezier(0.2, 0.7, 0.2, 1)"
components:
  button-primary:
    backgroundColor: "{colors.light.accent}"
    textColor: "#1C120D"
    rounded: "{rounded.control}"
    height: "46px"
  panel:
    backgroundColor: "{colors.light.surface}"
    textColor: "{colors.light.ink}"
    rounded: "{rounded.panel}"
---

## Overview

ItemFY é um serviço de recuperação de objetos. Sua identidade deve lembrar sinalização urbana e wayfinding: localizar, reconhecer, conectar e devolver. O símbolo usa uma forma plana e simples: ponto, haste e seta geométrica em laranja, sem volume, reflexos ou tile embutido. A ideia do “i” junto à seta de avanço foi preservada. A expressão visual usa superfícies quentes no tema claro e carvão neutro no tema escuro, com preto, branco e laranja como base da marca.

Não imitar uma plataforma de transporte, um painel administrativo genérico ou um template de SaaS. A marca tem de funcionar tanto para uma pessoa que perdeu um objeto quanto para uma empresa que o encontrou.

## Colors

O laranja é uma cor de sinalização, não uma cor para pintar todos os componentes. Reservar para ação principal, foco, estados selecionados, pequenos marcadores e etapas do percurso. Texto corrido usa `ink` ou `text-secondary`. Estados usam cores semânticas próprias. Tema escuro tem valores independentes; não é uma inversão automática.

## Contraste medido

Os seguintes pares foram calculados pela fórmula de luminância relativa WCAG (valores arredondados). São verificações de combinações representativas, não uma afirmação de que toda combinação arbitrária de tokens seja válida.

| Tema | Primeiro plano | Fundo | Razão |
|---|---|---|---:|
| Claro | Texto principal `#171A16` | Página `#F3F0E8` | 15.42:1 |
| Claro | Texto secundário `#465047` | Página `#F3F0E8` | 7.38:1 |
| Claro | Texto auxiliar `#5F685F` | Superfície `#FFFEFA` | 5.73:1 |
| Claro | Texto de acento `#A83B13` | Acento suave `#FFE3D4` | 5.21:1 |
| Claro | Texto do botão `#1C120D` | Ação `#F66B32` | 6.19:1 |
| Escuro | Texto principal `#F5F5F5` | Página `#101010` | 16.79:1 |
| Escuro | Texto secundário `#C6C6C6` | Página `#101010` | 11.26:1 |
| Escuro | Texto auxiliar `#A5A5A5` | Superfície `#191919` | 7.44:1 |
| Escuro | Texto de acento `#FF8A32` | Acento suave `#3A2417` | 7.29:1 |
| Escuro | Texto do botão `#1C120D` | Ação `#FF6B00` | 7.89:1 |

## Typography

Space Grotesk dá caráter aos títulos e números de destaque. DM Sans é a família de leitura e interface. Limitar a duas famílias; não usar pesos ultraleves. Títulos devem ser grandes o suficiente para organizar a página sem depender de rótulos decorativos. Números e valores financeiros usam `font-variant-numeric: tabular-nums`.

## Layout

Usar ritmo de 4/8 px. Controles devem ter pelo menos 44 px de altura quando forem ações principais; áreas clicáveis compactas não devem cair abaixo de 40 px. Botões primários têm 48–54 px, gap interno de 10–11 px e grupos usam 12–16 px entre ações. Em telas até 760 px, priorizar uma coluna e largura total para ações principais. Alinhar conteúdo por função, não repetir o mesmo grid de cartões em todas as páginas. A sidebar é um drawer acionado pelo botão de três linhas; o conteúdo permanece centralizado e fluido.

## Elevation & Depth

A hierarquia vem principalmente do contraste entre superfícies e de bordas visíveis. Sombras ficam reservadas a elementos flutuantes: drawer, modal, menu e toast. Não colocar sombra em todos os cartões nem empilhar painéis dentro de painéis.

## Shapes

Controles: 13 px. Cards: 18 px. Painéis: 22 px. Áreas de destaque: 28 px. Pílulas apenas para status. Variar o contorno por hierarquia; não usar caixas quadradas por padrão e não repetir o mesmo cartão em todas as secções.

## Motion & Micro-interaction

O sistema usa uma gramática de movimento mais expressiva, mas sempre contextual: 130 ms para microinterações, 220 ms para estados, 360 ms para navegação e até 620 ms para entradas de conteúdo acionadas pelo scroll. Botões podem ter spotlight, shimmer, ripple e pequena atração magnética; campos ganham realce de foco e erro com vibração curta; o tema troca por crossfade curto entre superfícies, sem máscara circular. A navegação entre páginas usa View Transitions quando o navegador suporta. As seções reaparecem com fade e deslizamento ao reentrar no viewport; conteúdo inserido em listas também recebe uma entrada curta. A ilustração principal não usa tilt 3D. Não manter animações pesadas em loop nem prender o usuário a efeitos. Respeitar `prefers-reduced-motion` em todas as interações.

## Voice & Content Strategy

Escrever em português direto. Um título, o dado ou tarefa e a ação correspondente são suficientes. Não usar subtítulos que repetem o título, textos de onboarding permanentes, “bem-vindo ao seu dashboard” ou explicações de botões óbvios. Mensagens de erro devem indicar o que aconteceu e como corrigir.

## Components

- **Navigation:** drawer escuro com estado ativo laranja, foco visível e botão de fechar.
- **Buttons:** ação primária laranja com texto escuro; secundária neutra com borda forte; destrutiva sem ambiguidade.
- **Forms:** rótulos de contraste alto, campos de 50 px, foco laranja, erros junto ao campo. Grids de duas colunas no desktop passam a uma coluna no telefone. O aceite de termos é obrigatório e validado no backend; consentimento de e-mail é opcional e independente.
- **Record list:** imagem em proporção consistente, status legível, metadados curtos; hover de imagem discreto.
- **Chat:** fundo de conversa neutro; bolhas próprias em laranja suave no tema claro e acento escuro no tema escuro; checks e horários não podem ser o único indicador de estado.
- **Courier:** interface operacional, com expediente, oferta e entrega atual como prioridades; sem painel genérico.
- **Notifications:** lista compacta com distinção clara entre lida e não lida.
- **Theme switch:** ícones de sol/lua, estado acessível e crossfade entre temas.
- **Motion layer:** `static/motion-polish.css` e `static/motion-polish.js` concentram as animações globais. Não duplicar ripple, reveal, progress bar ou transição de página em componentes.
- **Alignment layer:** `static/alignment-refinement.css` contém o contrato responsivo final, raios, alinhamento de botões, campos, home e páginas legais. É carregado após as outras folhas para consolidar os breakpoints.

## Do's and Don'ts

- Faça a tipografia carregar a hierarquia.
- Use contraste mínimo de 4.5:1 para texto normal e 3:1 para texto grande e elementos visuais essenciais, sempre que aplicável.
- Desenhe e teste os dois temas separadamente.
- Use Lucide com um único peso visual; ícones devem esclarecer ação ou contexto.
- Prefira layout assimétrico quando a função e a hierarquia justificarem.
- Preserve cópia concisa e estados vazios úteis.
- Não use gradientes roxo-azuis, glassmorphism, blur permanente, emoji de interface ou cartões repetidos sem motivo.
- Não invente números, avaliações, depoimentos ou atividade fictícia.
- Não adicione parallax agressivo, cursor artificial, tilt em todas as superfícies, partículas em cliques comuns ou animações contínuas em textos de leitura.
- Não troque a identidade ItemFY por uma cópia visual de Uber, Linear, Notion ou outro produto.
