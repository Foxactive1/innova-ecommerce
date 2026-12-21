# seed_data.py
import sys
import os

# Garante que o diretório atual esteja no path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app import create_app
from app.extensions import db
from app.models.usuario import Usuario
from app.models.categoria import Categoria
from app.models.produto import Produto
from app.models.configuracao_sistema import ConfiguracaoSistema

app = create_app()

with app.app_context():
    # 1. Cria usuário administrador (se não existir)
    admin_email = 'admin@innovaecom.com'
    if not Usuario.query.filter_by(email=admin_email).first():
        admin = Usuario(
            nome='Administrador',
            email=admin_email,
            admin=True,
            email_verificado=True,
            ativo=True
        )
        admin.set_senha('Admin@123')
        db.session.add(admin)
        print("✅ Administrador criado: admin@innovaecom.com / Admin@123")

    # 2. Cria categorias padrão
    categorias = [
        {'nome': 'Eletrônicos', 'slug': 'eletronicos', 'descricao': 'Produtos eletrônicos e tecnologia', 'ordem': 1},
        {'nome': 'Moda', 'slug': 'moda', 'descricao': 'Roupas e acessórios', 'ordem': 2},
        {'nome': 'Casa', 'slug': 'casa', 'descricao': 'Casa e decoração', 'ordem': 3},
        {'nome': 'Esportes', 'slug': 'esportes', 'descricao': 'Artigos esportivos', 'ordem': 4},
        {'nome': 'Livros', 'slug': 'livros', 'descricao': 'Livros e materiais educativos', 'ordem': 5},
        {'nome': 'Beleza', 'slug': 'beleza', 'descricao': 'Produtos de beleza e cuidados pessoais', 'ordem': 6},
    ]

    for cat in categorias:
        if not Categoria.query.filter_by(slug=cat['slug']).first():
            categoria = Categoria(
                nome=cat['nome'],
                slug=cat['slug'],
                descricao=cat['descricao'],
                ordem=cat['ordem'],
                ativa=True
            )
            db.session.add(categoria)
            print(f"✅ Categoria criada: {cat['nome']}")

    # 3. Cria produtos de exemplo (opcional)
    # Busca a categoria "Eletrônicos" para associar
    cat_eletronicos = Categoria.query.filter_by(slug='eletronicos').first()
    if cat_eletronicos:
        produtos = [
            {
                'nome': 'Smartphone Galaxy S24',
                'sku': 'SAMSUNG-S24-001',
                'preco': 4999.90,
                'estoque': 20,
                'descricao_curta': 'Smartphone top de linha com câmera de 200MP'
            },
            {
                'nome': 'Notebook Dell Inspiron',
                'sku': 'DELL-INSP-001',
                'preco': 3499.90,
                'estoque': 15,
                'descricao_curta': 'Notebook com Intel Core i7 e 16GB RAM'
            }
        ]
        for p in produtos:
            if not Produto.query.filter_by(sku=p['sku']).first():
                produto = Produto(
                    nome=p['nome'],
                    sku=p['sku'],
                    preco=p['preco'],
                    estoque=p['estoque'],
                    descricao_curta=p['descricao_curta'],
                    categoria_id=cat_eletronicos.id,
                    ativo=True,
                    destaque=True
                )
                db.session.add(produto)
                print(f"✅ Produto criado: {p['nome']}")

    # 4. Configurações padrão do sistema
    configs = [
        ('frete.valor_fixo', '15.00', 'float', 'Valor fixo do frete'),
        ('frete.gratis_acima_de', '200.00', 'float', 'Valor mínimo para frete grátis'),
        ('site.nome', 'InNovaEcom', 'string', 'Nome do site'),
        ('estoque.ativo', 'true', 'boolean', 'Controle de estoque ativo'),
    ]
    for chave, valor, tipo, descricao in configs:
        if not ConfiguracaoSistema.query.filter_by(chave=chave).first():
            cfg = ConfiguracaoSistema(
                chave=chave,
                valor=valor,
                tipo=tipo,
                descricao=descricao
            )
            db.session.add(cfg)
            print(f"✅ Configuração criada: {chave}")

    # Commit final
    db.session.commit()
    print("\n🎉 Dados de exemplo inseridos com sucesso!")