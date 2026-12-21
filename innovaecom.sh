# 1. Clone o repositório (se aplicável)

# 2. Criar ambiente virtual
python -m venv venv

# 3. Ativar ambiente virtual
# Linux/Mac:
source venv/bin/activate
# Windows:
venv\Scripts\activate

# 4. Instalar dependências
pip install -r requirements.txt

# 5. Criar arquivo .env
cp .env.example .env
# Edite o .env com suas configurações

# 6. Inicializar banco de dados
python app.py init-db

# 7. Criar usuário administrador
python app.py create-admin
# Siga as instruções no terminal

# 8. Popular banco com dados de exemplo
python app.py seed-db