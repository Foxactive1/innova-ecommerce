# app/migrations_runner.py
"""Runner das migrations SQL de ``migrations/manual/``.

Substitui o passo manual de colar SQL no Neon: o Start Command roda
``flask --app run aplicar-migrations`` no boot, antes do gunicorn, e só
as migrations ainda não registradas na tabela ``schema_migrations``
são executadas, em ordem alfabética de nome de arquivo.

Decisões:

- **Falha fechada**: se uma migration falhar, o comando sai com erro e
  o ``&&`` do Start Command impede o gunicorn de subir com código que
  depende de schema que não entrou. A migration que falhou não é
  registrada e as seguintes não rodam; corrigido o problema (ex.:
  ``transacao_id`` duplicado barrando o índice único do lote 1), o
  próximo deploy retoma dela.
- **Cada arquivo numa transação**: ou aplica e registra, ou nada.
- **Migrations são idempotentes por contrato** (``IF NOT EXISTS``,
  ``UPDATE ... WHERE ... IS NULL``): banco onde elas já foram rodadas
  à mão no Neon executa tudo de novo na primeira vez sem efeito
  colateral, e a partir daí o registro em ``schema_migrations`` pula.
- **SQLite (testes/dev)**: arquivos com sintaxe exclusiva do Postgres
  (``ADD COLUMN IF NOT EXISTS``, ``BIGSERIAL``,
  ``TIMESTAMP WITHOUT TIME ZONE``) não são executados — em banco novo o
  ``create_all`` já cria o schema atual — mas são registrados como
  aplicadas para o comportamento ser o mesmo em todo ambiente. SQL
  compatível com SQLite é executado normalmente. Em Postgres (Neon,
  produção) tudo é executado.
- **Concorrência**: em Postgres, um advisory lock serializa runners
  simultâneos (dois deploys/instâncias subindo juntos).
"""
import re
from pathlib import Path

from sqlalchemy import inspect, text

from app.extensions import db

DIRETORIO_PADRAO = Path(__file__).resolve().parent.parent / "migrations" / "manual"

# Sintaxe que o SQLite não entende; ver docstring do módulo.
_MARCADORES_POSTGRES = (
    "ADD COLUMN IF NOT EXISTS",
    "BIGSERIAL",
    "TIMESTAMP WITHOUT TIME ZONE",
)

_DDL_CONTROLE = (
    "CREATE TABLE IF NOT EXISTS schema_migrations ("
    "nome VARCHAR(255) PRIMARY KEY, "
    "aplicada_em TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP)"
)


class MigrationError(RuntimeError):
    """Migration falhou; o boot deve parar (falha fechada)."""


def _dividir_comandos(sql):
    """Divide o SQL em comandos respeitando strings e dollar-quoting."""
    comandos, atual = [], []
    i, n = 0, len(sql)
    while i < n:
        if sql.startswith("--", i):  # comentário de linha
            fim = sql.find("\n", i)
            fim = n if fim == -1 else fim
            atual.append(sql[i:fim])
            i = fim
        elif sql[i] == "'":  # string literal ('' é escape)
            j = i + 1
            while j < n:
                if sql[j] == "'":
                    if j + 1 < n and sql[j + 1] == "'":
                        j += 2
                        continue
                    break
                j += 1
            atual.append(sql[i:j + 1])
            i = j + 1
        elif sql[i] == "$":  # dollar-quoting $tag$...$tag$
            m = re.match(r"\$[A-Za-z_][A-Za-z_0-9]*\$|\$\$", sql[i:])
            if m:
                tag = m.group(0)
                fim = sql.find(tag, i + len(tag))
                fim = n if fim == -1 else fim + len(tag)
                atual.append(sql[i:fim])
                i = fim
            else:
                atual.append(sql[i])
                i += 1
        elif sql[i] == ";":
            comando = "".join(atual).strip()
            if comando:
                comandos.append(comando)
            atual = []
            i += 1
        else:
            atual.append(sql[i])
            i += 1
    resto = "".join(atual).strip()
    if resto:
        comandos.append(resto)
    # Descarta comandos que são só comentário.
    return [c for c in comandos
            if re.sub(r"--[^\n]*", "", c).strip()]


