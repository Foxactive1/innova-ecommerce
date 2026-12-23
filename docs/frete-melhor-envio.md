# Frete via Melhor Envio (cotação)

O checkout cota frete real (Correios PAC/SEDEX e outras transportadoras) pela
API do Melhor Envio. Nesta etapa é **só cotação**: a etiqueta ainda é comprada
manualmente no painel do Melhor Envio. Se a cotação estiver desligada ou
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
- Sem compra de etiqueta, rastreio automático ou cálculo de embalagem
  combinada nesta etapa; cada item é cotado com suas dimensões.
