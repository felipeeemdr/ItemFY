# Papéis da revisão ItemFY

Os sete papéis pedidos foram utilizados como frentes especializadas coordenadas nesta execução. Não são sete agentes autônomos e não houve delegação para pessoas/serviços externos.

## 1 — Frontend
- Preservar a identidade aprovada e a logo correta por tema.
- Eliminar decoração redundante e blur persistente.
- Conferir tipografia, espaçamento, alinhamento, focus states, labels e mobile.
- Conferir `prefers-reduced-motion`, empty/loading/error states e texto funcional.
- Verificar ícones Lucide: nome coerente, tamanho e alinhamento consistentes.

## 2 — Integração backend/frontend
- Conferir cada `url_for`, rota, método, CSRF e payload.
- Assegurar que estados de devolução, chat, expediente e entrega sejam persistidos.
- Não confiar em ID, tipo, preço, estado ou papel enviados pelo browser.
- Validar acesso a anexos, imagens, pedidos e correspondências por usuário.

## 3 — Pesquisa GitHub
- Aftermark AI: heurísticas de anti-vibe-code para o design ItemFY.
- GOV.UK Design System: componentes, documentação e testes.
- Lucide: biblioteca SVG consistente.
- OWASP ASVS 5.0 e Cheat Sheet Series: critérios para autenticação, sessão, autorização, uploads e lógica de negócio.
- Vibe Coding Playbook: processo com escopo delimitado e sem dependências desnecessárias.

## 4 — Planejamento e implementação
- Plano documentado em `PROJECT_PLAN.md`.
- Migrações incrementais e repetíveis.
- Mudanças delimitadas e teste correspondente.
- Preservar o banco real e não semear cenários fictícios.

## 5 — Juiz de qualidade
- Reprovar UI genérica, títulos e subtítulos redundantes, cores sem função e cards decorativos.
- Reprovar formulário sem CSRF, botão sem ação, link falso e estado sem feedback.
- Reprovar regressão de dados ou mudança de comportamento sem cobertura.
- Aprovar o ZIP apenas depois de compilar e rodar verificadores disponíveis.

## 6 — Revisor de segurança
- Escopo estritamente local e autorizado: análise estática, autorização por ID, uploads, anexos, sessão, CSRF, brute force lógico, PIN e concorrência.
- Sem varredura de terceiros, exploração destrutiva ou teste fora do ItemFY.
- Achados e limitações registrados em `SECURITY_AUDIT.md`.

## 7 — Remediação de segurança
- Corrigir achados com alteração mínima e teste de regressão.
- Preferir constraints no banco para invariantes que exigem concorrência.
- Não declarar conformidade OWASP; registrar pendências de infraestrutura e produção.
