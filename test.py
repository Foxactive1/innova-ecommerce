import sys
print("Python version:", sys.version)

try:
    from flask import Flask
    print("✅ Flask instalado")
except ImportError:
    print("❌ Flask NÃO instalado")

try:
    from werkzeug.security import generate_password_hash
    print("✅ Werkzeug.security funcionando")
except ImportError as e:
    print(f"❌ Erro com Werkzeug: {e}")

try:
    import jwt
    print("✅ PyJWT instalado")
except ImportError:
    print("❌ PyJWT NÃO instalado")