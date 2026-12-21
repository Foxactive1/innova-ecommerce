# app/services/auth_service.py
from datetime import datetime, timezone
from flask import request, current_app
from flask_jwt_extended import create_access_token, create_refresh_token
from app.extensions import db
from app.models.usuario import Usuario
from app.models.log_acesso import LogAcesso
from app.models.token_blacklist import TokenBlacklist

class AuthService:
    @staticmethod
    def login(email, senha):
        """Autentica usuário e retorna tokens JWT."""
        usuario = Usuario.query.filter_by(email=email).first()
        
        # Registrar tentativa (falha ou sucesso)
        ip = request.remote_addr
        user_agent = request.headers.get('User-Agent', '')
        
        if not usuario or not usuario.check_senha(senha):
            LogAcesso.registrar(email=email, sucesso=False, ip=ip)
            return None, "Credenciais inválidas"
        
        if not usuario.ativo:
            LogAcesso.registrar(email=email, sucesso=False, ip=ip)
            return None, "Conta desativada"
        
        # Atualizar último acesso
        usuario.ultimo_acesso = datetime.now(timezone.utc)
        db.session.commit()
        
        # Gerar tokens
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

    @staticmethod
    def registrar(nome, email, senha):
        """Registra novo usuário."""
        # Validações
        if not nome or len(nome.strip()) < 2:
            return None, "Nome deve ter pelo menos 2 caracteres"
        
        email = email.strip().lower()
        if not Usuario.validate_email(email):
            return None, "Email inválido"
        
        if Usuario.query.filter_by(email=email).first():
            return None, "Email já cadastrado"
        
        if len(senha) < 8:
            return None, "Senha deve ter pelo menos 8 caracteres"
        
        # Criar usuário
        usuario = Usuario(
            nome=nome.strip(),
            email=email,
            email_verificado=False  # Enviar email de verificação depois
        )
        usuario.set_senha(senha)
        
        db.session.add(usuario)
        db.session.commit()
        
        # TODO: Enviar email de verificação
        
        return usuario, None

    @staticmethod
    def refresh_token(identity):
        """Gera novo access token a partir do refresh token."""
        usuario = Usuario.query.get(identity)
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

    @staticmethod
    def verificar_email(token):
        """Verifica email do usuário via token JWT."""
        from flask_jwt_extended import decode_token
        try:
            decoded = decode_token(token)
            user_id = decoded['sub']
            usuario = Usuario.query.get(user_id)
            if usuario:
                usuario.email_verificado = True
                db.session.commit()
                return True, "Email verificado com sucesso"
            return False, "Usuário não encontrado"
        except Exception as e:
            current_app.logger.error(f"Erro ao verificar email: {e}")
            return False, "Token inválido ou expirado"