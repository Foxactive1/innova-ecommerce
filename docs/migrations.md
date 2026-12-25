# Migrations automáticas — InNovaEcom

As migrations SQL de `migrations/manual/` são aplicadas **automaticamente
no boot**, sem colar SQL no Neon e sem Shell no Render (o plano free não
tem). O Start Command é:

```bash
PYTHONPATH=. flask --app run create-db && PYTHONPATH=. flask --app run aplicar-migrations && PYTHONPATH=. flask --app run seed-db && gunicorn --workers 1 --threads 4 --timeout 120 --bind 0.0.0.0:$PORT run:app
```

> ⚠️ Serviço criado como **Web Service manual** no Render não lê o
> `render.yaml`: atualize o **Start Command** em Settings do serviço para
> o comando acima (uma vez) e faça Manual Deploy. A partir daí, toda
> migration nova entra sozinha no deploy seguinte.

## Como funciona

- `aplicar-migrations` (`app/migrations_runner.py`) cria a tabela de
  controle `schema_migrations` (nome do arquivo + quando aplicou) e
  executa, em **ordem alfabética**, os arquivos `*.sql` ainda não
  registrados — cada um numa transação, registrando ao concluir.
- Já registrada = pulada. Rodar de novo é no-op.
- **Falha fechada**: se uma migration falhar, o comando sai com erro, o
  `&&` impede o gunicorn de subir e o deploy não entra — melhor não
  subir do que subir código sem o schema correspondente. A migration que
  falhou não é registrada e as seguintes não rodam; corrija a causa
  (ex.: dado duplicado barrando um índice único) e redeploye: a execução
  retoma dela.
- Banco onde as migrations já foram rodadas à mão: na primeira execução
  automática elas rodam de novo, sem efeito, porque são idempotentes por
  contrato (abaixo), e ficam registradas.
- `--dry-run` lista o que está pendente sem alterar nada:
  `PYTHONPATH=. flask --app run aplicar-migrations --dry-run`
- SQLite (testes/dev): arquivo com sintaxe exclusiva do Postgres
  (`ADD COLUMN IF NOT EXISTS`, `BIGSERIAL`, ...) é registrado sem
  executar — banco novo já nasce com o schema atual via `create-db`.
  Em Postgres (Neon/produção) tudo é executado.
- Migrations **não** rodam no import do app: só pelo comando, no boot.

## Criando uma migration nova

1. Arquivo em `migrations/manual/` com nome ordenável e descritivo:
   `AAAAMMDD_descricao_curta.sql` (a ordem de execução é a alfabética).
2. **Idempotente obrigatória**: `CREATE TABLE/INDEX IF NOT EXISTS`,
   `ADD COLUMN IF NOT EXISTS`, `UPDATE ... WHERE coluna IS NULL`. Ela
   precisa poder rodar duas vezes sem erro e sem efeito colateral.
3. **Aditiva por padrão**: nada de `DROP`, `DELETE` ou renomear coluna
   sem revisão explícita e backup antes — migration destrutiva é
   proibida sem esse cuidado, porque ela roda sozinha no deploy.
4. A migration entra **no mesmo PR do código** que depende dela. Não há
   mais passo manual no Neon nem ordem "migration antes do merge": o
   deploy aplica a migration antes de o gunicorn subir com o código novo.
5. Comentário no topo do arquivo explicando o quê e o porquê, como nas
   existentes.

## Rollback

Migrations são aditivas: voltar o código (redeploy do commit anterior)
não exige desfazer schema. Se uma migration precisar ser revertida,
escreva uma nova migration corrigindo — nunca edite nem apague uma já
registrada em `schema_migrations`.
