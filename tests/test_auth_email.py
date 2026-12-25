"""Verificação de e-mail e recuperação de senha."""
import re

from flask_jwt_extended import create_access_token

from app.extensions import db, mail
from app.models.usuario import Usuario
from app.services.auth_service import AuthService

SENHA = "SenhaForte123"
NOVA_SENHA = "OutraSenha456"


def _registrar(client, email="cliente@example.test"):
    with mail.record_messages() as outbox:
        response = client.post(
            "/api/auth/registro",
            json={"nome": "Cliente Teste", "email": email, "senha": SENHA,
                  "telefone": "(16) 99999-8888", "cpf_cnpj": "529.982.247-25"},
        )
    return response, outbox


def _token_do_email(mensagem, trecho):
    match = re.search(rf"{trecho}/([A-Za-z0-9_.\-]+)", mensagem.body)
    assert match, mensagem.body
    return match.group(1)


def _usuario(app, email="cliente@example.test"):
    with app.app_context():
        return Usuario.query.filter_by(email=email).first()


def test_registro_envia_email_de_verificacao_e_link_confirma(app, client):
    response, outbox = _registrar(client)

    assert response.status_code == 201
    assert response.get_json()["data"]["email_verificacao_enviado"] is True
    assert len(outbox) == 1
    assert outbox[0].recipients == ["cliente@example.test"]
    assert "https://loja.example.test/verificar-email/" in outbox[0].body

    token = _token_do_email(outbox[0], "verificar-email")
    confirmacao = client.get(f"/api/auth/verificar-email/{token}")
    assert confirmacao.status_code == 200

    usuario = _usuario(app)
    assert usuario.email_verificado is True

    # Confirmar de novo com o mesmo link é idempotente.
    assert client.get(f"/api/auth/verificar-email/{token}").status_code == 200


def test_pagina_de_verificacao_confirma_e_mostra_sucesso(app, client):
    _, outbox = _registrar(client)
    token = _token_do_email(outbox[0], "verificar-email")

    response = client.get(f"/verificar-email/{token}")
    assert response.status_code == 200
    assert "E-mail verificado" in response.get_data(as_text=True)
    assert _usuario(app).email_verificado is True


def test_token_jwt_de_acesso_nao_verifica_email(app, client):
    _registrar(client)
    usuario = _usuario(app)
    with app.app_context():
        jwt_token = create_access_token(identity=str(usuario.id))

    response = client.get(f"/api/auth/verificar-email/{jwt_token}")
    assert response.status_code == 400
    assert _usuario(app).email_verificado is False


def test_link_de_verificacao_expirado_e_adulterado_sao_recusados(app, client):
    _, outbox = _registrar(client)
    token = _token_do_email(outbox[0], "verificar-email")

    adulterado = token[:-2] + ("aa" if not token.endswith("aa") else "bb")
    assert client.get(f"/api/auth/verificar-email/{adulterado}").status_code == 400

    app.config["EMAIL_VERIFICATION_TOKEN_MAX_AGE"] = -1
    assert client.get(f"/api/auth/verificar-email/{token}").status_code == 400
    assert _usuario(app).email_verificado is False


def test_reenvio_de_verificacao_e_anti_enumeracao(app, client):
    _registrar(client)

    with mail.record_messages() as outbox_existente:
        existente = client.post(
            "/api/auth/reenviar-verificacao",
            json={"email": "cliente@example.test"},
        )
    with mail.record_messages() as outbox_inexistente:
        inexistente = client.post(
            "/api/auth/reenviar-verificacao",
            json={"email": "ninguem@example.test"},
        )

    assert existente.status_code == inexistente.status_code == 200
    assert existente.get_json()["message"] == inexistente.get_json()["message"]
    assert existente.get_json()["success"] == inexistente.get_json()["success"] is True
    assert len(outbox_existente) == 1
    assert len(outbox_inexistente) == 0

    # Depois de verificado, não reenvia mais.
    usuario = _usuario(app)
    with app.app_context():
        usuario = db.session.get(Usuario, usuario.id)
        usuario.email_verificado = True
        db.session.commit()
    with mail.record_messages() as outbox:
        client.post(
            "/api/auth/reenviar-verificacao",
            json={"email": "cliente@example.test"},
        )
    assert len(outbox) == 0


