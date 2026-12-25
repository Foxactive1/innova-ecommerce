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
def somente_digitos(valor):
    return re.sub(r'\D', '', str(valor or ''))


def validate_cnpj(cnpj):
    """Valida CNPJ brasileiro (dígitos verificadores)."""
    cnpj = somente_digitos(cnpj)
    if len(cnpj) != 14 or cnpj == cnpj[0] * 14:
        return False
    for posicao, pesos in ((12, [5,4,3,2,9,8,7,6,5,4,3,2]),
                           (13, [6,5,4,3,2,9,8,7,6,5,4,3,2])):
        soma = sum(int(cnpj[i]) * pesos[i] for i in range(posicao))
        resto = soma % 11
        digito = 0 if resto < 2 else 11 - resto
        if int(cnpj[posicao]) != digito:
            return False
    return True


def validate_documento(documento):
    """CPF (11) ou CNPJ (14) com dígitos verificadores válidos."""
    digitos = somente_digitos(documento)
    if len(digitos) == 11:
        return validate_cpf(digitos)
    if len(digitos) == 14:
        return validate_cnpj(digitos)
    return False
