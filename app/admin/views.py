# app/admin/views.py
from flask import render_template, request, redirect, url_for, flash
from app.admin import admin_bp
from app.admin.decorators import admin_required
from app.services.admin_service import AdminService
from app.services.produto_service import ProdutoService
from app.services.pedido_service import PedidoService
from app.extensions import db
from app.models.usuario import Usuario
from app.models.produto import Produto
from app.models.categoria import Categoria
from app.models.pedido import Pedido
from app.models.cupom import Cupom

@admin_bp.route('/')
@admin_bp.route('/dashboard')
@admin_required
def dashboard():
    """Dashboard principal do administrador."""
    stats = AdminService.get_dashboard_stats()
    ultimos_pedidos = AdminService.get_ultimos_pedidos(limite=5)
    produtos_baixo = AdminService.get_produtos_estoque_baixo(limite=5)
    
    return render_template(
        'admin/dashboard.html',
        stats=stats,
        ultimos_pedidos=ultimos_pedidos,
        produtos_baixo=produtos_baixo
    )

# =========================================================
# USUÁRIOS
# =========================================================
@admin_bp.route('/usuarios')
@admin_required
def usuarios():
    """Lista de usuários com paginação."""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    
    usuarios_paginados = Usuario.query.order_by(Usuario.data_criacao.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return render_template(
        'admin/usuarios.html',
        usuarios=usuarios_paginados.items,
        pagination=usuarios_paginados
    )

# =========================================================
# PRODUTOS
# =========================================================
@admin_bp.route('/produtos')
@admin_required
def produtos():
    """Lista de produtos com filtros e paginação."""
    page = request.args.get('page', 1, type=int)
    categoria_id = request.args.get('categoria', type=int)
    per_page = 20
    
    query = Produto.query
    if categoria_id:
        query = query.filter_by(categoria_id=categoria_id)
    
    produtos_paginados = query.order_by(Produto.data_criacao.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    categorias = Categoria.query.order_by(Categoria.nome).all()
    
    return render_template(
        'admin/produtos.html',
        produtos=produtos_paginados.items,
        categorias=categorias,
        pagination=produtos_paginados
    )

@admin_bp.route('/produtos/estoque-baixo')
@admin_required
def produtos_estoque_baixo():
    """Lista de produtos com estoque baixo."""
    produtos = ProdutoService.produtos_estoque_baixo()
    return render_template('admin/estoque_baixo.html', produtos=produtos)

# =========================================================
# PEDIDOS
# =========================================================
@admin_bp.route('/pedidos')
@admin_required
def pedidos():
    """Lista de pedidos com filtros e paginação."""
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status')
    per_page = 20
    
    query = Pedido.query
    if status:
        query = query.filter_by(status=status)
    
    pedidos_paginados = query.order_by(Pedido.data_criacao.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return render_template(
        'admin/pedidos.html',
        pedidos=pedidos_paginados.items,
        pagination=pedidos_paginados
    )

@admin_bp.route('/pedidos/<int:pedido_id>')
@admin_required
def detalhe_pedido(pedido_id):
    """Visualização detalhada de um pedido."""
    pedido = PedidoService.obter_pedido(pedido_id)
    if not pedido:
        flash('Pedido não encontrado.', 'danger')
        return redirect(url_for('admin.pedidos'))
    return render_template('admin/pedido_detalhe.html', pedido=pedido)

# =========================================================
# CATEGORIAS
# =========================================================
@admin_bp.route('/categorias')
@admin_required
def categorias():
    """Lista de categorias."""
    categorias = Categoria.query.order_by(Categoria.ordem).all()
    return render_template('admin/categorias.html', categorias=categorias)

# =========================================================
# CUPONS
# =========================================================
@admin_bp.route('/cupons')
@admin_required
def cupons():
    """Lista de cupons."""
    from datetime import datetime, timezone
    cupons = Cupom.query.order_by(Cupom.data_criacao.desc()).all()
    
    # Verificar validade para exibição
    agora = datetime.now(timezone.utc)
    for cupom in cupons:
        inicio = cupom.data_inicio
        fim = cupom.data_fim
        if inicio.tzinfo is None:
            inicio = inicio.replace(tzinfo=timezone.utc)
        if fim.tzinfo is None:
            fim = fim.replace(tzinfo=timezone.utc)
        cupom.valido = (
            cupom.ativo and
            inicio <= agora <= fim and
            (cupom.limite_uso is None or cupom.usado < cupom.limite_uso)
        )
    
    return render_template('admin/cupons.html', cupons=cupons)

# =========================================================
# CONFIGURAÇÕES
# =========================================================
@admin_bp.route('/configuracoes')
@admin_required
def configuracoes():
    """Página de configurações do sistema."""
    from app.models.configuracao_sistema import ConfiguracaoSistema
    
    configs = ConfiguracaoSistema.query.order_by(ConfiguracaoSistema.chave).all()
    
    # Agrupar por categoria
    configs_agrupadas = {}
    for config in configs:
        categoria = config.chave.split('.')[0] if '.' in config.chave else 'geral'
        if categoria not in configs_agrupadas:
            configs_agrupadas[categoria] = []
        configs_agrupadas[categoria].append(config)
    
    return render_template('admin/configuracoes.html', configs_agrupadas=configs_agrupadas)

# =========================================================
# RELATÓRIOS
# =========================================================
@admin_bp.route('/relatorios')
@admin_required
def relatorios():
    """Página de relatórios gerenciais."""
    from datetime import datetime, timezone, timedelta
    from sqlalchemy import func
    
    hoje = datetime.now(timezone.utc)
    inicio_mes = hoje.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    
    # Vendas do mês
    vendas_mes = db.session.query(
        func.count(Pedido.id),
        func.sum(Pedido.total)
    ).filter(
        Pedido.data_criacao >= inicio_mes,
        Pedido.status_pagamento == 'pago'
    ).first()
    
    relatorios = {
        'vendas_mes': {
            'quantidade': vendas_mes[0] or 0,
            'valor': float(vendas_mes[1] or 0)
        }
    }
    
    return render_template('admin/relatorios.html', relatorios=relatorios)