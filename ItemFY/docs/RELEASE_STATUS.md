# ItemFY — relatório de revisão e release

**Data:** 28 de dezembro de 2026  
**Base:** última versão local Python + Flask + SQLite fornecida na conversa  
**Resultado:** revisão estática, correções de código e pacote com verificações automatizadas. Não é certificação nem pentest independente.

## Frentes executadas

1. **Frontend:** preservada a identidade laranja/neutra e os logotipos por tema. Removidos subtítulos genéricos e descrições repetitivas nas telas principais; mantidos textos que explicam privacidade, validação, estados e consequências. Mantidos Lucide, foco visível, responsividade e `prefers-reduced-motion`.
2. **Integração:** verificados destinos `url_for`, métodos dos formulários, CSRF, contratos de rotas e persistência no SQLite. Fotos dos itens agora dependem de sessão e autorização do proprietário/participante.
3. **Pesquisa:** consultados GOV.UK Design System, Lucide, Vibe Coding Playbook, OWASP ASVS 5.0 e OWASP Cheat Sheet Series. Fontes e aplicação estão em `RESEARCH_GITHUB.md`.
4. **Planejamento/execução:** plano e critérios de aceite em `PROJECT_PLAN.md`; migrações repetíveis; nenhuma dependência funcional nova adicionada nesta revisão.
5. **Juiz de qualidade:** reprovadas copy redundante nas páginas principais, ausência de CSRF, URL de template sem rota, shortcuts inseguros de HTML/dinâmicos e regressões sem teste. Os 15 testes automatizados passaram.
6. **Revisão de segurança:** análise estática de autenticação, sessão, autorização por objeto, uploads, anexos, PINs, geocodificação, portal de entregador, concorrência e cabeçalhos. Escopo apenas no código local fornecido.
7. **Remediação:** correções e testes de regressão documentados em `SECURITY_AUDIT.md`.

Estes são sete papéis de trabalho coordenados nesta execução. Não são sete agentes autônomos, não houve contratação/delegação externa e não foi criado ou publicado repositório ItemFY no GitHub. O GitHub conectado não continha um repositório do ItemFY; por isso, as referências foram pesquisadas lá e o código foi alterado no pacote local.

## Correções aplicadas nesta revisão

- Limitação persistente de login por conta/origem (5 erros) e por origem (30 erros), com bloqueio de 15 minutos.
- Verificação bcrypt de custo equivalente para e-mails inexistentes, reduzindo a diferença de tempo que poderia revelar contas válidas.
- Limitação de PINs de retirada, coleta e entrega: 5 erros geram bloqueio de 15 minutos.
- Versão de sessão verificada a cada requisição autenticada; troca de senha invalida sessões anteriores.
- Triggers SQLite impedem que um entregador assuma duas entregas ativas, inclusive em concorrência.
- Fotos de itens saíram da pasta estática e passam por rota que verifica proprietário/participante.
- Upload de foto no cadastro de entregador só é gravado depois das validações antecipadas; falha transacional remove o arquivo recém-criado.
- Troca de senha agora usa a mesma política forte do cadastro (12+ caracteres, maiúscula, minúscula, número, símbolo e limite em bytes), com validação equivalente no navegador e servidor.
- Cabeçalhos de segurança e CSP adicionados; HSTS/cookie `Secure` só são ativados com HTTPS e `ITEMFY_COOKIE_SECURE=1`.
- Verificador de banco deixa de confundir itens e pedidos criados manualmente com cenários fictícios.
- Interface principal teve textos redundantes removidos sem redesenhar os componentes aprovados.
- Workflow GitHub Actions em `.github/workflows/quality.yml` executa compilação, testes e verificador do banco em Python 3.12.

## Evidências de teste nesta sessão

| Verificação | Resultado |
|---|---:|
| Testes automatizados `unittest` | 15/15 aprovados |
| Templates Jinja compilados | 24/24 sem erro |
| Destinos `url_for` analisados | Nenhum ausente |
| Formulários POST com CSRF | 20 formulários identificados; todos com token |
| Python (`py_compile`) | Aprovado |
| JavaScript (`node --check`) | Aprovado em todos os arquivos `.js` |
| Esquema SQLite em memória | Tabelas centrais criadas; `foreign_key_check` sem violações |
| Triggers de uma entrega ativa por entregador | Aprovado por teste de regressão |
| Caminhos seguros de template | Nenhum `|safe`, `Markup()`, `eval()` ou `exec()` encontrado nos escopos verificados |

## O que não foi executado

- O ambiente desta sessão não possui Flask nem bcrypt instalados e não conseguiu baixar pacotes pela rede. Portanto, `app.py`, `check_database.py` e os fluxos HTTP não foram iniciados integralmente nesta sessão.
- O navegador/Windows do usuário não foi testado nesta sessão.
- Não foi feito pentest dinâmico com servidor ativo, fuzzing, teste multiusuário concorrente no servidor real, varredura de dependências, verificação antimalware ou análise de vulnerabilidade por scanner externo.
- A execução de produção exige HTTPS, segredo próprio, servidor compartilhado, banco apropriado para concorrência multi-instância, provedor de mapas/rotas, pagamentos e políticas de dados/privacidade.

## Passo de validação no computador Windows

1. Fazer backup de `instance/itemfy.sqlite3`, `.env` e `private_uploads/`.
2. Extrair a nova versão sem substituir o banco e os segredos locais.
3. Executar `INICIAR_ITEMFY.bat` e confirmar a saída de `check_database.py`.
4. Entrar nas três contas de teste, sem cadastrar cenário automático.
5. Criar manualmente uma perda e um achado; confirmar correspondência, chat, acordo, retirada e entrega.
6. Testar anexos com cada perfil autorizado e tentar acessar a mesma URL com uma conta que não participa.
7. Testar falhas de login/PIN sem usar credenciais reais e confirmar os bloqueios.
8. Testar duas ofertas em sessões distintas para o mesmo entregador; apenas uma deve ser aceita.
9. Alterar a senha em uma sessão e confirmar a revogação das demais.
10. Conferir mapa, ícones, fontes e headers no DevTools.

