# app/utils/security.py
import secrets
import hashlib
import hmac
from werkzeug.security import generate_password_hash, check_password_hash

def hash_password(password):
    """Gera hash seguro da senha usando pbkdf2:sha256."""
    return generate_password_hash(password, method='pbkdf2:sha256', salt_length=8)

def verify_password(stored_hash, password):
    """Verifica se a senha corresponde ao hash armazenado."""
    return check_password_hash(stored_hash, password)

def generate_token(length=32):
    """Gera token aleatório seguro (hexadecimal)."""
    return secrets.token_hex(length)

def constant_time_compare(val1, val2):
    """Comparação segura contra timing attacks."""
    return hmac.compare_digest(str(val1), str(val2))

def hash_data(data, algorithm='sha256'):
    """Gera hash de dados arbitrários."""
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