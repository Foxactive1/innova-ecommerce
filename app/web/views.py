# app/web/views.py
from flask import render_template, redirect, url_for
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.web import web_bp
from app.models.usuario import Usuario

@web_bp.route('/')
def index():
    return render_template('index.html')

@web_bp.route('/login')
def login_page():
    return render_template('auth/login.html')

@web_bp.route('/cadastro')
def register_page():
    return render_template('auth/register.html')

@web_bp.route('/produtos')
def products_page():
    return render_template('products/list.html')

@web_bp.route('/produtos/<int:product_id>')
def product_detail_page(product_id):
    from app.services.produto_service import ProdutoService
    produto = ProdutoService.obter_por_id(product_id)
    if not produto:
        flash('Produto não encontrado.', 'danger')
        return redirect(url_for('web.products_page'))
    return render_template('products/detail.html', produto=produto)
@web_bp.route('/carrinho')
def cart_page():
    return render_template('cart/index.html')

@web_bp.route('/checkout')
def checkout_page():
    return render_template('checkout.html')

@web_bp.route('/pedido/sucesso')
def checkout_sucesso():
    return render_template('checkout_sucesso.html')

@web_bp.route('/pedido/erro')
def checkout_erro():
    return render_template('checkout_erro.html')

@web_bp.route('/minha-conta')
@jwt_required(optional=True)
def minha_conta():
    user_id = get_jwt_identity()
    if not user_id:
        return redirect(url_for('web.login_page'))
    return render_template('account/dashboard.html')

@web_bp.route('/meus-pedidos')
@jwt_required()
def meus_pedidos():
    return render_template('account/pedidos.html')

@web_bp.route('/enderecos')
@jwt_required()
def enderecos():
    return render_template('account/enderecos.html')

@web_bp.route('/sobre')
def sobre():
    return render_template('static/sobre.html')

@web_bp.route('/contato')
def contato():
    return render_template('static/contato.html')

@web_bp.route('/faq')
def faq():
    return render_template('static/faq.html')

@web_bp.route('/politica-privacidade')
def politica():
    return render_template('static/politica.html')

@web_bp.route('/termos')
def termos():
    return render_template('static/termos.html')

@web_bp.route('/logout')
def logout():
    # O logout real é feito no cliente removendo o token
    return redirect(url_for('web.index'))