def _arquivos(diretorio):
    diretorio = Path(diretorio)
    if not diretorio.is_dir():
        raise MigrationError(f"Diretório de migrations não encontrado: {diretorio}")
    return sorted(diretorio.glob("*.sql"), key=lambda p: p.name)


def _registradas():
    if not inspect(db.engine).has_table("schema_migrations"):
        return set()
    with db.engine.connect() as conn:
        return {linha[0] for linha in conn.execute(
            text("SELECT nome FROM schema_migrations"))}


def _incompativel_sqlite(sql):
    maiusculo = sql.upper()
    return any(marcador in maiusculo for marcador in _MARCADORES_POSTGRES)


def aplicar_migrations(diretorio=None, dry_run=False, echo=print):
    """Aplica as migrations pendentes; retorna resumo por categoria."""
    arquivos = _arquivos(diretorio or DIRETORIO_PADRAO)
    dialeto = db.engine.dialect.name
    registradas = _registradas()
    resumo = {"aplicadas": [], "puladas": [], "pendentes": [],
              "registradas_sem_executar": []}

    if dry_run:
        for arquivo in arquivos:
            if arquivo.name in registradas:
                resumo["puladas"].append(arquivo.name)
                echo(f"• já aplicada: {arquivo.name}")
            else:
                resumo["pendentes"].append(arquivo.name)
                echo(f"◌ pendente: {arquivo.name}")
        echo(f"Dry-run: {len(resumo['pendentes'])} pendente(s), "
             f"{len(resumo['puladas'])} já aplicada(s). Nada foi alterado.")
        return resumo

    # Advisory lock no Postgres: um runner por vez, mesmo com deploys
    # simultâneos. A conexão fica aberta só durante a execução.
    trava = None
    if dialeto == "postgresql":
        trava = db.engine.connect()
        trava.execute(text("SELECT pg_advisory_lock(hashtext('innovaecom-migrations'))"))
        trava.commit()
        # Outro runner pode ter aplicado enquanto esperávamos a trava.
        registradas = _registradas()
    try:
        with db.engine.begin() as conn:
            conn.execute(text(_DDL_CONTROLE))
        for arquivo in arquivos:
            if arquivo.name in registradas:
                resumo["puladas"].append(arquivo.name)
                echo(f"• já aplicada: {arquivo.name}")
                continue
            sql = arquivo.read_text(encoding="utf-8")
            executar = not (dialeto == "sqlite" and _incompativel_sqlite(sql))
            try:
                with db.engine.begin() as conn:
                    if executar:
                        for comando in _dividir_comandos(sql):
                            conn.execute(text(comando))
                    conn.execute(
                        text("INSERT INTO schema_migrations (nome) VALUES (:nome)"),
                        {"nome": arquivo.name},
                    )
            except Exception as exc:
                raise MigrationError(
                    f"Migration {arquivo.name} falhou e NÃO foi registrada; "
                    f"o boot foi interrompido para não subir código sem o "
                    f"schema correspondente. Corrija a causa e redeploye — "
                    f"a execução retoma desta migration. Erro: {exc}"
                ) from exc
            if executar:
                resumo["aplicadas"].append(arquivo.name)
                echo(f"✓ aplicada: {arquivo.name}")
            else:
                resumo["registradas_sem_executar"].append(arquivo.name)
                echo(f"⊘ registrada sem executar (sintaxe Postgres em "
                     f"SQLite; create_all cobre o schema): {arquivo.name}")
    finally:
        if trava is not None:
            trava.execute(text(
                "SELECT pg_advisory_unlock(hashtext('innovaecom-migrations'))"))
            trava.commit()
            trava.close()

    echo(f"Migrations: {len(resumo['aplicadas'])} aplicada(s), "
         f"{len(resumo['registradas_sem_executar'])} registrada(s) sem "
         f"executar, {len(resumo['puladas'])} já aplicada(s).")
    return resumo
