# utils.py - Utilitários do InNovaEcom
import os
import logging
from logging.handlers import RotatingFileHandler
from functools import wraps
from datetime import datetime
import re
from flask import request, jsonify, current_app
import json
import hashlib


def setup_logging(app):
    """Configura sistema de logging robusto"""
    if not os.path.exists('logs'):
        os.makedirs('logs')
    
    # Configurar file handler
    file_handler = RotatingFileHandler(
        f"logs/{app.config.get('LOG_FILE', 'innovaecom.log')}",
        maxBytes=10240000,  # 10MB
        backupCount=10
    )
    
    file_handler.setFormatter(logging.Formatter(
        '%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
    ))
    
    log_level = app.config.get('LOG_LEVEL', 'INFO').upper()
    file_handler.setLevel(log_level)
    app.logger.addHandler(file_handler)
    app.logger.setLevel(log_level)
    
    app.logger.info('InNovaEcom iniciado')


def create_directories(app):
    """Cria diretórios necessários para a aplicação"""
    directories = [
        app.config.get('UPLOAD_FOLDER', 'static/uploads'),
        'logs',
        'static/uploads/products',
        'static/uploads/users',
        'static/uploads/categories',
        'static/uploads/temp'
    ]
    
    for directory in directories:
        if not os.path.exists(directory):
            try:
                os.makedirs(directory)
                app.logger.info(f'Diretório criado: {directory}')
            except Exception as e:
                app.logger.error(f'Erro ao criar diretório {directory}: {e}')


def validate_email(email):
    """Valida formato de email"""
    if not email:
        return False
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email.strip()) is not None


def validate_password(password):
    """Valida força da senha com requisitos de segurança"""
    if not password:
        return False, "Senha é obrigatória"
    
    if len(password) < 8:
        return False, "Senha deve ter pelo menos 8 caracteres"
    
    if not re.search(r'[A-Z]', password):
        return False, "Senha deve conter pelo menos uma letra maiúscula"
    
    if not re.search(r'[a-z]', password):
        return False, "Senha deve conter pelo menos uma letra minúscula"
    
    if not re.search(r'\d', password):
        return False, "Senha deve conter pelo menos um número"
    
    if not re.search(r'[!@#$%^&*(),.?":{}|<>_\-+=\[\]\\;/]', password):
        return False, "Senha deve conter pelo menos um caractere especial"
    
    return True, "Senha válida"


def format_currency(value):
    """Formata valor monetário para padrão brasileiro"""
    try:
        return f"R$ {float(value):.2f}".replace('.', ',')
    except (ValueError, TypeError):
        return "R$ 0,00"


def generate_slug(text):
    """Gera slug amigável para URLs"""
    if not text:
        return ""
    
    # Normalizar texto
    text = text.lower().strip()
    
    # Remover acentos
    replacements = {
        'á': 'a', 'à': 'a', 'ã': 'a', 'â': 'a', 'ä': 'a',
        'é': 'e', 'è': 'e', 'ê': 'e', 'ë': 'e',
        'í': 'i', 'ì': 'i', 'î': 'i', 'ï': 'i',
        'ó': 'o', 'ò': 'o', 'õ': 'o', 'ô': 'o', 'ö': 'o',
        'ú': 'u', 'ù': 'u', 'û': 'u', 'ü': 'u',
        'ç': 'c', 'ñ': 'n'
    }
    
    for old, new in replacements.items():
        text = text.replace(old, new)
    
    # Remover caracteres especiais
    text = re.sub(r'[^\w\s-]', '', text)
    text = re.sub(r'[-\s]+', '-', text)
    
    return text


def paginate_query(query, page, per_page):
    """Paginação de consultas SQLAlchemy"""
    try:
        items = query.paginate(
            page=page,
            per_page=per_page,
            error_out=False
        )
        
        return {
            'items': items.items,
            'total': items.total,
            'page': items.page,
            'per_page': items.per_page,
            'pages': items.pages,
            'has_next': items.has_next,
            'has_prev': items.has_prev,
            'next_num': items.next_num,
            'prev_num': items.prev_num
        }
    except Exception as e:
        current_app.logger.error(f'Erro na paginação: {e}')
        return {
            'items': [],
            'total': 0,
            'page': 1,
            'per_page': per_page,
            'pages': 0,
            'has_next': False,
            'has_prev': False
        }


def api_response(success=True, message="", data=None, status_code=200):
    """Resposta padronizada da API"""
    response = {
        'success': success,
        'message': message,
        'data': data if data is not None else {},
        'timestamp': datetime.utcnow().isoformat()
    }
    return jsonify(response), status_code


