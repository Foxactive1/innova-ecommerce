
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager

# Instâncias globais
db = SQLAlchemy()
jwt = JWTManager()


def init_db(app):
    """
    Inicializa o banco de dados com a aplicação Flask.
    
    Args:
        app: Instância da aplicação Flask
    """
    db.init_app(app)
    jwt.init_app(app)
    
    # Configurar callbacks do JWT
    setup_jwt_callbacks(app)
    
    app.logger.info("✅ Database e JWT inicializados")


def setup_jwt_callbacks(app):
    """Configura callbacks para JWT"""
    
    @jwt.expired_token_loader
    def expired_token_callback(jwt_header, jwt_payload):
        """Callback quando token expira"""
        from flask import jsonify
        return jsonify({
            'success': False,
            'message': 'Token expirado. Faça login novamente.'
        }), 401
    
    @jwt.invalid_token_loader
    def invalid_token_callback(error):
        """Callback quando token é inválido"""
        from flask import jsonify
        return jsonify({
            'success': False,
            'message': 'Token inválido. Faça login novamente.'
        }), 401
    
    @jwt.unauthorized_loader
    def missing_token_callback(error):
        """Callback quando token está ausente"""
        from flask import jsonify
        return jsonify({
            'success': False,
            'message': 'Token de acesso não fornecido.'
        }), 401
    
    @jwt.revoked_token_loader
    def revoked_token_callback(jwt_header, jwt_payload):
        """Callback quando token foi revogado"""
        from flask import jsonify
        return jsonify({
            'success': False,
            'message': 'Token foi revogado.'
        }), 401
    
    # Verificar se token está na blacklist (se implementado)
    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(jwt_header, jwt_payload):
        """Verifica se token está na blacklist"""
        try:
            from models import TokenBlacklist
            jti = jwt_payload['jti']
            token = TokenBlacklist.query.filter_by(jti=jti).first()
            return token is not None
        except:
            return False


# ============================================
# FUNÇÕES DE HASHING (Substituindo Bcrypt)
# ============================================

import hashlib
import secrets
import hmac


def generate_password_hash(password, method='pbkdf2:sha256', salt_length=16):
    """
    Gera hash de senha usando PBKDF2-SHA256.
    Compatível com werkzeug.security mas usando apenas biblioteca padrão.
    
    Args:
        password (str): Senha em texto plano
        method (str): Método de hash (ignorado, sempre usa pbkdf2:sha256)
        salt_length (int): Tamanho do salt em bytes
    
    Returns:
        str: Hash da senha no formato 'pbkdf2:sha256:iterations$salt$hash'
    """
    # Gerar salt aleatório
    salt = secrets.token_hex(salt_length)
    
    # Número de iterações (quanto maior, mais seguro mas mais lento)
    iterations = 260000
    
    # Gerar hash usando PBKDF2
    pwd_hash = hashlib.pbkdf2_hmac(
        'sha256',
        password.encode('utf-8'),
        salt.encode('utf-8'),
        iterations
    )
    
    # Converter para hexadecimal
    hash_hex = pwd_hash.hex()
    
    # Formato: pbkdf2:sha256:iterations$salt$hash
    return f"pbkdf2:sha256:{iterations}${salt}${hash_hex}"


def check_password_hash(pwhash, password):
    """
    Verifica se a senha corresponde ao hash.
    
    Args:
        pwhash (str): Hash da senha armazenado
        password (str): Senha em texto plano para verificar
    
    Returns:
        bool: True se a senha está correta
    """
    try:
        # Verificar formato do hash
        if not pwhash or not pwhash.startswith('pbkdf2:sha256:'):
            return False
        
        # Extrair partes do hash
        parts = pwhash.split('$')
        if len(parts) != 3:
            return False
        
        # Extrair iterações, salt e hash
        method_iterations = parts[0]  # pbkdf2:sha256:260000
        salt = parts[1]
        stored_hash = parts[2]
        
        # Extrair número de iterações
        iterations = int(method_iterations.split(':')[2])
        
        # Gerar hash da senha fornecida com o mesmo salt
        pwd_hash = hashlib.pbkdf2_hmac(
            'sha256',
            password.encode('utf-8'),
            salt.encode('utf-8'),
            iterations
        )
        
        # Comparar hashes de forma segura (evita timing attacks)
        return hmac.compare_digest(pwd_hash.hex(), stored_hash)
        
    except Exception as e:
        print(f"Erro ao verificar senha: {e}")
        return False


