# app/services/auth_service.py
import hashlib
from datetime import datetime, timezone

from flask import current_app, request
from flask_jwt_extended import create_access_token, create_refresh_token
from itsdangerous import BadData, URLSafeTimedSerializer

from app.extensions import db
from app.models.log_acesso import LogAcesso
from app.models.token_blacklist import TokenBlacklist
from app.models.usuario import Usuario
from app.services.email_service import EmailService
from app.utils.validators import somente_digitos, validate_documento, validate_phone

# Finalidades distintas: um token de verificação nunca serve para redefinir
# senha e vice-versa; nenhum dos dois é um JWT de acesso/refresh.
_SALT_VERIFICACAO = "innovaecom-email-verification"
_SALT_REDEFINICAO = "innovaecom-password-reset"


class AuthService:
    # -- tokens assinados de finalidade única ------------------------------
    @staticmethod
    def _serializer(salt):
        return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt=salt)

    @classmethod
    def gerar_token_verificacao(cls, usuario):
        return cls._serializer(_SALT_VERIFICACAO).dumps(
            {"uid": usuario.id, "email": usuario.email}
        )

    @staticmethod
    def _fingerprint_senha(usuario):
        # Vincula o token ao hash atual: ao trocar a senha, o hash muda e
        # qualquer link de redefinição já emitido deixa de valer (uso único).
        return hashlib.sha256(
            (usuario.senha_hash or "").encode("utf-8")
        ).hexdigest()[:16]

    @classmethod
    def gerar_token_redefinicao(cls, usuario):
        return cls._serializer(_SALT_REDEFINICAO).dumps(
            {"uid": usuario.id, "fp": cls._fingerprint_senha(usuario)}
        )

    @classmethod
    def _carregar_token(cls, token, salt, max_age_config):
        if not isinstance(token, str) or not token:
            return None
        try:
            payload = cls._serializer(salt).loads(
                token, max_age=current_app.config[max_age_config]
            )
        except BadData:
            return None
        return payload if isinstance(payload, dict) else None

    # -- autenticação -------------------------------------------------------
    @staticmethod
    def login(email, senha):
        """Autentica usuário e retorna tokens JWT."""
        usuario = Usuario.query.filter_by(email=email).first()

        ip = request.remote_addr

        if not usuario or not usuario.check_senha(senha):
            LogAcesso.registrar(email=email, sucesso=False, ip=ip)
            return None, "Credenciais inválidas"

        if not usuario.ativo:
            LogAcesso.registrar(email=email, sucesso=False, ip=ip)
            return None, "Conta desativada"

        usuario.ultimo_acesso = datetime.now(timezone.utc)
        db.session.commit()

        additional_claims = {'admin': usuario.admin, 'nome': usuario.nome}
        # JWT "sub" deve ser string para compatibilidade com validação PyJWT.
        access_token = create_access_token(identity=str(usuario.id), additional_claims=additional_claims)
        refresh_token = create_refresh_token(identity=str(usuario.id))

        LogAcesso.registrar(email=email, sucesso=True, usuario_id=usuario.id, ip=ip)

        return {
            'access_token': access_token,
            'refresh_token': refresh_token,
            'usuario': usuario.to_dict()
        }, None

    @classmethod
    def registrar(cls, nome, email, senha, telefone=None, cpf_cnpj=None):
        """Registra novo usuário e envia o e-mail de verificação.

        Retorna (usuario, erro, email_verificacao_enviado). Falha no envio
        não desfaz o cadastro: o usuário pode pedir reenvio depois.
        """
        if not nome or len(nome.strip()) < 2:
            return None, "Nome deve ter pelo menos 2 caracteres", False

        email = email.strip().lower()
        if not Usuario.validate_email(email):
            return None, "Email inválido", False

        if Usuario.query.filter_by(email=email).first():
            return None, "Email já cadastrado", False

        if len(senha) < 8:
            return None, "Senha deve ter pelo menos 8 caracteres", False

        # Telefone e documento são exigidos no cadastro: sem eles a
        # etiqueta de envio não pode ser gerada depois da compra.
        telefone_digitos = somente_digitos(telefone)
        if not validate_phone(telefone_digitos):
            return None, "Informe um telefone/WhatsApp válido com DDD.", False
        documento = somente_digitos(cpf_cnpj)
        if not validate_documento(documento):
            return None, "Informe um CPF ou CNPJ válido.", False
        if Usuario.query.filter_by(cpf=documento).first():
            return None, "CPF/CNPJ já cadastrado. Faça login ou recupere sua senha.", False

        usuario = Usuario(
            nome=nome.strip(),
            email=email,
            telefone=telefone_digitos,
            cpf=documento,
            email_verificado=False,
        )
        usuario.set_senha(senha)

        db.session.add(usuario)
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            return None, "E-mail ou CPF/CNPJ já cadastrado.", False

        enviado = EmailService.enviar_verificacao(
            usuario, cls.gerar_token_verificacao(usuario)
        )
        return usuario, None, enviado

    @staticmethod
    def refresh_token(identity):
        """Gera novo access token a partir do refresh token."""
        try:
            usuario = db.session.get(Usuario, int(identity))
        except (TypeError, ValueError):
            return None, "Usuário inválido ou inativo"
        if not usuario or not usuario.ativo:
            return None, "Usuário inválido ou inativo"

        additional_claims = {'admin': usuario.admin, 'nome': usuario.nome}
        access_token = create_access_token(identity=str(identity), additional_claims=additional_claims)
        return {'access_token': access_token}, None

    @staticmethod
    def logout(jti, identity):
        """Revoga token (adiciona à blacklist)."""
        from flask_jwt_extended import get_jwt
        jwt_data = get_jwt()
        exp = datetime.fromtimestamp(jwt_data['exp'], tz=timezone.utc)

        token_blacklist = TokenBlacklist(
            jti=jti,
            usuario_id=int(identity),
            expiracao=exp,
            motivo='logout'
        )
        db.session.add(token_blacklist)
        db.session.commit()
        return True, "Logout realizado com sucesso"

    # -- verificação de e-mail ----------------------------------------------
    @classmethod
    def verificar_email(cls, token):
        """Confirma o e-mail a partir do token assinado enviado por e-mail."""
        payload = cls._carregar_token(
            token, _SALT_VERIFICACAO, "EMAIL_VERIFICATION_TOKEN_MAX_AGE"
        )
        if not payload:
            return False, "Link de verificação inválido ou expirado."

        usuario = db.session.get(Usuario, payload.get("uid"))
        if not usuario or usuario.email != payload.get("email"):
            return False, "Link de verificação inválido ou expirado."
        if not usuario.ativo:
            return False, "Conta desativada. Procure o suporte."

        if not usuario.email_verificado:
            usuario.email_verificado = True
            db.session.commit()
        return True, "E-mail verificado com sucesso. Você já pode entrar."

    @classmethod
    def solicitar_reenvio_verificacao(cls, email):
        """Reenvia a verificação se aplicável; retorna True se enviou.

        Quem chama deve responder sempre com a mesma mensagem genérica,
        exista ou não a conta (anti-enumeração).
        """
        usuario = Usuario.query.filter_by(email=email).first()
        if not usuario or not usuario.ativo or usuario.email_verificado:
            return False
        return EmailService.enviar_verificacao(
            usuario, cls.gerar_token_verificacao(usuario)
        )

    # -- recuperação de senha ------------------------------------------------
    @classmethod
    def solicitar_recuperacao_senha(cls, email):
        """Envia o link de redefinição se a conta existir e estiver ativa.

        Quem chama deve responder sempre com a mesma mensagem genérica,
        exista ou não a conta (anti-enumeração).
        """
        usuario = Usuario.query.filter_by(email=email).first()
        if not usuario or not usuario.ativo:
            return False
        return EmailService.enviar_recuperacao_senha(
            usuario, cls.gerar_token_redefinicao(usuario)
        )

    @classmethod
    def redefinir_senha(cls, token, nova_senha):
        """Troca a senha a partir do token de uso único enviado por e-mail."""
        payload = cls._carregar_token(
            token, _SALT_REDEFINICAO, "PASSWORD_RESET_TOKEN_MAX_AGE"
        )
        if not payload:
            return False, "Link de redefinição inválido ou expirado. Solicite um novo."

        usuario = db.session.get(Usuario, payload.get("uid"))
        if (
            not usuario
            or not usuario.ativo
            or payload.get("fp") != cls._fingerprint_senha(usuario)
        ):
            return False, "Link de redefinição inválido ou expirado. Solicite um novo."

        usuario.set_senha(nova_senha)
        # Quem recebeu o link provou controle do e-mail da conta.
        usuario.email_verificado = True
        db.session.commit()
        return True, "Senha redefinida com sucesso. Entre com a nova senha."