def cache_key():
    """Gera chave única de cache baseada na requisição"""
    key_parts = [
        request.path,
        request.method,
        json.dumps(dict(request.args), sort_keys=True),
        json.dumps(request.get_json(silent=True) or {}, sort_keys=True)
    ]
    key_string = ':'.join(key_parts)
    return hashlib.md5(key_string.encode()).hexdigest()


def admin_required(f):
    """Decorator para rotas que requerem permissão de admin"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity
        from models import Usuario
        
        try:
            verify_jwt_in_request()
            user_id = get_jwt_identity()
            user = Usuario.query.get(user_id)
            
            if not user or not user.admin:
                return api_response(
                    success=False,
                    message="Acesso negado. Permissão de administrador necessária.",
                    status_code=403
                )
            
            return f(*args, **kwargs)
        except Exception as e:
            return api_response(
                success=False,
                message="Erro de autenticação",
                status_code=401
            )
    
    return decorated_function


def handle_file_upload(file, folder='products', allowed_extensions=None):
    """Processa upload de arquivos com validações"""
    if not file or not file.filename:
        return None
    
    if allowed_extensions is None:
        allowed_extensions = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
    
    # Verificar extensão
    filename = file.filename
    if '.' not in filename:
        return None
    
    ext = filename.rsplit('.', 1)[1].lower()
    if ext not in allowed_extensions:
        return None
    
    # Gerar nome único
    timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
    name_hash = hashlib.md5(filename.encode()).hexdigest()[:8]
    unique_filename = f"{timestamp}_{name_hash}.{ext}"
    
    # Criar diretório se não existir
    upload_dir = os.path.join('static/uploads', folder)
    if not os.path.exists(upload_dir):
        os.makedirs(upload_dir)
    
    # Salvar arquivo
    upload_path = os.path.join(upload_dir, unique_filename)
    
    try:
        file.save(upload_path)
        return f"/static/uploads/{folder}/{unique_filename}"
    except Exception as e:
        current_app.logger.error(f'Erro ao salvar arquivo: {e}')
        return None


def calculate_shipping(zip_code, total_weight=0, total_value=0):
    """Calcula frete baseado em CEP e valor"""
    # Frete grátis acima de R$ 200
    free_shipping_min = current_app.config.get('FREE_SHIPPING_MINIMUM', 200)
    
    if total_value >= free_shipping_min:
        return 0.00
    
    # Valor fixo básico
    base_shipping = current_app.config.get('DEFAULT_SHIPPING_COST', 15.00)
    
    # Adicionar custo por peso (opcional)
    if total_weight > 5:  # kg
        weight_cost = (total_weight - 5) * 2.00
        return base_shipping + weight_cost
    
    return base_shipping


def generate_order_number():
    """Gera número único para pedido"""
    timestamp = datetime.utcnow().strftime('%Y%m%d%H%M%S')
    random_part = hashlib.md5(timestamp.encode()).hexdigest()[:8].upper()
    return f"PED-{timestamp}-{random_part}"


def sanitize_html(text):
    """Remove tags HTML potencialmente perigosas"""
    if not text:
        return text
    
    # Remover scripts e tags perigosas
    dangerous_patterns = [
        r'<script[^>]*>.*?</script>',
        r'<iframe[^>]*>.*?</iframe>',
        r'javascript:',
        r'on\w+\s*=',
    ]
    
    clean_text = text
    for pattern in dangerous_patterns:
        clean_text = re.sub(pattern, '', clean_text, flags=re.IGNORECASE | re.DOTALL)
    
    return clean_text


def validate_cpf(cpf):
    """Valida CPF brasileiro"""
    if not cpf:
        return False
    
    cpf = re.sub(r'\D', '', str(cpf))
    
    if len(cpf) != 11:
        return False
    
    # Verificar dígitos repetidos
    if cpf == cpf[0] * 11:
        return False
    
    # Validar primeiro dígito verificador
    soma = sum(int(cpf[i]) * (10 - i) for i in range(9))
    resto = soma % 11
    digito1 = 0 if resto < 2 else 11 - resto
    
    if int(cpf[9]) != digito1:
        return False
    
    # Validar segundo dígito verificador
    soma = sum(int(cpf[i]) * (11 - i) for i in range(10))
    resto = soma % 11
    digito2 = 0 if resto < 2 else 11 - resto
    
    if int(cpf[10]) != digito2:
        return False
    
    return True


def format_cpf(cpf):
    """Formata CPF para exibição"""
    cpf = re.sub(r'\D', '', str(cpf))
    if len(cpf) == 11:
        return f"{cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]}"
    return cpf


def format_phone(phone):
    """Formata número de telefone brasileiro"""
    if not phone:
        return ""
    
    phone = re.sub(r'\D', '', str(phone))
    
    if len(phone) == 11:
        return f"({phone[:2]}) {phone[2:7]}-{phone[7:]}"
    elif len(phone) == 10:
        return f"({phone[:2]}) {phone[2:6]}-{phone[6:]}"
    
    return phone


def validate_cep(cep):
    """Valida formato de CEP brasileiro"""
    if not cep:
        return False
    
    cep = re.sub(r'\D', '', str(cep))
    return len(cep) == 8


def format_cep(cep):
    """Formata CEP para exibição"""
    cep = re.sub(r'\D', '', str(cep))
    if len(cep) == 8:
        return f"{cep[:5]}-{cep[5:]}"
    return cep


class CacheManager:
    """Gerenciador de cache com fallback seguro"""
    
    @staticmethod
    def get(key):
        """Obtém valor do cache"""
        try:
            cache = current_app.extensions.get('cache')
            if cache:
                return cache.get(key)
        except Exception as e:
            current_app.logger.warning(f'Erro ao obter cache: {e}')
        return None
    
    @staticmethod
    def set(key, value, timeout=300):
        """Define valor no cache"""
        try:
            cache = current_app.extensions.get('cache')
            if cache:
                cache.set(key, value, timeout=timeout)
        except Exception as e:
            current_app.logger.warning(f'Erro ao definir cache: {e}')
    
    @staticmethod
    def delete(key):
        """Remove valor do cache"""
        try:
            cache = current_app.extensions.get('cache')
            if cache:
                cache.delete(key)
        except Exception as e:
            current_app.logger.warning(f'Erro ao deletar cache: {e}')
    
    @staticmethod
    def clear():
        """Limpa todo o cache"""
        try:
            cache = current_app.extensions.get('cache')
            if cache:
                cache.clear()
                current_app.logger.info('Cache limpo com sucesso')
        except Exception as e:
            current_app.logger.error(f'Erro ao limpar cache: {e}')


def allowed_file(filename, allowed_extensions=None):
    """Verifica se arquivo tem extensão permitida"""
    if allowed_extensions is None:
        allowed_extensions = {'png', 'jpg', 'jpeg', 'gif', 'webp', 'pdf'}
    
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in allowed_extensions


def get_client_ip():
    """Obtém IP real do cliente considerando proxies"""
    if request.headers.get('X-Forwarded-For'):
        return request.headers.get('X-Forwarded-For').split(',')[0].strip()
    elif request.headers.get('X-Real-IP'):
        return request.headers.get('X-Real-IP')
    return request.remote_addr


def truncate_text(text, length=100, suffix='...'):
    """Trunca texto para um tamanho máximo"""
    if not text or len(text) <= length:
        return text
    return text[:length].rsplit(' ', 1)[0] + suffix


def list_available_routes(app):
    """Lista todas as rotas disponíveis na aplicação Flask"""
    routes = []
    for rule in app.url_map.iter_rules():
        routes.append({
            'endpoint': rule.endpoint,
            'methods': list(rule.methods - {'OPTIONS', 'HEAD'}),
            'path': str(rule)
        })
    
    # Ordenar por path
    routes.sort(key=lambda x: x['path'])
    
    print("\n" + "="*80)
    print("ROTAS DISPONÍVEIS")
    print("="*80)
    
    for route in routes:
        methods = ', '.join(sorted(route['methods']))
        print(f"{route['path']:50} [{methods:20}] -> {route['endpoint']}")
    
    print("="*80)
    print(f"Total de rotas: {len(routes)}")
    print("="*80)
    
    return routes


def list_registered_blueprints(app):
    """Lista todos os blueprints registrados na aplicação"""
    blueprints = list(app.blueprints.items())
    
    print("\n" + "="*80)
    print("BLUEPRINTS REGISTRADOS")
    print("="*80)
    
    for name, blueprint in blueprints:
        print(f"Blueprint: {name}")
        print(f"  - URL Prefix: {blueprint.url_prefix}")
        print(f"  - Static Folder: {blueprint.static_folder}")
        print(f"  - Template Folder: {blueprint.template_folder}")
        print(f"  - Arquivo: {blueprint.root_path}")
        print("-" * 40)
    
    print("="*80)
    print(f"Total de blueprints: {len(blueprints)}")
    print("="*80)
    
    return blueprints