## Limitações conhecidas

Ver `SECURITY_AUDIT.md`: bcrypt permanece para compatibilidade (Argon2id é uma futura migração); imagens são verificadas por extensão/assinatura, mas ainda não são reprocessadas por decodificador para remover metadados e limitar dimensões; dependências não estão travadas por hash/SBOM; geocodificação tem rate limit local por processo; contas de demonstração usam senha conhecida e só servem para localhost; dados locais não têm criptografia integral do arquivo SQLite; o serviço de mapas público e a cotação estimada não são SLA nem roteamento viário real.


## Atualização visual — 28 de dezembro de 2026

Foi criada uma identidade visual própria para o ItemFY sem alterar rotas Flask, regras de domínio, esquema SQLite, autenticação ou armazenamento privado. A camada `static/brand-system.css` é carregada após `static/style.css`; os tokens e suas justificativas estão em `DESIGN.md`.

A direção combina papel mineral no tema claro, carvão com verde profundo no tema escuro, laranja como cor de sinalização, Space Grotesk nos títulos e DM Sans na interface. Foram reforçados contraste de texto e bordas, escala tipográfica, foco, superfícies e estados de controle. A página pública agora comunica o percurso de recuperação (registrar, reconhecer, devolver) usando o slogan original. Painel, cadastros, chat, configurações, devolução e central do entregador receberam uma camada visual consistente, sem adicionar dependências Python ou JavaScript.

A pesquisa de `CLAUDE.md`, `DESIGN.md` e guias de frontend está em `docs/RESEARCH_GITHUB.md`. Os critérios e fases estão em `docs/FRONTEND_REDESIGN_PLAN.md`. O resultado é uma revisão visual documentada, não uma certificação WCAG nem um teste integrado de navegador/Windows.


### Evidências adicionais do redesign visual

| Verificação | Resultado |
|---|---:|
| Testes automatizados | 20/20 aprovados (15 anteriores + 5 novos de design system) |
| Templates Jinja | 24/24 compilados |
| Folhas CSS (parser) | `style.css` e `brand-system.css`: 0 erros de parsing |
| JavaScript | Todos os arquivos em `static/*.js` passaram em `node --check` |
| Fontes Python | `app.py`, `check_database.py` e `manage_couriers.py` passaram em `py_compile` |
| Contraste de combinações principais | 10 pares conferidos; todos acima de 4.5:1 |
| Rotas, formulários CSRF e persistência | Cobertos pelos testes de regressão existentes |

Não foi possível produzir screenshots com Chromium: a tentativa de abrir a prévia local foi bloqueada pela política administrativa do ambiente. O smoke test do Flask e do BAT no Windows continua pendente. Portanto, esta entrega tem validação estática e automatizada, mas não uma revisão visual manual final em browser.


## Atualização de interface 2 — 28/12/2026

- Home expandida com processo em três etapas, públicos do serviço, seção de privacidade, FAQ e CTA final.
- Novo símbolo 3D de plástico laranja aplicado aos contextos de marca; logotipos de origem preservados.
- Camada global de movimento: navegação com View Transitions onde suportado, reveals, ripple, spotlight, shimmer, magnetic CTA, wipe circular de tema, feedback de formulário e barra de progresso de leitura.
- `prefers-reduced-motion` é tratado em CSS e JavaScript.
- Testes após a revisão: 26/26 aprovados; 24/24 templates Jinja compilados; JavaScript passou em `node --check`; três CSS passaram no parser sem erros; três fontes Python passaram em `py_compile`.
- Limitação repetida: Flask e bcrypt não estão instalados neste ambiente. Nenhum servidor foi inicializado, nenhum screenshot real foi capturado e o BAT não foi validado em Windows nesta sessão.


## Atualização de marca, movimento e fluxo de entrega — 28/12/2026

- Marca simplificada para símbolo plano laranja, sem 3D, reflexo ou tile embutido; os originais anteriores continuam no diretório de assets.
- Troca de tema substituída por crossfade com View Transitions e fallback de cor; removido o wipe circular.
- Scroll reveals agora reexecutam ao reentrar no viewport; elementos adicionados dinamicamente recebem entrada breve.
- Home ganhou faixa de decisão inicial para pessoa que perdeu / encontrou e organização editorial reforçada.
- Fluxo de devolução ganhou stepper de três etapas e hierarquia de solicitação inspirada em apps de mobilidade, sem imitar branding ou alegar rastreamento real além das integrações existentes.
- Adicionado `/laboratorio`, restrito a loopback, para acessar as três interfaces com contas de demonstração existentes. Nenhum dado fictício foi inserido no SQLite.
- Pesquisa complementar em `docs/RESEARCH_GITHUB.md`.


### Evidências após a correção solicitada

| Verificação | Resultado |
|---|---:|
| Testes automatizados | 27/27 aprovados |
| Templates Jinja analisados | 25 sem erro de parsing |
| JavaScript | Todos os arquivos passaram em `node --check` |
| CSS | Todas as folhas passaram no parser disponível |
| Python | `py_compile` aprovado |
| Contraste | Testes representativos dos temas aprovados |

O servidor Flask não foi iniciado e não houve captura de navegador nesta execução; o BAT e a renderização visual precisam ser conferidos no Windows do usuário.
