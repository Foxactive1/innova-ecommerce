# app/admin/views.py
from decimal import Decimal, InvalidOperation
from flask import current_app, render_template, request, redirect, url_for, flash, session
from app.admin import admin_bp
from app.admin.decorators import admin_required
from app.services.admin_service import AdminService
from app.services.produto_service import ProdutoService
from app.services.pedido_service import PedidoService
from app.services.asaas_service import AsaasError, AsaasService
from app.extensions import db, limiter
from app.services.auth_service import AuthService
from app.models.usuario import Usuario
from app.models.produto import Produto
from app.models.categoria import Categoria
from app.models.pedido import Pedido
from app.models.cupom import Cupom

@admin_bp.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per minute")
def login():
    """Autenticação administrativa por formulário protegido contra CSRF."""
    if request.method == "GET":
        user_id = session.get("admin_user_id")
        if user_id:
            usuario = Usuario.query.filter_by(
                id=user_id, ativo=True, admin=True
            ).first()
            if usuario:
                return redirect(url_for("admin.dashboard"))
            session.clear()
        return render_template("admin/login.html")

    email = request.form.get("email", "").strip().lower()
    senha = request.form.get("senha", "")
    if not email or not senha:
        flash("Informe email e senha.", "danger")
        return render_template("admin/login.html"), 400

    resultado, erro = AuthService.login(email, senha)
    if erro:
        flash("Credenciais inválidas ou conta indisponível.", "danger")
        return render_template("admin/login.html"), 401

    usuario = Usuario.query.filter_by(email=email, ativo=True, admin=True).first()
    if usuario is None:
        session.clear()
        flash("Esta conta não possui acesso administrativo.", "danger")
        return render_template("admin/login.html"), 403

    # Trocar a sessão antes de gravar a identidade autenticada.
    session.clear()
    session["admin_user_id"] = usuario.id
    session.permanent = True
    flash("Acesso administrativo autorizado.", "success")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/logout", methods=["POST"])
def logout():
    """Encerra a sessão administrativa."""
    session.clear()
    flash("Sessão administrativa encerrada.", "info")
    return redirect(url_for("admin.login"))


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


@admin_bp.route("/pedidos/<int:pedido_id>/estorno", methods=["POST"])
@admin_required
def solicitar_estorno_admin(pedido_id):
    """Solicita estorno a partir da área administrativa protegida por sessão e CSRF."""
    pedido = Pedido.query.filter_by(id=pedido_id).first()
    if not pedido:
        flash("Pedido não encontrado.", "danger")
        return redirect(url_for("admin.pedidos"))

    if pedido.metodo_pagamento != "asaas" or not pedido.transacao_id:
        flash("Este pedido não possui uma cobrança Asaas vinculada.", "warning")
        return redirect(url_for("admin.detalhe_pedido", pedido_id=pedido.id))

    if pedido.status_pagamento not in {"pago", "confirmado", "estorno_parcial"}:
        flash("Somente pagamentos confirmados podem ser estornados.", "warning")
        return redirect(url_for("admin.detalhe_pedido", pedido_id=pedido.id))

    descricao = request.form.get("descricao", "").strip()
    if len(descricao) < 3:
        flash("Informe o motivo do estorno.", "danger")
        return redirect(url_for("admin.detalhe_pedido", pedido_id=pedido.id))

    valor_raw = request.form.get("valor", "").strip()
    valor = None
    if valor_raw:
        try:
            valor = Decimal(valor_raw.replace(",", ".")).quantize(Decimal("0.01"))
        except (InvalidOperation, ValueError):
            flash("Valor de estorno inválido.", "danger")
            return redirect(url_for("admin.detalhe_pedido", pedido_id=pedido.id))
        if valor <= 0 or valor > pedido.total:
            flash("O valor deve ser positivo e não pode exceder o total do pedido.", "danger")
            return redirect(url_for("admin.detalhe_pedido", pedido_id=pedido.id))

    try:
        AsaasService.solicitar_estorno(
            pedido.transacao_id, value=valor, description=descricao
        )
        pedido.status_pagamento = "estorno_solicitado"
        db.session.commit()
        flash("Estorno solicitado. A confirmação será atualizada pelo Webhook Asaas.", "success")
    except AsaasError as exc:
        db.session.rollback()
        flash(str(exc), "danger")
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Falha ao solicitar estorno do pedido %s.", pedido.id)
        flash("Não foi possível solicitar o estorno.", "danger")

    return redirect(url_for("admin.detalhe_pedido", pedido_id=pedido.id))