# ============================================
# FUNÇÕES AUXILIARES
# ============================================

def generate_token(length=32):
    """
    Gera token aleatório seguro.
    
    Args:
        length (int): Tamanho do token em bytes
    
    Returns:
        str: Token hexadecimal
    """
    return secrets.token_hex(length)


def generate_secure_filename(original_filename):
    """
    Gera nome de arquivo seguro.
    
    Args:
        original_filename (str): Nome original do arquivo
    
    Returns:
        str: Nome de arquivo seguro
    """
    import re
    from datetime import datetime
    
    # Remover caracteres perigosos
    filename = re.sub(r'[^\w\s.-]', '', original_filename)
    
    # Adicionar timestamp para unicidade
    timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
    
    # Separar nome e extensão
    if '.' in filename:
        name, ext = filename.rsplit('.', 1)
        return f"{name}_{timestamp}.{ext}"
    
    return f"{filename}_{timestamp}"


def create_tables(app):
    """
    Cria todas as tabelas do banco de dados.
    
    Args:
        app: Instância da aplicação Flask
    """
    with app.app_context():
        db.create_all()
        app.logger.info("✅ Tabelas criadas com sucesso")


def drop_tables(app):
    """
    Remove todas as tabelas do banco de dados.
    CUIDADO: Esta operação é irreversível!
    
    Args:
        app: Instância da aplicação Flask
    """
    with app.app_context():
        db.drop_all()
        app.logger.warning("⚠️ Todas as tabelas foram removidas")


def reset_database(app):
    """
    Reseta o banco de dados (remove e recria todas as tabelas).
    CUIDADO: Todos os dados serão perdidos!
    
    Args:
        app: Instância da aplicação Flask
    """
    with app.app_context():
        db.drop_all()
        db.create_all()
        app.logger.warning("⚠️ Banco de dados resetado")


# ============================================
# CLASSE HELPER PARA CRIPTOGRAFIA
# ============================================

class CryptoHelper:
    """Helper para operações criptográficas"""
    
    @staticmethod
    def hash_password(password):
        """Alias para generate_password_hash"""
        return generate_password_hash(password)
    
    @staticmethod
    def verify_password(stored_hash, password):
        """Alias para check_password_hash"""
        return check_password_hash(stored_hash, password)
    
    @staticmethod
    def generate_salt(length=16):
        """Gera salt aleatório"""
        return secrets.token_hex(length)
    
    @staticmethod
    def hash_data(data, algorithm='sha256'):
        """
        Gera hash de dados.
        
        Args:
            data (str): Dados para hash
            algorithm (str): Algoritmo (sha256, sha512, md5)
        
        Returns:
            str: Hash hexadecimal
        """
        if isinstance(data, str):
            data = data.encode('utf-8')
        
        if algorithm == 'sha256':
            return hashlib.sha256(data).hexdigest()
        elif algorithm == 'sha512':
            return hashlib.sha512(data).hexdigest()
        elif algorithm == 'md5':
            return hashlib.md5(data).hexdigest()
        else:
            raise ValueError(f"Algoritmo não suportado: {algorithm}")
    
    @staticmethod
    def compare_digest(a, b):
        """Compara strings de forma segura (evita timing attacks)"""
        return hmac.compare_digest(str(a), str(b))


# ============================================
# EXPORTAR PARA USO FÁCIL
# ============================================

# Para manter compatibilidade com código existente
crypto = CryptoHelper()

# Funções disponíveis para import
__all__ = [
    'db',
    'jwt',
    'init_db',
    'create_tables',
    'drop_tables',
    'reset_database',
    'generate_password_hash',
    'check_password_hash',
    'generate_token',
    'generate_secure_filename',
    'crypto',
    'CryptoHelper'
]


# ============================================
# EXEMPLO DE USO
# ============================================
"""
# No app.py:
from database import db, jwt, init_db, create_tables

app = Flask(__name__)
init_db(app)
create_tables(app)

# No models.py (Usuario):
from database import generate_password_hash, check_password_hash

class Usuario(db.Model):
    def set_senha(self, senha):
        self.senha_hash = generate_password_hash(senha)
    
    def verificar_senha(self, senha):
        return check_password_hash(self.senha_hash, senha)

# Ou usando CryptoHelper:
from database import crypto

senha_hash = crypto.hash_password('minha_senha')
is_valid = crypto.verify_password(senha_hash, 'minha_senha')
"""