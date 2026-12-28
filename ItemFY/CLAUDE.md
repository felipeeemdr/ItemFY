# ItemFY — instruções para agentes de desenvolvimento

Leia este arquivo e `DESIGN.md` antes de alterar qualquer parte visual ou funcional.

## Contexto do produto

ItemFY conecta pessoas que perderam objetos a empresas que os encontraram e, quando necessário, a entregadores para realizar a devolução. O backend atual é Flask; a persistência é SQLite; as páginas são Jinja; a interface usa CSS e JavaScript sem framework.

## Regras de implementação

1. Mapeie primeiro a rota Flask, template, formulário e efeitos no banco envolvidos na tarefa.
2. Não altere contratos de rota, nomes de campos, chaves de sessão, schema ou migrações durante uma tarefa estritamente visual. Quando uma solicitação incluir consentimento ou dados novos, documente a alteração, migre bases existentes sem perda e valide no servidor.
3. Não remova validação server-side porque existe validação no navegador.
4. Não introduza dependências sem necessidade explícita.
5. Faça mudanças pequenas, revisáveis e cobertas por testes.
6. Não use HTML do usuário como markup executável.
7. Preserve os assets oficiais de marca e o seletor entre logo clara e escura.
8. Use tokens de `DESIGN.md`; não crie cores, tamanhos, sombras ou durações avulsas sem atualizar o sistema visual.
9. Concentre animações globais em `static/motion-polish.css` e `static/motion-polish.js`; ajustes de alinhamento, breakpoints e raios ficam em `static/alignment-refinement.css`, carregado por último.
10. Escolha movimento pela função: mudança de página, confirmação, foco, estado ou descoberta de conteúdo. Respeite `prefers-reduced-motion`; nunca esconda conteúdo essencial até o JS carregar.
11. Use Lucide de forma consistente. Ícone isolado precisa de `aria-label`; ícones decorativos precisam ser ocultados de leitores de tela.
12. Respeite navegação por teclado, foco visível, contraste WCAG AA e `prefers-reduced-motion`.
13. Termos de serviço devem ser aceitos com validação server-side; consentimento de e-mail deve ser opcional, separado e nunca pré-marcado.

## Direção visual

A identidade é wayfinding de recuperação de objetos: base neutra quente, carvão, laranja de sinalização, Space Grotesk para títulos e DM Sans para interface. Não transformar páginas em dashboard genérico. Evitar cartões idênticos, subtítulos redundantes, gradientes decorativos, glassmorphism, blur permanente, badges coloridas para tudo e animações que não comunicam estado. Preferir ripple, shimmer curto, hover de superfície, reveal em cascata e transições de rota moderadas a efeitos contínuos. O símbolo oficial é plano: ponto, haste e seta geométrica em laranja, com versões para os temas claro e escuro. Não aplicar volume 3D, brilho plástico ou fundos baked-in.

## Fluxo de trabalho

Caracterização → plano → design → backend (se necessário) → frontend → integração → testes → revisão. Ao alterar uma decisão visual, atualize `DESIGN.md`. Ao terminar, execute os testes disponíveis, registre limitações do ambiente e não declare que um fluxo foi testado se apenas foi analisado estaticamente.

## Verificações

- `python -m py_compile app.py check_database.py manage_couriers.py`
- `python -m unittest discover -s tests -v`
- `node --check static/script.js` e demais arquivos JS
- Validar templates Jinja e referências `url_for`.
- Executar `check_database.py` com um banco novo e uma cópia de banco legado.
- Fazer smoke test de login, cadastro, match, chat, devolução e portal de entregador em servidor real.
