# auth.py - Módulo de Autenticação e Autorização
from flask import jsonify, request, current_app
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    jwt_required,
    get_jwt_identity,
    get_jwt,
    verify_jwt_in_request
)
from functools import wraps
from datetime import datetime, timedelta
from models import Usuario
from database import db


def criar_resposta(sucesso, mensagem, dados=None, status_code=200):
    """
    Cria resposta padronizada para a API.
    
    Args:
        sucesso (bool): Se a operação foi bem-sucedida
        mensagem (str): Mensagem descritiva
        dados (dict): Dados adicionais (opcional)
        status_code (int): Código HTTP de status
    
    Returns:
        tuple: (response, status_code)
    """
    resposta = {
        'sucesso': sucesso,
        'mensagem': mensagem,
        'dados': dados if dados is not None else {},
        'timestamp': datetime.utcnow().isoformat()
    }
    return jsonify(resposta), status_code


def token_required(f):
    """
    Decorator para rotas que requerem autenticação JWT.
    Usa flask-jwt-extended para validação.
    
    Usage:
        @app.route('/api/protected')
        @token_required
        def protected_route(current_user):
            return {'message': f'Hello {current_user.nome}'}
    """
    @wraps(f)
    @jwt_required()
    def decorated(*args, **kwargs):
        try:
            # Obter ID do usuário do token
            user_id = get_jwt_identity()
            
            # Buscar usuário no banco
            current_user = Usuario.query.get(user_id)
            
            if not current_user:
                return criar_resposta(
                    False,
                    "Usuário não encontrado",
                    status_code=401
                )
            
            if not current_user.ativo:
                return criar_resposta(
                    False,
                    "Usuário inativo",
                    status_code=401
                )
            
            # Atualizar último acesso
            current_user.ultimo_acesso = datetime.utcnow()
            db.session.commit()
            
            return f(current_user, *args, **kwargs)
            
        except Exception as e:
            current_app.logger.error(f'Erro na autenticação: {e}')
            return criar_resposta(
                False,
                "Erro na autenticação",
                status_code=401
            )
    
    return decorated


def admin_required(f):
    """
    Decorator para rotas que requerem privilégios de administrador.
    Deve ser usado em conjunto com @token_required.
    
    Usage:
        @app.route('/api/admin/users')
        @token_required
        @admin_required
        def admin_route(current_user):
            return {'message': 'Admin access granted'}
    """
    @wraps(f)
    def decorated(current_user, *args, **kwargs):
        if not current_user.admin:
            return criar_resposta(
                False,
                "Acesso negado: privilégios de administrador necessários",
                status_code=403
            )
        return f(current_user, *args, **kwargs)
    
    return decorated


