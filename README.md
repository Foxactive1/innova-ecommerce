# InNovaEcom

Aplicação de e-commerce construída com Flask, SQLAlchemy, Jinja2, Bootstrap e JavaScript.

> **Status:** em desenvolvimento. O checkout/pagamento está desativado até que o provedor seja integrado de ponta a ponta. Não habilite vendas em produção antes de concluir e validar essa integração.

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

As tabelas são gerenciadas por Flask-Migrate/Alembic. Não use `db.create_all()` como substituto de migrações em produção.

```bash
flask --app run.py db init
flask --app run.py db migrate -m "initial schema"
flask --app run.py db upgrade
```

Execute `db init` apenas se o diretório de migrações ainda não existir. Revise todo SQL de migração e faça backup antes de aplicar alterações em bancos que já contenham dados.

## Testes

```bash
pytest -q
```

A suíte usa banco SQLite isolado e não deve apontar para dados de produção.

## Produção

Defina no provedor de hospedagem:

- `FLASK_ENV=production`
- `SECRET_KEY` e `JWT_SECRET_KEY` fortes, diferentes entre si e com pelo menos 32 caracteres.
- `DATABASE_URL` apontando para PostgreSQL.
- `CORS_ORIGINS` com os domínios reais da aplicação.

Comando de inicialização recomendado:

```bash
gunicorn --workers 2 --threads 4 --bind 0.0.0.0:$PORT run:app
```

Não publique `.env`, chaves, senhas, dumps ou arquivos de banco. Configure backup e monitore logs.

## Fluxos ainda pendentes

1. Checkout e integração do provedor de pagamento, incluindo criação de intenção de pagamento, webhook assinado, idempotência, reconciliação e reembolso.
2. Fluxo de verificação de e-mail e recuperação de senha.
3. Regras completas de cupons por usuário e concorrência de uso.
4. Migrações versionadas e validação de esquema no PostgreSQL de produção.
5. Autenticação das páginas administrativas por mecanismo compatível com a navegação do browser.
6. Revisão jurídica e operacional de Política de Privacidade, Termos e LGPD.

## Segurança

Se alguma credencial real já esteve em um commit público, considere-a comprometida e faça sua rotação. Apagar um arquivo no commit atual não remove o segredo do histórico Git. Faça a rotação antes de qualquer limpeza de histórico e nunca reutilize essas credenciais.
