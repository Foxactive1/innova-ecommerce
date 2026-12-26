# Migrations automáticas — InNovaEcom

As migrations SQL de `migrations/manual/` são aplicadas no boot, antes do
Gunicorn, por `flask --app run aplicar-migrations`. O processo cria a tabela
`schema_migrations`, executa arquivos pendentes em ordem alfabética e registra
cada arquivo somente após a execução bem-sucedida.

## Start Command do Render

```bash
PYTHONPATH=. flask --app run create-db && PYTHONPATH=. flask --app run aplicar-migrations && PYTHONPATH=. flask --app run seed-db && gunicorn --workers 1 --threads 4 --timeout 120 --bind 0.0.0.0:$PORT run:app
```

O `render.yaml` e o `Procfile` já usam essa sequência. Se o serviço foi criado
manualmente no Render, confirme o Start Command em Settings: Web Services
criados sem Blueprint não passam a usar o `render.yaml` automaticamente.

## Segurança e operação

- Faça backup do Neon antes de qualquer alteração de schema.
- O runner aplica cada arquivo em uma transação e falha fechado: uma migration
  com erro interrompe o boot e impede o Gunicorn de iniciar com schema parcial.
- Migrations já executadas manualmente devem ser idempotentes. O runner pode
  reaplicá-las uma vez antes de registrá-las em `schema_migrations`.
- Não edite nem remova migrations já registradas. Correções devem entrar em
  um novo arquivo SQL aditivo.
- `--dry-run` lista pendências sem executar SQL:
  `PYTHONPATH=. flask --app run aplicar-migrations --dry-run`.
- Em SQLite, instruções exclusivas do PostgreSQL são registradas sem execução;
  o schema de desenvolvimento/testes é criado pelo `create-db`.
- O advisory lock do PostgreSQL serializa inicializações simultâneas.

## Criar migration

1. Criar arquivo em `migrations/manual/` com prefixo de data e nome descritivo.
2. Preferir `IF NOT EXISTS` e backfills com `WHERE coluna IS NULL`.
3. Evitar operações destrutivas; qualquer remoção/renomeação exige revisão,
   backup validado e plano de rollback.
4. Incluir no mesmo PR a migration e o código que depende dela.
5. Adicionar teste de runner quando houver comportamento especial.

## Rollback

O rollback da aplicação deve ser feito pelo redeploy do commit anterior.
Como as migrations são aditivas, normalmente não é necessário reverter o schema.
Nunca apague registros de `schema_migrations` nem altere um arquivo já aplicado
para forçar uma segunda execução.
