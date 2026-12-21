# app/utils/formatters.py
import re
import unicodedata

def format_currency(value):
    """Formata valor para moeda brasileira."""
    try:
        return f"R$ {float(value):,.2f}".replace(',', 'X').replace('.', ',').replace('X', '.')
    except (ValueError, TypeError):
        return "R$ 0,00"

def format_cpf(cpf):
    """Formata CPF para exibição."""
    cpf = re.sub(r'\D', '', str(cpf))
    if len(cpf) == 11:
        return f"{cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]}"
    return cpf

def format_phone(phone):
    """Formata telefone para exibição."""
    phone = re.sub(r'\D', '', str(phone))
    if len(phone) == 11:
        return f"({phone[:2]}) {phone[2:7]}-{phone[7:]}"
    elif len(phone) == 10:
        return f"({phone[:2]}) {phone[2:6]}-{phone[6:]}"
    return phone

def format_cep(cep):
    """Formata CEP para exibição."""
    cep = re.sub(r'\D', '', str(cep))
    if len(cep) == 8:
        return f"{cep[:5]}-{cep[5:]}"
    return cep

def generate_slug(text):
    """Gera slug amigável para URLs."""
    if not text:
        return ""
    # Normalizar texto (remover acentos)
    text = unicodedata.normalize('NFKD', text.lower()).encode('ASCII', 'ignore').decode('utf-8')
    # Remover caracteres especiais
    text = re.sub(r'[^\w\s-]', '', text)
    # Substituir espaços e hífens múltiplos por um único hífen
    text = re.sub(r'[-\s]+', '-', text).strip('-')
    return text

def truncate_text(text, length=100, suffix='...'):
    """Trunca texto para um tamanho máximo."""
    if not text or len(text) <= length:
        return text
    return text[:length].rsplit(' ', 1)[0] + suffix