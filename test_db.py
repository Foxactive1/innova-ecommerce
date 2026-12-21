# test_db.py
from app import create_app

app = create_app()

with app.app_context():
    from database import db
    from models import Categoria
    
    # Criar categorias de teste
    cat1 = Categoria(nome="Eletrônicos", descricao="Produtos eletrônicos", ativa=True)
    cat2 = Categoria(nome="Roupas", descricao="Vestuário", ativa=True)
    
    db.session.add(cat1)
    db.session.add(cat2)
    db.session.commit()
    
    print("Categorias criadas!")
    
    # Listar categorias
    categorias = Categoria.query.all()
    for cat in categorias:
        print(f"{cat.id}: {cat.nome}")