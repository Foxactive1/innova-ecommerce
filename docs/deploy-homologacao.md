# Deploy e homologação — InNovaEcom

Roteiro para colocar o InNovaEcom no ar em **homologação** (Render + Neon +
Asaas Sandbox + SMTP) e depois virar para produção. Nenhum passo aqui liga
vendas reais: o gateway só é habilitado no fim do checklist.

> O repositório também está conectado a um projeto na Vercel, cujo preview
> falha porque não há configuração de deploy para este Flask monolítico.
> A recomendação é hospedar a aplicação inteira no Render (blueprint
> `render.yaml` na raiz) e desconectar/ignorar o projeto da Vercel para
> parar de gerar deploy quebrado a cada PR.

## 1. Banco de dados (Neon)

1. Crie um projeto PostgreSQL no Neon (ex.: `innova-ecommerce`) e copie a
   connection string (`postgresql://...?sslmode=require`).
2. Guarde a URL só no painel da hospedagem (`DATABASE_URL`) — nunca no Git.
3. Banco **novo**: as tabelas e dados iniciais são criados no boot pelo
   `startCommand` (`create-db` + `aplicar-migrations` + `seed-db`,
   idempotentes).
4. Banco **existente com dados**: nada manual — o boot aplica as migrations
   pendentes de `migrations/manual/` automaticamente, antes do gunicorn
   (ver `docs/migrations.md`). Backup continua recomendado antes de
   migrations destrutivas, que exigem revisão.

## 2. Aplicação (Render)

1. No Render: **New → Blueprint**, conecte o repositório
   `Foxactive1/innova-ecommerce` e confirme o `render.yaml`.
2. O plano `free` é só para homologação (hiberna sem tráfego; o primeiro
   acesso/webhook pode demorar). Antes de vender, suba para um plano pago.
3. Preencha as variáveis marcadas `sync: false` no painel:

   | Variável | Valor em homologação |
   |---|---|
   | `DATABASE_URL` | connection string do Neon |
   | `PUBLIC_BASE_URL` | URL pública do serviço, ex.: `https://innova-ecommerce.onrender.com` |
   | `CORS_ORIGINS` | a mesma URL pública |
   | `ASAAS_API_KEY` | chave do **Sandbox** (permissões abaixo) |
   | `ASAAS_WEBHOOK_TOKEN` | token aleatório exclusivo, 32–255 caracteres |
   | `MAIL_USERNAME` / `MAIL_PASSWORD` | credenciais SMTP (senha de app, se Gmail) |
   | `MAIL_DEFAULT_SENDER` | remetente, ex.: `InNovaEcom <seu@email>` |

   `SECRET_KEY` e `JWT_SECRET_KEY` são geradas pelo blueprint
   (`generateValue`) e `ASAAS_ENABLED` nasce `false`.
4. Deploy e confira `GET /api/health`: deve responder `database: healthy`,
   o `commit` curto da `main`, `payments_enabled: false` e
   `mail_configured: true` (após preencher o SMTP).
> Se o serviço foi criado como **Web Service** manual em vez de Blueprint, o
> Render ignora o `render.yaml` e tenta o start padrão `gunicorn app:app`,
> que falha neste projeto. Nesse caso, em **Settings** do serviço defina o
> **Start Command** abaixo, cadastre todas as variáveis da tabela (mais
> `FLASK_ENV=production`, `SECRET_KEY` e `JWT_SECRET_KEY` fortes e
> diferentes, `ASAAS_ENABLED=false` e
> `ASAAS_BASE_URL=https://api-sandbox.asaas.com/v3`) e o **Health Check
> Path** `/api/health`; depois faça **Manual Deploy**:
>
> ```bash
> PYTHONPATH=. flask --app run create-db && PYTHONPATH=. flask --app run aplicar-migrations && PYTHONPATH=. flask --app run seed-db && gunicorn --workers 1 --threads 4 --timeout 120 --bind 0.0.0.0:$PORT run:app
> ```

5. Crie o administrador (interativo, pede e-mail/nome/senha): pelo shell do
   serviço ou localmente apontando para o mesmo banco, sem versionar a URL:

   ```bash
   PYTHONPATH=. flask --app run create-admin
   ```

## 3. Asaas Sandbox

1. Na conta Sandbox, crie uma chave de API com as permissões mínimas:
   `CUSTOMER:READ`, `CUSTOMER:WRITE`, `PAYMENT:READ`, `PAYMENT:WRITE` e
   `PAYMENT_REFUND:WRITE`.
2. Cadastre o webhook para `https://SEU-DOMINIO/api/webhooks/asaas`
   (API v3, envio sequencial, Auth Token = `ASAAS_WEBHOOK_TOKEN`, eventos
   listados em `docs/asaas-integration.md`).
3. Só então mude `ASAAS_ENABLED=true` no painel e redeploye. Confira no
   `/api/health` que `payments_enabled` virou `true`.

## 4. Smoke tests de homologação

- [ ] `GET /api/health` saudável, commit esperado.
- [ ] Cadastro novo recebe e-mail de verificação e o link confirma a conta.
- [ ] "Esqueci a senha" envia link; redefinir troca a senha e o link não
      funciona de novo.
- [ ] Login de cliente e login administrativo (`/admin/login`).
- [ ] Cadastrar categoria/produto no admin; produto aparece na vitrine.
- [ ] Carrinho → checkout → redireciona para a fatura hospedada do Asaas.
- [ ] Pagar com PIX no Sandbox: webhook chega e o pedido vira `pago`/
      `confirmado` somente após `PAYMENT_RECEIVED`.
- [ ] Repetir o checkout com clique duplo/retry: mesmo pedido e mesma
      cobrança (idempotência), sem duplicar estoque.
- [ ] Cartão aprovado e cartão recusado (cartões de teste da documentação
      do Asaas Sandbox); recusa não confirma o pedido.
- [ ] Estorno total e parcial pelo admin; status só muda via webhook.
- [ ] Webhook duplicado/atrasado não regride o pedido.

## 5. Virada para produção

1. Suba o plano do Render (sem hibernação) e configure o domínio próprio
   com HTTPS; atualize `PUBLIC_BASE_URL` e `CORS_ORIGINS`.
2. Troque para a conta Asaas de produção: nova chave (mesmas permissões),
   `ASAAS_BASE_URL=https://api.asaas.com/v3`, novo `ASAAS_WEBHOOK_TOKEN` e
   webhook de produção cadastrado. Nunca reutilize credenciais do Sandbox.
3. SMTP de produção com domínio/remetente próprios (SPF/DKIM).
4. Backup do banco agendado e testado; monitore logs e `/api/health`.
5. Rotacione qualquer credencial que já tenha aparecido no histórico Git
   antigo antes de divulgar a loja.

## Rollback

- Aplicação: no Render, redeploy do commit anterior (a `main` é a fonte).
- Gateway: `ASAAS_ENABLED=false` desliga novos checkouts sem derrubar a
  loja; pedidos já pagos continuam sendo atualizados pelo webhook.
- Banco: restaure o backup do Neon; migrations são aditivas e idempotentes (docs/migrations.md).
