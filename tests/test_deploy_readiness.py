"""Prontidão de deploy: health informativo e bootstrap idempotente."""
from app.extensions import db
from app.models.categoria import Categoria


def test_health_informa_commit_e_flags_sem_expor_segredos(app, client, monkeypatch):
    monkeypatch.setenv("RENDER_GIT_COMMIT", "73da0ae1234567890")
    app.config.update(
        ASAAS_ENABLED=False,
        MAIL_USERNAME="loja@example.test",
        MAIL_PASSWORD="segredo-que-nao-pode-vazar",
        MAIL_SUPPRESS_SEND=False,
    )

    response = client.get("/api/health")

    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["database"] == "healthy"
    assert data["commit"] == "73da0ae"
    assert data["payments_enabled"] is False
    assert data["mail_configured"] is True
    assert b"segredo-que-nao-pode-vazar" not in response.data


def test_create_db_e_seed_sao_idempotentes(app):
    runner = app.test_cli_runner()

    for _ in range(2):
        assert runner.invoke(args=["create-db"]).exit_code == 0
        result = runner.invoke(args=["seed-db"])
        assert result.exit_code == 0, result.output

    with app.app_context():
        assert Categoria.query.count() == 4
        assert db.session.execute(
            db.text("SELECT COUNT(*) FROM pedidos")
        ).scalar() == 0
