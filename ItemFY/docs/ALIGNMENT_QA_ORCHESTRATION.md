# Frente 3 — direção, plano e quality gates

## Plano lido antes da implementação

A direção definida em `DESIGN.md`, `CLAUDE.md`, `ALIGNMENT_PLAN.md` e `FRONTEND_REDESIGN_PLAN.md` foi usada como fonte de verdade. A alteração precisava corrigir alinhamento e densidade sem trocar fontes, cores-base ou marca já aprovada.

## Decisões de conciliação

- Mobile e desktop usam a mesma escala de raios, botões e gaps; os layouts mudam, mas os componentes não perdem identidade.
- O menu mobile não é uma versão comprimida da navegação desktop: é um disclosure menu acessível.
- O formulário conserva duas colunas no desktop e uma no telefone.
- Aceite de termos é obrigatório e validado no backend.
- Consentimento de novidades por e-mail é opcional, não pré-marcado e independente do aceite.
- Não há provedor de e-mail configurado; a preferência é persistida, mas não dispara campanhas.
- Termos e política foram criados com descrição honesta do funcionamento local; há aviso de revisão jurídica antes de operação pública.

## Controle de qualidade

- `schema_itemfy.sql` cria as colunas de consentimento em novas instalações.
- `initialize_database()` adiciona as colunas em bases existentes sem apagar dados.
- `check_database.py` exige os novos campos após migração.
- As três entradas de cadastro (pessoa, empresa e entregador) incluem consentimento.
- Os endpoints `/termos` e `/privacidade` são adicionados ao inventário de rotas.
- Testes adicionais verificam o aceite obrigatório, o opt-in separado, os templates legais, o default opt-out e o menu responsivo.

## Restrições

Esta frente não declara revisão por três agentes autônomos. São três trilhas especializadas com escopo e relatório próprios. Também não declara teste visual real quando a inspeção de browser/Windows não estiver disponível.
