"""Runner de migrations: aplica, registra, pula, dry-run e falha fechada."""
import pytest
from sqlalchemy import inspect, text

from app.extensions import db
from app.migrations_runner import MigrationError, aplicar_migrations


def _pasta(tmp_path, arquivos):
    for nome, sql in arquivos.items():
        (tmp_path / nome).write_text(sql, encoding="utf-8")
    return str(tmp_path)


def _registradas(app):
    with app.app_context():
        if not inspect(db.engine).has_table("schema_migrations"):
            return set()
        with db.engine.connect() as conn:
            return {linha[0] for linha in conn.execute(
                text("SELECT nome FROM schema_migrations"))}


def test_primeira_execucao_aplica_e_segunda_pula(app, tmp_path):
    pasta = _pasta(tmp_path, {
        "20260101_cria_tabela.sql":
            "CREATE TABLE IF NOT EXISTS exemplo (id INTEGER PRIMARY KEY);"
            "INSERT INTO exemplo (id) VALUES (1);",
        "20260102_outra.sql":
            "CREATE TABLE IF NOT EXISTS exemplo2 (id INTEGER PRIMARY KEY);",
    })
    with app.app_context():
        resumo = aplicar_migrations(diretorio=pasta, echo=lambda *_: None)
        assert resumo["aplicadas"] == ["20260101_cria_tabela.sql",
                                       "20260102_outra.sql"]
        with db.engine.connect() as conn:
            assert conn.execute(text("SELECT COUNT(*) FROM exemplo")).scalar() == 1

        resumo = aplicar_migrations(diretorio=pasta, echo=lambda *_: None)
        assert resumo["aplicadas"] == []
        assert resumo["puladas"] == ["20260101_cria_tabela.sql",
                                     "20260102_outra.sql"]
        with db.engine.connect() as conn:
            # Não executou de novo: o INSERT não duplicou.
            assert conn.execute(text("SELECT COUNT(*) FROM exemplo")).scalar() == 1
    assert _registradas(app) == {"20260101_cria_tabela.sql",
                                 "20260102_outra.sql"}


def test_dry_run_nao_altera_nada(app, tmp_path):
    pasta = _pasta(tmp_path, {
        "20260101_cria_tabela.sql":
            "CREATE TABLE IF NOT EXISTS exemplo (id INTEGER PRIMARY KEY);",
    })
    with app.app_context():
        resumo = aplicar_migrations(diretorio=pasta, dry_run=True,
                                    echo=lambda *_: None)
        assert resumo["pendentes"] == ["20260101_cria_tabela.sql"]
        assert not inspect(db.engine).has_table("exemplo")
        assert not inspect(db.engine).has_table("schema_migrations")


def test_falha_nao_registra_e_para_as_seguintes(app, tmp_path):
    pasta = _pasta(tmp_path, {
        "20260101_ok.sql":
            "CREATE TABLE IF NOT EXISTS exemplo (id INTEGER PRIMARY KEY);",
        "20260102_quebrada.sql":
            "INSERT INTO tabela_que_nao_existe (id) VALUES (1);",
        "20260103_depois.sql":
            "CREATE TABLE IF NOT EXISTS exemplo3 (id INTEGER PRIMARY KEY);",
    })
    with app.app_context():
        with pytest.raises(MigrationError, match="20260102_quebrada"):
            aplicar_migrations(diretorio=pasta, echo=lambda *_: None)
        assert inspect(db.engine).has_table("exemplo")
        assert not inspect(db.engine).has_table("exemplo3")
    assert _registradas(app) == {"20260101_ok.sql"}


def test_sqlite_registra_sintaxe_postgres_sem_executar(app, tmp_path):
    pasta = _pasta(tmp_path, {
        "20260101_postgres.sql":
            "ALTER TABLE pedidos ADD COLUMN IF NOT EXISTS exemplo_col VARCHAR(10);",
    })
    with app.app_context():
        resumo = aplicar_migrations(diretorio=pasta, echo=lambda *_: None)
        assert resumo["registradas_sem_executar"] == ["20260101_postgres.sql"]
        assert resumo["aplicadas"] == []
    assert _registradas(app) == {"20260101_postgres.sql"}


def test_comando_cli(app, tmp_path):
    pasta = _pasta(tmp_path, {
        "20260101_cria_tabela.sql":
            "CREATE TABLE IF NOT EXISTS exemplo (id INTEGER PRIMARY KEY);",
    })
    runner = app.test_cli_runner()
    resultado = runner.invoke(
        args=["aplicar-migrations", "--diretorio", pasta, "--dry-run"])
    assert resultado.exit_code == 0
    assert "pendente" in resultado.output

    resultado = runner.invoke(
        args=["aplicar-migrations", "--diretorio", pasta])
    assert resultado.exit_code == 0
    assert "aplicada: 20260101_cria_tabela.sql" in resultado.output
