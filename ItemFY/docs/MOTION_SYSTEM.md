# ItemFY — Sistema de movimento

## Intenção

Movimento frequente, mas contextual: fade e deslizamento para entradas/saídas; feedback tátil para controles; continuidade na navegação; estados claros em listas e formulários. A marca é plana e laranja, sem 3D ou brilho plástico.

## Efeitos aplicados

| Efeito | Onde | Regra |
|---|---|---|
| View Transition | Navegação entre páginas na mesma origem | Slide curto com fade; fallback do navegador quando não suportado. |
| Re-entry reveal | Seções, painéis e listas ao rolar | Fade + slide reaparece quando o elemento sai e retorna ao viewport. |
| Stagger | Grupos de etapas, FAQs e listas | Atraso progressivo curto para dar ritmo. |
| Magnetic hover | CTAs principais | Poucos pixels, somente mouse/trackpad. |
| Spotlight + shimmer | Botões | Reflexo segue o ponteiro e feixe breve no hover. |
| Ripple | Botões primários | Origem no ponto real do clique. |
| Tactile press | Botões | Pequena compressão ao pressionar. |
| Theme crossfade | Alternância claro/escuro | Crossfade de 300 ms; fallback de cor de 420 ms. Sem wipe circular. |
| Scroll progress | Barra superior | Atualiza conforme a leitura. |
| Focus + validation | Campos | Realce de foco e shake breve em erro de validação. |
| Live insertion | Chat, ofertas, notificações e itens adicionados dinamicamente | Entrada curta, sem animação infinita. |
| Accordion | Perguntas frequentes | Expansão suave com `details/summary` nativo. |

## Regras

- Respeitar `prefers-reduced-motion` e a preferência de movimento reduzido do usuário.
- Não esconder conteúdo sem JavaScript.
- Não usar cursor artificial, partículas em cliques comuns, velocity skew, rolagem horizontal forçada ou parallax de tela inteira.
- Preferir `transform` e `opacity`; evitar animações que causem recálculo de layout em cada frame.
- Toda animação deve terminar ou estar ligada a uma interação real.
- Reveals podem repetir, mas devem manter conteúdo legível quando o usuário rola rapidamente.

## Implementação

- `static/motion-polish.css`: tokens, transições, estados e keyframes.
- `static/motion-polish.js`: IntersectionObserver com reentrada, barra de leitura, ripple, magnetic, validação e animação de conteúdo dinâmico.
- `static/script.js`: alternância de tema com crossfade.
- `templates/base.html`: carrega a camada global.