def test_recuperacao_e_anti_enumeracao_e_redefine_senha_uma_unica_vez(app, client):
    _registrar(client)

    with mail.record_messages() as outbox:
        existente = client.post(
            "/api/auth/recuperar-senha", json={"email": "cliente@example.test"}
        )
    with mail.record_messages() as outbox_inexistente:
        inexistente = client.post(
            "/api/auth/recuperar-senha", json={"email": "ninguem@example.test"}
        )

    assert existente.status_code == inexistente.status_code == 200
    assert existente.get_json()["message"] == inexistente.get_json()["message"]
    assert existente.get_json()["success"] == inexistente.get_json()["success"] is True
    assert len(outbox) == 1
    assert len(outbox_inexistente) == 0

    token = _token_do_email(outbox[0], "redefinir-senha")

    # Senha fraca não consome o link.
    fraca = client.post(
        "/api/auth/redefinir-senha", json={"token": token, "senha": "fraca"}
    )
    assert fraca.status_code == 400

    redefinicao = client.post(
        "/api/auth/redefinir-senha", json={"token": token, "senha": NOVA_SENHA}
    )
    assert redefinicao.status_code == 200

    # Uso único: o mesmo link não serve de novo.
    reuso = client.post(
        "/api/auth/redefinir-senha", json={"token": token, "senha": SENHA}
    )
    assert reuso.status_code == 400

    login_antiga = client.post(
        "/api/auth/login",
        json={"email": "cliente@example.test", "senha": SENHA},
    )
    assert login_antiga.status_code == 401
    login_nova = client.post(
        "/api/auth/login",
        json={"email": "cliente@example.test", "senha": NOVA_SENHA},
    )
    assert login_nova.status_code == 200

    # Redefinir pela caixa de entrada também comprova o e-mail.
    assert _usuario(app).email_verificado is True


def test_tokens_nao_sao_intercambiaveis_entre_finalidades(app, client):
    _registrar(client)
    usuario = _usuario(app)
    with app.app_context():
        usuario = db.session.get(Usuario, usuario.id)
        token_verificacao = AuthService.gerar_token_verificacao(usuario)
        token_redefinicao = AuthService.gerar_token_redefinicao(usuario)

    assert client.post(
        "/api/auth/redefinir-senha",
        json={"token": token_verificacao, "senha": NOVA_SENHA},
    ).status_code == 400
    assert client.get(
        f"/api/auth/verificar-email/{token_redefinicao}"
    ).status_code == 400
    assert _usuario(app).email_verificado is False


def test_cadastro_funciona_sem_smtp_configurado(app, client):
    app.config.update(
        MAIL_SUPPRESS_SEND=False, MAIL_USERNAME=None, MAIL_PASSWORD=None
    )
    response = client.post(
        "/api/auth/registro",
        json={"nome": "Sem Smtp", "email": "sem-smtp@example.test", "senha": SENHA,
              "telefone": "16988887777", "cpf_cnpj": "11144477735"},
    )
    assert response.status_code == 201
    assert response.get_json()["data"]["email_verificacao_enviado"] is False
    assert _usuario(app, "sem-smtp@example.test") is not None


def test_paginas_de_recuperacao_e_redefinicao_renderizam(client):
    recuperacao = client.get("/recuperar-senha")
    assert recuperacao.status_code == 200
    assert "Recuperar senha" in recuperacao.get_data(as_text=True)

    redefinicao = client.get("/redefinir-senha/token-de-exemplo")
    assert redefinicao.status_code == 200
    assert "Nova senha" in redefinicao.get_data(as_text=True)

    invalida = client.get("/verificar-email/token-invalido")
    assert invalida.status_code == 400
    assert "Link inválido" in invalida.get_data(as_text=True)
