from datetime import datetime, timedelta
import json

from app import app  # app já inicializado
from database import db  # db já ligado ao app
from models import (Usuario, Categoria, Produto, ImagemProduto, Cupom, ConfiguracaoSistema)

#==============================================================
# CONFIGURAÇÕES DO SISTEMA
#==============================================================

def seed_configuracoes():
    print("📋 Criando configurações do sistema...")

    configuracoes = [
        {'chave': 'sistema.nome', 'valor': 'InNovaEcom', 'tipo': 'string'},
        {'chave': 'sistema.email_contato', 'valor': 'innovaideia2023@gmail.com', 'tipo': 'string'},
        {'chave': 'frete.valor_fixo', 'valor': '15.00', 'tipo': 'float'},
        {'chave': 'frete.gratis_acima_de', 'valor': '200.00', 'tipo': 'float'},
        {'chave': 'pagamento.metodos', 'valor': '["cartao","boleto","pix"]', 'tipo': 'json'},
        {'chave': 'estoque.ativo', 'valor': 'true', 'tipo': 'boolean'},
    ]

    count = 0
    for cfg in configuracoes:
        if not ConfiguracaoSistema.query.filter_by(chave=cfg['chave']).first():
            db.session.add(ConfiguracaoSistema(**cfg))
            count += 1

    db.session.commit()
    print(f"✅ {count} configurações criadas")

#==============================================================
# USUÁRIOS
#==============================================================

def seed_usuarios():
    print("👥 Criando usuários...")

    usuarios = [
        {
            'nome': 'Dione Castro Alves',
            'email': 'innovaideia2023@gmail.com',
            'senha': 'Admin@2024',
            'admin': True,
            'email_verificado': True
        },
        {
            'nome': 'Usuário Teste',
            'email': 'usuario@teste.com',
            'senha': 'Usuario@123',
            'admin': False,
            'email_verificado': True
        }
    ]

    count = 0
    for u in usuarios:
        if not Usuario.query.filter_by(email=u['email']).first():
            user = Usuario(
                nome=u['nome'],
                email=u['email'],
                admin=u['admin'],
                email_verificado=u['email_verificado'],
            )
            user.set_senha(u['senha'])
            db.session.add(user)
            count += 1

    db.session.commit()
    print(f"✅ {count} usuários criados")

#==============================================================
# CATEGORIAS
#==============================================================

def seed_categorias():
    print("📦 Criando categorias...")

    categorias = [
        {'nome': 'Eletrônicos', 'descricao': 'Tecnologia e gadgets'},
        {'nome': 'Moda', 'descricao': 'Roupas e acessórios'},
        {'nome': 'Casa', 'descricao': 'Casa e decoração'},
    ]

    count = 0
    for c in categorias:
        if not Categoria.query.filter_by(nome=c['nome']).first():
            db.session.add(Categoria(**c))
            count += 1

    db.session.commit()
    print(f"✅ {count} categorias criadas")

#==============================================================
# PRODUTOS
#==============================================================

def seed_produtos():
    print("🛍️ Criando produtos...")

    categoria = Categoria.query.first()
    if not categoria:
        print("⚠️ Nenhuma categoria encontrada")
        return

    produtos = [
        {
            'nome': 'Produto Exemplo',
            'descricao_curta': 'Produto de teste',
            'descricao': 'Descrição completa do produto',
            'preco': 199.90,
            'estoque': 20,
            'categoria_id': categoria.id,
            'sku': 'PROD001',
            'ativo': True
        }
    ]

    count = 0
    for p in produtos:
        if not Produto.query.filter_by(sku=p['sku']).first():
            produto = Produto(**p)
            db.session.add(produto)
            db.session.flush()

            img = ImagemProduto(
                produto_id=produto.id,
                url='https://picsum.photos/600/400',
                principal=True
            )
            db.session.add(img)
            count += 1

    db.session.commit()
    print(f"✅ {count} produtos criados")

#==============================================================
# CUPONS
#==============================================================

def seed_cupons():
    print("🎟️ Criando cupons...")

    cupons = [
        {
            'codigo': 'BEMVINDO',
            'descricao': '10% OFF',
            'tipo': 'percentual',
            'valor': 10,
            'valor_minimo': 100,
            'data_inicio': datetime.utcnow(),
            'data_fim': datetime.utcnow() + timedelta(days=365),
            'ativo': True
        }
    ]

    count = 0
    for c in cupons:
        if not Cupom.query.filter_by(codigo=c['codigo']).first():
            db.session.add(Cupom(**c))
            count += 1

    db.session.commit()
    print(f"✅ {count} cupons criados")

#==============================================================
# EXECUÇÃO
#==============================================================

def seed_database():
    print("\n🌱 INICIANDO SEED DO BANCO\n")
    
    seed_configuracoes()
    seed_usuarios()
    seed_categorias()
    seed_produtos()
    seed_cupons()
    
    print("\n✅ SEED FINALIZADO COM SUCESSO!\n")

if __name__ == '__main__':
    with app.app_context():
        seed_database()