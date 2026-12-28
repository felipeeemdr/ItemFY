# ItemFY — Python + SQLite

Aplicação local para registro de itens perdidos/encontrados, correspondências, conversas e devolução com retirada ou transporte por entregador.

## Executar no Windows

1. Instale Python 3.10 ou superior e marque **Add Python to PATH**.
2. Extraia o ZIP para uma pasta com permissão de gravação.
3. Execute `INICIAR_ITEMFY.bat`.
4. Na primeira execução, o BAT cria `.venv`, instala as dependências, cria/atualiza o SQLite e abre o navegador.

O sistema cria três contas de acesso para facilitar a demonstração, mas não cria itens, correspondências, conversas ou pedidos fictícios. As três contas são geradas uma única vez no primeiro início; alterações posteriores de senha não são sobrescritas.

### Contas prontas

| Perfil | E-mail | Senha |
|---|---|---|
| Pessoa usuária | `usuario@itemfy.test` | `ItemFY@2026` |
| Empresa | `empresa@itemfy.test` | `ItemFY@2026` |
| Entregador | `entregador@itemfy.test` | `ItemFY@2026` |

A conta de entregador já está liberada para demonstração, mas começa com o expediente desligado. Entre nela e use o botão **Iniciar expediente** para aparecer disponível. Os documentos, a placa e a moto dessa conta são dados sintéticos de demonstração; não representam uma pessoa ou veículo real. As contas `.test` e a senha compartilhada são exclusivas para ambiente local de teste e não devem ser expostas na internet ou usadas em produção.

## Banco

- Arquivo padrão: `instance/itemfy.sqlite3`.
- O SQLite já acompanha o Python; não instale MySQL nem outro serviço.
- Faça backup do banco antes de atualizar o projeto.
- Ao atualizar, mantenha `instance/itemfy.sqlite3` e `.env`.
- O inicializador executa migrações incrementais sem apagar os dados das contas reais.

## Perfis

### Pessoa usuária

Registra o item perdido, acompanha correspondências e, depois que os dois lados confirmam o acordo, escolhe entre **Retirada** e **Entrega**. Quem recebe o item escolhe o método e confirma o agendamento ou o preço.

### Empresa

Registra itens encontrados. O cadastro solicita CNPJ, razão social, nome fantasia, responsável legal, CPF do responsável, atividade, contatos comerciais e endereço.

### Entregador

O acesso à central é separado do painel de usuário/empresa. O cadastro exige idade mínima de 18 anos, CNH A/AB válida, dados da motocicleta, placa, validade da CNH, contato de emergência e declarações. A foto do perfil pode ser enviada no cadastro e aparece para as partes somente depois que um pedido é aceito.

O número completo da CNH não é armazenado; o banco guarda somente os quatro últimos dígitos para referência. O cadastro começa como `PENDENTE`; expediente e aceite de pedidos só são liberados após conferência real dos documentos. A aplicação não consulta Detran, Senatran ou outras bases oficiais, portanto a declaração no formulário não é prova de validade.

Para a operação local, a pessoa responsável deve conferir os documentos e então usar no terminal da pasta ItemFY:

```bat
.venv\Scripts\python.exe manage_couriers.py listar
.venv\Scripts\python.exe manage_couriers.py aprovar ID_ENTREGADOR
.venv\Scripts\python.exe manage_couriers.py reprovar ID_ENTREGADOR
```

A aprovação desliga o expediente. O próprio entregador precisa entrar e iniciar o expediente. A ação administrativa deve ser feita somente após a conferência documental.

## Retirada e entrega

