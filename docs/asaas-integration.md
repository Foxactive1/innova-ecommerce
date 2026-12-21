# Integração Asaas — InNovaEcom

## Arquitetura

O InNovaEcom cria o pedido no backend, registra a cobrança no Asaas e redireciona o comprador para a fatura hospedada pelo provedor. A cobrança utiliza `billingType=UNDEFINED`, permitindo que a conta Asaas apresente as formas de pagamento habilitadas (PIX e cartão). O InNovaEcom não coleta nem armazena dados de cartão.

O status do pedido só muda para `confirmado` quando chega o evento `PAYMENT_RECEIVED`. `PAYMENT_CONFIRMED` representa pagamento confirmado pelo Asaas, mas ainda sem saldo disponível, portanto não libera a expedição.

## Configuração

Defina no ambiente do backend:

- `ASAAS_ENABLED=false` até concluir a homologação.
- `ASAAS_BASE_URL=https://api-sandbox.asaas.com/v3` para Sandbox.
- `ASAAS_API_KEY`: chave privada do mesmo ambiente.
- `ASAAS_WEBHOOK_TOKEN`: token aleatório exclusivo, de 32 a 255 caracteres, sem espaços. Não reutilize a API Key.\n- O CPF/CNPJ é obrigatório para criar um pagador novo; o checkout solicita esse dado apenas quando o cadastro Asaas ainda não existe.

Permissões mínimas da chave: CUSTOMER:READ, CUSTOMER:WRITE e PAYMENT:WRITE; para estornos, também PAYMENT_REFUND:WRITE. Em Produção, substitua a URL pela base oficial `https://api.asaas.com/v3` e utilize a chave de Produção correspondente. Nunca exponha essas variáveis no frontend ou no repositório.

## Migration

Antes de ativar o gateway, faça backup e execute uma única vez:

`migrations/manual/20261221_add_asaas_webhook_events.sql`

A migration cria apenas a tabela aditiva de eventos; não altera nem remove dados existentes. Não é executada automaticamente pela aplicação.

## Webhook

Cadastre no painel Asaas a URL pública final:

`https://SEU-DOMINIO/api/webhooks/asaas`

- Versão da API: 3.
- Tipo de envio: sequencial.
- Auth Token: exatamente o valor configurado em `ASAAS_WEBHOOK_TOKEN`.
- Eventos: `PAYMENT_CONFIRMED`, `PAYMENT_RECEIVED`, `PAYMENT_OVERDUE`, `PAYMENT_REFUNDED`, `PAYMENT_PARTIALLY_REFUNDED`, `PAYMENT_DELETED`, `PAYMENT_CREDIT_CARD_CAPTURE_REFUSED`, `PAYMENT_REFUND_IN_PROGRESS` e `PAYMENT_REFUND_DENIED`.

O Asaas envia o token no header `asaas-access-token`. Esse token é diferente da API Key. O endpoint persiste o ID do evento com restrição única e responde duplicatas sem repetir a regra de negócio.

## Fluxo de compra

1. O comprador autentica-se e mantém os itens no carrinho do servidor.
2. A página de checkout carrega endereços e itens por API.
3. O backend recalcula valores e cria o pedido com base no carrinho e nos preços vigentes.
4. O backend consulta/reutiliza o cliente Asaas e cria a cobrança hospedada.
5. O navegador é redirecionado para `invoiceUrl`.
6. O Webhook atualiza o estado do pedido conforme os eventos recebidos.

## Homologação obrigatória

- [ ] Aplicar a migration no banco de homologação após backup.
- [ ] Configurar credenciais Sandbox e `ASAAS_ENABLED=true` somente em homologação.
- [ ] Cadastrar Webhook e confirmar entrega direta em HTTPS, sem redirecionamento HTTP.
- [ ] Testar PIX recebido e cartão recebido.
- [ ] Testar evento duplicado e evento atrasado.
- [ ] Testar vencimento, falha de captura, estorno total e parcial.
- [ ] Conferir se o pedido não é confirmado antes de `PAYMENT_RECEIVED`.
- [ ] Conferir pedido cancelado que recebe pagamento tardio: deve ir para `revisao_pagamento` e exigir conciliação manual.
- [ ] Validar reenvio/timeout na criação da cobrança e concorrência antes de liberar tráfego real.

## Limitações conhecidas antes de Produção

A criação de cobrança precisa de uma camada adicional de idempotência por tentativa de checkout para recuperar com segurança respostas inconclusivas ou concorrentes. Em caso de timeout na criação, não repita cegamente a operação: concilie pelo `externalReference` do pedido na API/Logs do Asaas. O gateway permanece desativado por padrão até que esse cenário seja tratado e os testes Sandbox sejam concluídos.


## Estorno administrativo

O endpoint administrativo `POST /api/admin/pedidos/{pedido_id}/estorno` solicita um estorno total ou parcial ao Asaas. Exige JWT de administrador e cobrança Asaas vinculada ao pedido.

Exemplo de estorno integral:

```json
{"descricao": "Solicitação de cancelamento pelo cliente"}
```

Exemplo de estorno parcial:

```json
{"valor": 25.50, "descricao": "Devolução parcial de item"}
```

A resposta HTTP 202 significa que a solicitação foi enviada, não que o dinheiro já foi devolvido. A aplicação mantém o pedido como `estorno_solicitado` e só atualiza para estorno parcial ou total quando receber os eventos `PAYMENT_PARTIALLY_REFUNDED` ou `PAYMENT_REFUNDED`. Eventos `PAYMENT_REFUND_IN_PROGRESS` e `PAYMENT_REFUND_DENIED` também são tratados. A chave Asaas deve possuir a permissão `PAYMENT_REFUND:WRITE`.