def optional_token(f):
    """
    Decorator para rotas que aceitam autenticação opcional.
    Se houver token, valida e passa o usuário, senão passa None.
    
    Usage:
        @app.route('/api/products')
        @optional_token
        def products(current_user):
            # current_user pode ser None ou Usuario
            if current_user:
                # Mostrar preços personalizados
                pass
            else:
                # Mostrar preços padrão
                pass
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        current_user = None
        
        try:
            verify_jwt_in_request(optional=True)
            user_id = get_jwt_identity()
            
            if user_id:
                current_user = Usuario.query.get(user_id)
                
                if current_user and current_user.ativo:
                    current_user.ultimo_acesso = datetime.utcnow()
                    db.session.commit()
                else:
                    current_user = None
                    
        except Exception as e:
            current_app.logger.debug(f'Token opcional não fornecido ou inválido: {e}')
        
        return f(current_user, *args, **kwargs)
    
    return decorated


def gerar_tokens(usuario):
    """
    Gera access token e refresh token para um usuário.
    
    Args:
        usuario (Usuario): Instância do modelo Usuario
    
    Returns:
        dict: Dicionário com access_token e refresh_token
    """
    # Claims adicionais (informações extras no token)
    additional_claims = {
        'nome': usuario.nome,
        'email': usuario.email,
        'admin': usuario.admin
    }
    
    # Criar tokens
    access_token = create_access_token(
        identity=usuario.id,
        additional_claims=additional_claims,
        expires_delta=timedelta(hours=1)
    )
    
    refresh_token = create_refresh_token(
        identity=usuario.id,
        expires_delta=timedelta(days=30)
    )
    
    return {
        'access_token': access_token,
        'refresh_token': refresh_token,
        'token_type': 'Bearer',
        'expires_in': 3600  # 1 hora em segundos
    }


def validar_credenciais(email, senha):
    """
    Valida credenciais de login.
    
    Args:
        email (str): Email do usuário
        senha (str): Senha em texto plano
    
    Returns:
        tuple: (sucesso, mensagem, usuario)
    """
    if not email or not senha:
        return False, "Email e senha são obrigatórios", None
    
    # Buscar usuário
    usuario = Usuario.query.filter_by(email=email).first()
    
    if not usuario:
        return False, "Credenciais inválidas", None
    
    # Verificar senha
    if not usuario.verificar_senha(senha):
        return False, "Credenciais inválidas", None
    
    # Verificar se está ativo
    if not usuario.ativo:
        return False, "Conta desativada. Entre em contato com o suporte", None
    
    # Verificar se email foi verificado (opcional)
    if not usuario.email_verificado:
        return False, "Email não verificado. Verifique sua caixa de entrada", None
    
    return True, "Login realizado com sucesso", usuario


def verificar_permissao(usuario, recurso, acao='read'):
    """
    Verifica se usuário tem permissão para acessar um recurso.
    
    Args:
        usuario (Usuario): Instância do usuário
        recurso (str): Nome do recurso (ex: 'produtos', 'pedidos')
        acao (str): Tipo de ação ('read', 'write', 'delete')
    
    Returns:
        bool: True se tem permissão, False caso contrário
    """
    # Admin tem acesso total
    if usuario.admin:
        return True
    
    # Definir permissões por recurso
    permissoes_usuario = {
        'produtos': ['read'],
        'categorias': ['read'],
        'carrinho': ['read', 'write'],
        'pedidos': ['read', 'write'],
        'conta': ['read', 'write'],
        'cupons': ['read']
    }
    
    permissoes = permissoes_usuario.get(recurso, [])
    return acao in permissoes


def registrar_tentativa_login(email, sucesso, ip_address=None):
    """
    Registra tentativa de login para segurança.
    
    Args:
        email (str): Email da tentativa
        sucesso (bool): Se a tentativa foi bem-sucedida
        ip_address (str): IP de origem
    """
    try:
        from models import LogAcesso
        
        log = LogAcesso(
            email=email,
            sucesso=sucesso,
            ip_address=ip_address or request.remote_addr,
            user_agent=request.headers.get('User-Agent', '')
        )
        db.session.add(log)
        db.session.commit()
        
    except Exception as e:
        current_app.logger.warning(f'Erro ao registrar log de acesso: {e}')


def verificar_bloqueio_conta(email):
    """
    Verifica se conta está temporariamente bloqueada por tentativas falhas.
    
    Args:
        email (str): Email para verificar
    
    Returns:
        tuple: (bloqueado, mensagem)
    """
    try:
        from models import LogAcesso
        from datetime import datetime, timedelta
        
        # Contar tentativas falhas nas últimas 15 minutos
        tempo_limite = datetime.utcnow() - timedelta(minutes=15)
        
        tentativas_falhas = LogAcesso.query.filter(
            LogAcesso.email == email,
            LogAcesso.sucesso == False,
            LogAcesso.data_criacao >= tempo_limite
        ).count()
        
        # Bloquear após 5 tentativas falhas
        if tentativas_falhas >= 5:
            return True, "Conta temporariamente bloqueada. Tente novamente em 15 minutos"
        
        return False, ""
        
    except Exception as e:
        current_app.logger.warning(f'Erro ao verificar bloqueio: {e}')
        return False, ""


def enviar_email_verificacao(usuario):
    """
    Envia email de verificação para novo usuário.
    
    Args:
        usuario (Usuario): Instância do usuário
    
    Returns:
        bool: True se enviado com sucesso
    """
    try:
        from flask_mail import Message
        
        # Gerar token de verificação
        token = create_access_token(
            identity=usuario.id,
            expires_delta=timedelta(hours=24)
        )
        
        # Criar URL de verificação
        verification_url = f"{request.host_url}verificar-email?token={token}"
        
        # Criar mensagem
        msg = Message(
            subject='Verifique seu email - InNovaEcom',
            recipients=[usuario.email],
            html=f"""
            <h2>Bem-vindo ao InNovaEcom!</h2>
            <p>Olá {usuario.nome},</p>
            <p>Clique no link abaixo para verificar seu email:</p>
            <p><a href="{verification_url}">Verificar Email</a></p>
            <p>Este link expira em 24 horas.</p>
            <br>
            <p>Atenciosamente,<br>Equipe InNovaEcom</p>
            """
        )
        
        # Enviar
        from flask_mail import Mail
        mail = Mail(current_app)
        mail.send(msg)
        
        return True
        
    except Exception as e:
        current_app.logger.error(f'Erro ao enviar email de verificação: {e}')
        return False


def enviar_email_recuperacao_senha(usuario):
    """
    Envia email de recuperação de senha.
    
    Args:
        usuario (Usuario): Instância do usuário
    
    Returns:
        bool: True se enviado com sucesso
    """
    try:
        from flask_mail import Message
        
        # Gerar token de recuperação
        token = create_access_token(
            identity=usuario.id,
            expires_delta=timedelta(hours=2)
        )
        
        # Criar URL de recuperação
        reset_url = f"{request.host_url}redefinir-senha?token={token}"
        
        # Criar mensagem
        msg = Message(
            subject='Recuperação de Senha - InNovaEcom',
            recipients=[usuario.email],
            html=f"""
            <h2>Recuperação de Senha</h2>
            <p>Olá {usuario.nome},</p>
            <p>Recebemos uma solicitação de recuperação de senha.</p>
            <p>Clique no link abaixo para redefinir sua senha:</p>
            <p><a href="{reset_url}">Redefinir Senha</a></p>
            <p>Este link expira em 2 horas.</p>
            <p>Se você não solicitou isso, ignore este email.</p>
            <br>
            <p>Atenciosamente,<br>Equipe InNovaEcom</p>
            """
        )
        
        # Enviar
        from flask_mail import Mail
        mail = Mail(current_app)
        mail.send(msg)
        
        return True
        
    except Exception as e:
        current_app.logger.error(f'Erro ao enviar email de recuperação: {e}')
        return False


def get_user_from_token():
    """
    Obtém usuário atual do token JWT.
    
    Returns:
        Usuario: Instância do usuário ou None
    """
    try:
        user_id = get_jwt_identity()
        return Usuario.query.get(user_id) if user_id else None
    except:
        return None


def revogar_token(jti):
    """
    Revoga um token JWT (blacklist).
    Requer implementação de blacklist no config.
    
    Args:
        jti (str): JWT ID do token
    """
    try:
        from models import TokenBlacklist
        
        token = TokenBlacklist(jti=jti)
        db.session.add(token)
        db.session.commit()
        
        current_app.logger.info(f'Token revogado: {jti}')
        
    except Exception as e:
        current_app.logger.error(f'Erro ao revogar token: {e}')


def verificar_token_revogado(jwt_header, jwt_payload):
    """
    Callback para verificar se token está na blacklist.
    Deve ser registrado no JWT manager.
    
    Returns:
        bool: True se token está revogado
    """
    try:
        from models import TokenBlacklist
        
        jti = jwt_payload['jti']
        return TokenBlacklist.query.filter_by(jti=jti).first() is not None
        
    except Exception as e:
        current_app.logger.error(f'Erro ao verificar token revogado: {e}')
        return False