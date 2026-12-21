# app/web/views.py
"""Rotas de páginas públicas e áreas da conta."""

from flask import flash, redirect, render_template, url_for

from app.web import web_bp


@web_bp.route("/")
def index():
    return render_template("index.html")


@web_bp.route("/login")
def login_page():
    return render_template("auth/login.html")


@web_bp.route("/cadastro")
def register_page():
    return render_template("auth/register.html")


@web_bp.route("/produtos")
def products_page():
    return render_template("products/list.html")


@web_bp.route("/produtos/<int:product_id>")
def product_detail_page(product_id):
    from app.services.produto_service import ProdutoService

    produto = ProdutoService.obter_por_id(product_id)
    if not produto:
        flash("Produto não encontrado.", "warning")
        return redirect(url_for("web.products_page"))
    return render_template("products/detail.html", produto=produto)


@web_bp.route("/carrinho")
def cart_page():
    return render_template("cart/index.html")


@web_bp.route("/checkout")
def checkout_page():
    # O checkout Stripe anterior chamava endpoints inexistentes e usava
    # carrinho/localStorage incompatível com o backend. Não simular pagamento.
    return render_template("checkout_unavailable.html"), 503


@web_bp.route("/minha-conta")
def minha_conta():
    # A autenticação da área de conta é validada pelas APIs com Bearer token.
    # A navegação do browser não envia automaticamente o token do localStorage.
    return render_template("account/dashboard.html")


@web_bp.route("/meus-pedidos")
def meus_pedidos():
    return render_template("account/pedidos.html")


@web_bp.route("/enderecos")
def enderecos():
    return render_template("account/enderecos.html")


@web_bp.route("/sobre")
def sobre():
    return render_template("static/sobre.html")


@web_bp.route("/contato")
def contato():
    return render_template("static/contato.html")


@web_bp.route("/faq")
def faq():
    return render_template("static/faq.html")


@web_bp.route("/politica-privacidade")
def politica():
    return render_template("static/politica.html")


@web_bp.route("/termos")
def termos():
    return render_template("static/termos.html")


@web_bp.route("/logout")
def logout():
    return redirect(url_for("web.index"))
