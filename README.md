# InNovaEcom

Aplicação de e-commerce construída com Flask, SQLAlchemy, Jinja2, Bootstrap e JavaScript.

> **Status:** em homologação operacional. O fluxo Asaas (PIX/cartão hospedado), webhooks e estornos está implementado; o responsável pelo projeto informou que os testes do Asaas Sandbox foram concluídos. A ativação em produção continua condicionada às credenciais e configurações do ambiente real. A integração Melhor Envio está implementada; a geração de etiqueta foi ajustada para respeitar o processamento assíncrono da API.

## Arquitetura oficial

A aplicação executada por `run.py` usa o pacote `app/`:

- `app/api/`: endpoints REST e contratos JSON.
- `app/admin/`: páginas administrativas.
- `app/models/`: entidades SQLAlchemy.
- `app/services/`: regras de negócio.
- `app/web/`: páginas públicas.
- `app/templates/` e `app/static/`: interface web.

Os módulos Python que permanecem na raiz são legado de versões anteriores. A inicialização oficial é `from app import create_app`; novos recursos devem ser implementados no pacote `app/`. A remoção definitiva dos módulos legados deve ocorrer após confirmar que nenhuma integração externa os utiliza.

## Requisitos e desenvolvimento local

- Python 3.11+
- PostgreSQL recomendado para produção (SQLite pode ser usado localmente)
- pip

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
source .venv/bin/activate

pip install -r requirements-dev.txt
copy .env.example .env
```

Edite o `.env` para desenvolvimento: defina `FLASK_ENV=development`, mantenha o SQLite local ou configure PostgreSQL e gere chaves próprias.

```bash
python run.py
```

A aplicação ficará disponível em `http://127.0.0.1:5000`.

## Banco de dados e migrações

As migrations operacionais do projeto ficam em `migrations/manual/*.sql` e são
aplicadas pelo comando `aplicar-migrations`, antes do Gunicorn, no boot do
Render. O runner mantém o histórico em `schema_migrations`, executa somente
arquivos pendentes e interrompe o boot se alguma migration falhar.

```bash
# Simular sem alterar o banco
PYTHONPATH=. flask --app run aplicar-migrations --dry-run

# Aplicar migrations pendentes
PYTHONPATH=. flask --app run aplicar-migrations
```

O `create-db` cria tabelas ausentes, mas não substitui migrations em bancos
existentes. Faça backup do Neon antes de qualquer alteração de schema. Consulte
`docs/migrations.md` para o comportamento, a ordem e o rollback.


## Testes

```bash
pytest -q
```

A suíte usa banco SQLite isolado e não deve apontar para dados de produção.

## Produção

Deploy de homologação (Render + Neon + Asaas Sandbox) tem blueprint pronto
em `render.yaml` e roteiro completo em `docs/deploy-homologacao.md`.

Defina no provedor de hospedagem:

- `FLASK_ENV=production`
- `SECRET_KEY` e `JWT_SECRET_KEY` fortes, diferentes entre si e com pelo menos 32 caracteres.
- `DATABASE_URL` apontando para PostgreSQL; o Start Command executa automaticamente as migrations pendentes antes de iniciar o Gunicorn.
- `CORS_ORIGINS` com os domínios reais da aplicação.
- Para pagamentos: variáveis `ASAAS_*` conforme `docs/asaas-integration.md` (chave com `PAYMENT:READ` incluída).
- Para frete: cotação Melhor Envio com variáveis `MELHOR_ENVIO_*` conforme `docs/frete-melhor-envio.md` (desativada por padrão; fallback para o frete fixo).
- Para e-mails: variáveis `MAIL_*` e `PUBLIC_BASE_URL` (seção abaixo).

Comando de inicialização do Render (preservar esta ordem):

```bash
PYTHONPATH=. flask --app run create-db && PYTHONPATH=. flask --app run aplicar-migrations && PYTHONPATH=. flask --app run seed-db && gunicorn --workers 1 --threads 4 --timeout 120 --bind 0.0.0.0:$PORT run:app
```

Não aumente o número de workers sem configurar armazenamento compartilhado
(Redis) para cache e rate limit.

Não publique `.env`, chaves, senhas, dumps ou arquivos de banco. Configure backup e monitore logs.

## E-mail transacional

Verificação de e-mail e recuperação de senha usam links assinados de
finalidade única (não são JWTs de acesso): verificação válida por 48 horas
(`EMAIL_VERIFICATION_TOKEN_HOURS`) e redefinição de senha por 60 minutos
(`PASSWORD_RESET_TOKEN_MINUTES`), esta de uso único — trocar a senha invalida
links já emitidos. Os pedidos de reenvio/recuperação respondem sempre com a
mesma mensagem genérica, exista ou não a conta.

Para enviar de verdade, configure `MAIL_USERNAME`, `MAIL_PASSWORD`,
`MAIL_DEFAULT_SENDER` e `PUBLIC_BASE_URL` (URL pública da loja, usada nos
links). Sem credenciais SMTP, nenhum e-mail é enviado — o cadastro continua
funcionando e a ausência é registrada em log. Páginas: `/verificar-email/<token>`,
`/recuperar-senha` e `/redefinir-senha/<token>`; API em
`/api/auth/reenviar-verificacao`, `/api/auth/recuperar-senha` e
`/api/auth/redefinir-senha`.

## Fluxos ainda pendentes

1. Homologação operacional do Melhor Envio: compra, geração assíncrona e obtenção do PDF no ambiente configurado.
2. Conferência do Start Command no serviço Render já existente (Blueprint ou Web Service manual).
3. Validar migrations pendentes no Neon com backup e `aplicar-migrations --dry-run` antes do primeiro boot atualizado.
4. Revisão jurídica e operacional de Política de Privacidade, Termos e LGPD.
5. Remoção dos módulos legados da raiz, após confirmar que nenhuma integração externa os utiliza.

## Segurança

Se alguma credencial real já esteve em um commit público, considere-a comprometida e faça sua rotação. Apagar um arquivo no commit atual não remove o segredo do histórico Git. Faça a rotação antes de qualquer limpeza de histórico e nunca reutilize essas credenciais.
