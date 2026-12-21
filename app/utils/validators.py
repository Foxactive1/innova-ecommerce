# app/utils/validators.py
import re

def validate_email(email):
    """Valida formato de email."""
    if not email:
        return False
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email.strip()) is not None

def validate_password_strength(password):
    """Valida força da senha."""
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
    return True, "Senha válida"

def validate_cpf(cpf):
    """Valida CPF brasileiro."""
    if not cpf:
        return False
    cpf = re.sub(r'\D', '', str(cpf))
    if len(cpf) != 11:
        return False
    # Verificar dígitos repetidos
    if cpf == cpf[0] * 11:
        return False
    # Validar primeiro dígito
    soma = sum(int(cpf[i]) * (10 - i) for i in range(9))
    digito1 = 0 if soma % 11 < 2 else 11 - (soma % 11)
    if int(cpf[9]) != digito1:
        return False
    # Validar segundo dígito
    soma = sum(int(cpf[i]) * (11 - i) for i in range(10))
    digito2 = 0 if soma % 11 < 2 else 11 - (soma % 11)
    if int(cpf[10]) != digito2:
        return False
    return True

def validate_cep(cep):
    """Valida formato de CEP brasileiro."""
    if not cep:
        return False
    cep = re.sub(r'\D', '', str(cep))
    return len(cep) == 8

def validate_phone(phone):
    """Valida telefone brasileiro."""
    if not phone:
        return False
    phone = re.sub(r'\D', '', str(phone))
    return len(phone) in (10, 11)