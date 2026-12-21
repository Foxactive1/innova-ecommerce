# reset_and_init.py
import os
import sys

# Remover banco de dados antigo
db_files = ['instance/innovaecom.db', 'innovaecom.db']
for db_file in db_files:
    if os.path.exists(db_file):
        os.remove(db_file)
        print(f"🗑️ Removido: {db_file}")

# Importar e inicializar
from app import create_app
app = create_app()

with app.app_context():
    from database import db
    db.create_all()
    print("✅ Banco de dados criado")
    
    # Adicionar alguns dados
    from models import Categoria, Produto
    
    # Categoria simples
    cat = Categoria(nome="Teste", slug="teste", ativa=True)
    db.session.add(cat)
    
    # Produto simples
    prod = Produto(
        nome="Produto Teste",
        sku="TEST001",
        preco=99.90,
        estoque=10,
        categoria_id=1,
        ativo=True
    )
    db.session.add(prod)
    
    db.session.commit()
    print("✅ Dados de teste adicionados")

print("🎉 Pronto! Agora inicie o servidor: python app.py")