- Depois da confirmação do acordo entre pessoa e empresa, a pessoa escolhe **Retirada** ou **Entrega**. A empresa não escolhe o método por ela.
- **Retirada:** a pessoa define endereço, dia e hora e confirma o ponto no mapa. O agendamento fica registrado e a empresa recebe uma notificação; não há uma segunda confirmação da empresa.
- **Entrega:** a pessoa informa os dois endereços, pesquisa cada endereço e confirma os dois pontos no mapa. Coordenadas ficam em campos internos; a interface não pede latitude/longitude manualmente. Complementos e pontos de referência também são armazenados.
- Em ambos os modos, o painel mostra o endereço e um link para abrir o ponto salvo no mapa.
- A pessoa escolhe a forma de pagamento registrada no pedido. Esta versão não processa PIX nem dinheiro; o acerto é feito diretamente entre as partes.
- A cotação é exibida antes da confirmação. O pedido é gravado no SQLite com status `PROCURANDO` e fica visível na central para entregadores aprovados e em expediente.
- A central do entregador consulta novas ofertas periodicamente. O endereço exato só é liberado depois do aceite.
- No aceite, o banco grava um retrato dos dados do entregador: nome, telefone, foto, marca, modelo, cor e placa. A pessoa e a empresa passam a ver esses dados na tela da devolução.
- A coleta e a entrega usam códigos de quatro dígitos. O código de coleta fica com a empresa; o código final fica com a pessoa que recebe o item.

## Mapa e cotação

