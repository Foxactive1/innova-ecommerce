# Frete via Melhor Envio (cotação e etiqueta)

O checkout cota frete real (Correios PAC/SEDEX e outras transportadoras) pela
API do Melhor Envio. Se a cotação estiver desligada ou
falhar, o checkout usa o frete fixo configurável (`frete.valor_fixo` no admin)
e nunca quebra. A opção **Retirada na loja** (grátis) aparece sempre, salvo
`MELHOR_ENVIO_RETIRADA=false`. A regra de frete grátis acima de
`frete.gratis_acima_de` e o cupom `frete_gratis` continuam valendo.

## Homologação (Sandbox)

1. Crie uma conta em <https://sandbox.melhorenvio.com.br> (separada da de
   produção) e complete o cadastro.
2. No painel, gere um **token pessoal** com o escopo **`shipping-calculate`**
   (Integrações → Tokens). Não cole o token no chat nem no repositório.
3. No Render, serviço `innova-ecommerce` → **Environment**, cadastre:
   - `MELHOR_ENVIO_ENABLED=true`
   - `MELHOR_ENVIO_TOKEN=<token do Sandbox>`
   - `MELHOR_ENVIO_BASE_URL=https://sandbox.melhorenvio.com.br`
   - `MELHOR_ENVIO_CEP_ORIGEM=<CEP de onde os pedidos saem, só números>`
   - `MELHOR_ENVIO_USER_AGENT=InNovaEcom (seu-email@dominio.com.br)`
   - `MELHOR_ENVIO_SERVICES=` (opcional; ids de serviço separados por
     vírgula para restringir transportadoras)
4. Aguarde o redeploy e confira `GET /api/health` com
   `shipping_enabled: true`.
5. Teste: adicione um produto ao carrinho, vá ao checkout, informe um CEP e
   confira as opções com preço/prazo. Finalize uma compra de teste e veja
   `tipo_frete`/prazo no detalhe do pedido no admin.

Antes de homologar, rode a migration manual no Neon (após backup):
`migrations/manual/20261223_add_frete_melhor_envio.sql` — ela adiciona
`tipo_frete`, `frete_servico_id` e `prazo_entrega_dias` em `pedidos`.
Banco novo já nasce com as colunas via `create_all`.

Cadastre **peso e dimensões reais** de cada produto em Admin → Produtos →
Editar; sem isso a cotação usa padrões (0,3 kg, 10×15×20 cm) e o preço pode
divergir do custo real da etiqueta.

## Virada para produção

1. Conta real em <https://melhorenvio.com.br>, saldo/forma de pagamento
   configurados e token de produção com escopo `shipping-calculate`.
2. Troque no Render: `MELHOR_ENVIO_TOKEN` (produção) e
   `MELHOR_ENVIO_BASE_URL=https://melhorenvio.com.br`.
3. Confira CEP de origem, peso/dimensões reais e faça uma compra real de
   baixo valor validando cotação, pedido e etiqueta manual no painel.

## Comportamento e limites

- O preço cobrado é sempre o da **recotação no servidor** ao fechar o
  pedido; valor enviado pelo navegador é ignorado.
- Falha/timeout da API (8s) ou opção escolhida indisponível: cai para a
  entrega padrão fixa e registra o ocorrido no log.
- Sem rastreio automático por webhook nesta etapa (botão manual no admin)
  nem cálculo de embalagem combinada; a etiqueta usa um volume consolidado
  (maiores dimensões, peso somado).


## Etiqueta (compra, geração, impressão e rastreio)

No detalhe de um pedido **pago** com entrega Melhor Envio, o admin tem o
botão **Gerar etiqueta**: a loja insere o envio no carrinho
(`POST /api/v2/me/cart`), compra debitando a Melhor Carteira
(`POST /api/v2/me/shipment/checkout`) e solicita a geração
(`POST /api/v2/me/shipment/generate`). A geração é assíncrona: a primeira
requisição persiste a etapa `gerada` e termina sem solicitar o PDF.
Aguarde alguns minutos e clique em **Obter PDF da etiqueta** para solicitar
a impressão (`POST /api/v2/me/shipment/print`) e consultar o rastreio
(`POST /api/v2/me/shipment/tracking`). Se o PDF ainda não estiver pronto,
a etapa fica salva e uma nova tentativa não repete a compra nem a geração.
Contratos conforme a documentação oficial do Melhor Envio.

Pré-requisitos:

1. As colunas de etiqueta devem existir em `pedidos`. O deploy atualizado
   executa as migrations pendentes de `migrations/manual/` antes de iniciar
   o Gunicorn; confira `docs/migrations.md` e faça backup do Neon.
2. Token com escopos extras além de `shipping-calculate`: `cart-write`,
   `shipping-checkout`, `shipping-generate`, `shipping-print`,
   `shipping-tracking`. Inclua também `cart-read` caso a integração passe
   a consultar/listar o carrinho. Gere um token com os escopos necessários
   e atualize `MELHOR_ENVIO_TOKEN` no Render.
3. **Saldo na Melhor Carteira** suficiente; em produção, conta verificada.
4. Remetente completo nas variáveis `MELHOR_ENVIO_REMETENTE_*` (nome,
   documento CPF/CNPJ, e-mail, telefone, logradouro, número, bairro,
   cidade, UF; CEP reusa `MELHOR_ENVIO_CEP_ORIGEM`).
5. Destinatário precisa de nome, documento (CPF), telefone e endereço
   completo no cadastro — sem isso a geração recusa com a lista do que falta.

Fiscal: com `MELHOR_ENVIO_DECLARACAO_CONTEUDO=true` (padrão), o envio vai
como **não comercial** (declaração de conteúdo, sem `invoice.key`,
`state_register=ISENTO`). Envio comercial exige chave de NF-e e inscrição
estadual — ainda não há campo de NF-e no pedido; não use declaração para
venda comercial sem validar a regra da transportadora/UF.

Incertezas de contrato: as páginas de referência não renderizam exemplos
de resposta de checkout/generate/print/tracking; os parsers aceitam os
formatos documentados por SDKs (`{url}` na impressão, mapa por id no
rastreio) e variações. O Sandbox do Melhor Envio tem instabilidade
conhecida na rota do carrinho (relatos na comunidade oficial); se a
homologação falhar com HTTP 500 em `/me/cart` com payload válido, valide
em produção com valor baixo ou abra chamado com o payload (sem token).
