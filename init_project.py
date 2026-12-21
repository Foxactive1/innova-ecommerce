# init_project.py
import sys

def main():
    """Script de inicialização do projeto"""
    print("🚀 Inicializando InNovaEcom...")
    
    # 1. Criar tabelas
    print("\n1. Criando tabelas do banco de dados...")
    try:
        from app import create_app
        app = create_app()
        
        with app.app_context():
            from database import db
            db.create_all()
            print("✅ Tabelas criadas com sucesso!")
    except Exception as e:
        print(f"❌ Erro ao criar tabelas: {e}")
        sys.exit(1)
    
    # 2. Criar dados de teste
    print("\n2. Criando dados de teste...")
    try:
        with app.app_context():
            from database import db
            from models import Categoria, Produto, Usuario
            
            # Categorias
            if Categoria.query.count() == 0:
                categorias = [
                    Categoria(nome="Eletrônicos", slug="eletronicos", ativa=True),
                    Categoria(nome="Roupas", slug="roupas", ativa=True),
                    Categoria(nome="Livros", slug="livros", ativa=True),
                    Categoria(nome="Esportes", slug="esportes", ativa=True),
                    Categoria(nome="Casa", slug="casa", ativa=True),
                    Categoria(nome="Beleza", slug="beleza", ativa=True),
                    Categoria(nome="Alimentos", slug="alimentos", ativa=True),
                    Categoria(nome="Brinquedos", slug="brinquedos", ativa=True),
                ]
                for cat in categorias:
                    db.session.add(cat)
                print("✅ 8 categorias criadas")
            
            # Produtos
            if Produto.query.count() == 0:
                produtos = [
                    Produto(nome="Smartphone", sku="SMART01", preco=1999.99, estoque=20, categoria_id=1, ativo=True),
                    Produto(nome="Notebook", sku="NOTE01", preco=3499.99, estoque=15, categoria_id=1, ativo=True),
                    Produto(nome="Camiseta", sku="TSHIRT01", preco=49.90, estoque=100, categoria_id=2, ativo=True),
                    Produto(nome="Calça Jeans", sku="JEANS01", preco=129.90, estoque=50, categoria_id=2, ativo=True),
                    Produto(nome="Livro Python", sku="PYTHON01", preco=79.90, estoque=30, categoria_id=3, ativo=True),
                    Produto(nome="Bola Futebol", sku="BALL01", preco=89.90, estoque=40, categoria_id=4, ativo=True),
                    Produto(nome="Sofá", sku="SOFA01", preco=1299.90, estoque=10, categoria_id=5, ativo=True),
                    Produto(nome="Shampoo", sku="SHAMP01", preco=29.90, estoque=200, categoria_id=6, ativo=True),
                ]
                for prod in produtos:
                    db.session.add(prod)
                print("✅ 8 produtos criados")
            
            # Usuário admin
            if Usuario.query.filter_by(email="admin@innova.com").first() is None:
                admin = Usuario(
                    nome="Admin",
                    email="admin@innova.com",
                    admin=True,
                    ativo=True,
                    email_verificado=True
                )
                admin.definir_senha("Admin123!")
                db.session.add(admin)
                print("✅ Usuário admin criado (admin@innova.com / Admin123!)")
            
            db.session.commit()
            print("✅ Dados de teste criados com sucesso!")
            
    except Exception as e:
        print(f"❌ Erro ao criar dados: {e}")
        sys.exit(1)
    
    print("\n🎉 Inicialização concluída com sucesso!")
    print("\n📋 Dados disponíveis:")
    print("- Categorias: acesse /api/categorias")
    print("- Produtos: acesse /api/produtos")
    print("- Admin: email: admin@innova.com | senha: Admin123!")
    print("\n🌐 Inicie o servidor com: python app.py")

if __name__ == "__main__":
    main()