A pesquisa de endereço usa Nominatim/OpenStreetMap sob demanda, com cache local e limite de uma consulta por segundo. O mapa usa os tiles públicos do OpenStreetMap e exibe atribuição. É necessário acesso à internet para carregar a cartografia e pesquisar endereços. Os serviços públicos têm capacidade limitada e disponibilidade sem SLA; para uso contínuo, volume maior ou operação comercial, configure um provedor de geocodificação/tiles próprio. Não use o endpoint público para autocomplete, consulta em massa ou pré-carregamento de áreas. [Política de tiles](https://operations.osmfoundation.org/policies/tiles/) · [Política do Nominatim](https://operations.osmfoundation.org/policies/nominatim/).

A cotação atual é uma estimativa local. Usa distância geodésica entre os pontos com acréscimo configurável para aproximar o percurso por ruas, mais fatores de horário, dia da semana e quantidade de entregadores online. Não utiliza roteamento de ruas em tempo real e não deve ser apresentada como tarifa final de mercado.

Configuração no `.env`:

```ini
ITEMFY_DELIVERY_BASE=5.00
ITEMFY_DELIVERY_PER_KM=1.85
ITEMFY_COURIER_SHARE=0.88
```

## Segurança e limites

- Formulários POST protegidos por CSRF.
- Senhas com bcrypt (custo 12) e limite de 72 bytes por compatibilidade com bcrypt; novas senhas exigem ao menos 12 caracteres, com maiúscula, minúscula, número e símbolo.
- Limitação persistente de falhas de login: 5 falhas por combinação de e-mail/origem e 30 falhas por origem em 15 minutos resultam em bloqueio temporário de 15 minutos. E-mails inexistentes recebem uma verificação bcrypt de custo equivalente para reduzir enumeração por tempo.
- Códigos de retirada, coleta e entrega bloqueiam novas tentativas por 15 minutos depois de 5 erros.
- A versão da sessão é verificada em cada requisição autenticada; troca de senha invalida sessões anteriores.
- Cookies de sessão `HttpOnly` e `SameSite=Lax`; no modo HTTPS, a aplicação usa nome `__Host-`, `Secure` e HSTS.
- Cabeçalhos `CSP`, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`, `frame-ancestors` e `Cross-Origin-Opener-Policy`.
- Fotos de itens armazenadas fora da pasta pública; a rota verifica proprietário ou participação em correspondência.
- Trigger SQLite impede atribuir duas entregas ativas ao mesmo entregador, inclusive sob requisições concorrentes.
- Cadastro de entregador restrito a maiores de 18 anos e CNH A/AB declarada válida, com conferência manual obrigatória.
- Endereços completos não aparecem nas ofertas antes do aceite.
- Anexos do chat ficam fora da pasta pública e são entregues somente a participantes autorizados.
- O servidor escuta em `127.0.0.1`; somente o próprio computador acessa essa instalação.
- O serviço de mapas e a cotação não substituem confirmação de rota, análise de risco, seguro, pagamento ou suporte operacional.

Para operação em dispositivos diferentes será necessário publicar o app em servidor, ativar HTTPS, configurar banco compartilhado, autenticação de operadores, provedor de mapas/rotas, política de privacidade/retensão, meios de pagamento e procedimentos formais de verificação e segurança.

## Arquivos principais

- `app.py`: rotas, autenticação, cotação, logística e SQLite.
- `schema_itemfy.sql`: esquema inicial.
- `check_database.py`: cria/verifica o banco e garante as três contas de acesso, sem semear itens ou pedidos fictícios.
- `manage_couriers.py`: administração local dos cadastros de entregadores.
- `templates/`: telas da aplicação.
- `static/`: estilos, scripts, logos e fotos de perfil.
- `private_uploads/items/`: fotos dos itens, servidas somente a usuários autorizados.
- `private_uploads/chat/`: anexos privados do chat.
- `instance/`: banco SQLite e chave de sessão.
- `docs/`: plano, pesquisa GitHub e auditoria de segurança.
- `tests/`: verificações automáticas sem dependências externas.


## Verificação local do pacote

Execute no diretório do projeto, depois de instalar as dependências: `python check_database.py` para inicializar e verificar a base e `python -m unittest discover -s tests -v` para executar os testes de esquema e contratos estáticos. O verificador aceita itens e pedidos que você criar manualmente nas contas prontas; ele valida somente a estrutura, integridade referencial e existência dos três perfis.


## Identidade visual e redesign

A camada visual atual está documentada em [`DESIGN.md`](DESIGN.md). As instruções de manutenção de interface estão em [`CLAUDE.md`](CLAUDE.md), e o plano e a pesquisa que fundamentam o redesign estão em `docs/FRONTEND_REDESIGN_PLAN.md` e `docs/RESEARCH_GITHUB.md`.

- `static/brand-system.css` aplica os tokens semânticos depois da folha-base, sem alterar rotas ou regras de negócio.
- `Space Grotesk` dá personalidade aos títulos; `DM Sans` mantém leitura e controles claros.
- Os temas claro e escuro possuem paletas separadas, foco visível e suporte a `prefers-reduced-motion`.
- O símbolo plano original (ponto, haste e seta) em laranja foi aplicado aos dois temas e aos favicons. Os arquivos anteriores foram preservados como `itemfy-icon-original-*.webp`.
- `static/motion-polish.css` e `static/motion-polish.js` centralizam transição entre páginas, reveal que reaparece ao reentrar no scroll, ripple, spotlight, shimmer, magnetic hover, crossfade de tema, barra de leitura, feedback de formulário e entrada de conteúdo dinâmico.
- A página inicial agora inclui escolha imediata entre perda e achado, etapas, explicação dos dois públicos, privacidade e perguntas frequentes, sem métricas ou depoimentos fictícios. O fluxo de devolução explicita as etapas de endereço, estimativa e busca por entregador.
- A lista dos efeitos escolhidos e as restrições de acessibilidade estão em `docs/MOTION_SYSTEM.md`.


### Laboratório de interfaces

No servidor local, abra `http://127.0.0.1:8000/laboratorio` (ou a porta indicada pelo BAT). A página oferece acesso às três contas de demonstração para testar as interfaces de pessoa, empresa e entregador. Ela é restrita a conexões locais e não cria itens, matches, mensagens ou pedidos fictícios. A senha de demonstração é a mesma listada na tabela de contas acima.

## Alinhamento responsivo e consentimento (28/12/2026)

- Navegação mobile própria, grids e paddings revisados para celular e desktop.
- Escala de cantos mais suave, mantendo Space Grotesk + DM Sans e a paleta ItemFY.
- Cadastro exige aceite dos Termos de Serviço e da Política de Privacidade.
- Autorização opcional para novidades por e-mail é gravada de forma independente no SQLite. O envio depende de provedor de e-mail, ainda não configurado nesta distribuição.
- Rotas `/termos` e `/privacidade` incluídas.

