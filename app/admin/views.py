# app/admin/views.py
import re
import unicodedata
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from flask import abort, current_app, g, render_template, request, redirect, url_for, flash, session
from flask_wtf.csrf import generate_csrf
from sqlalchemy import or_
from app.admin import admin_bp
from app.admin.decorators import admin_required
from app.services.admin_service import AdminService
from app.services.produto_service import ProdutoService
from app.services.pedido_service import PedidoService
from app.services.asaas_service import (
    AsaasError, AsaasInconclusiveError, AsaasService,
)
from app.services.melhor_envio_service import MelhorEnvioError, MelhorEnvioService
from app.extensions import db, limiter
from app.services.auth_service import AuthService
from app.models.usuario import Usuario
from app.models.produto import Produto
from app.models.categoria import Categoria
from app.models.pedido import Pedido
from app.models.configuracao_sistema import ConfiguracaoSistema
from app.models.cupom import Cupom
from app.models.imagem_produto import ImagemProduto
from app.models.log_pedido import LogPedido
from app.utils.validators import (
    somente_digitos, validate_documento, validate_email,
    validate_password_strength, validate_phone,
)



# =========================================================
# HELPERS DE FORMULÁRIO
# =========================================================
def _slugify(texto):
    texto = unicodedata.normalize("NFKD", texto or "")
    texto = texto.encode("ascii", "ignore").decode("ascii").lower()
    texto = re.sub(r"[^a-z0-9]+", "-", texto).strip("-")
    return texto or "item"


def _slug_unico(modelo, base, ignorar_id=None):
    slug = _slugify(base)
    candidato, contador = slug, 2
    while True:
        query = modelo.query.filter_by(slug=candidato)
        if ignorar_id:
            query = query.filter(modelo.id != ignorar_id)
        if not query.first():
            return candidato
        candidato = f"{slug}-{contador}"
        contador += 1


def _decimal_form(campo, obrigatorio=False):
    """Decimal de formulário aceitando pt-BR sem ler milhar como decimal.

    "1.234,56" e "1.234" (milhar) viram 1234; "12,34" e "12.34" viram
    12.34. Antes, "1.234" era lido como 1,23 (preço 1000x menor).
    """
    bruto = (request.form.get(campo) or "").strip().replace(" ", "")
    if not bruto:
        if obrigatorio:
            raise ValueError(f"Informe o campo {campo}.")
        return None
    texto = bruto
    if "," in texto and "." in texto:
        # pt-BR completo: ponto é milhar, vírgula é decimal.
        texto = texto.replace(".", "").replace(",", ".")
    elif "," in texto:
        texto = texto.replace(",", ".")
    elif texto.count(".") > 1 or (
        texto.count(".") == 1
        and len(texto.rsplit(".", 1)[1]) == 3
        and texto.rsplit(".", 1)[0].lstrip("-").isdigit()
        and texto.rsplit(".", 1)[1].isdigit()
    ):
        # Só pontos em padrão de milhar: "1.234" / "1.234.567".
        texto = texto.replace(".", "")
    try:
        return Decimal(texto).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        raise ValueError(f"Valor inválido no campo {campo}.")


def _int_form(campo, padrao=None, minimo=None):
    bruto = (request.form.get(campo) or "").strip()
    if not bruto:
        return padrao
    try:
        valor = int(bruto)
    except ValueError:
        raise ValueError(f"Valor inválido no campo {campo}.")
    if minimo is not None and valor < minimo:
        raise ValueError(f"O campo {campo} deve ser maior ou igual a {minimo}.")
    return valor


def _check(campo):
    return request.form.get(campo) in ("on", "true", "1", "sim")


def _erro_form(mensagem, template, **contexto):
    flash(mensagem, "danger")
    return render_template(template, valores=request.form, **contexto), 400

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
    # A sessão nova precisa nascer com token CSRF para os POSTs do painel.
    g.pop("csrf_token", None)
    generate_csrf()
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
    PedidoService.expirar_oportunista(limite=5)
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
    busca = (request.args.get('q') or '').strip()
    if busca:
        termo = f"%{busca}%"
        query = query.filter(or_(Produto.nome.ilike(termo), Produto.sku.ilike(termo)))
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
    # Campo de documento aparece também quando o CPF salvo é legado
    # inválido (tamanho errado), senão a etiqueta fica impossível.
    cpf_digitos = re.sub(r'\D', '', (pedido.usuario.cpf if pedido.usuario else '') or '')
    telefone_digitos = somente_digitos(
        pedido.usuario.telefone if pedido.usuario else ''
    )
    return render_template(
        'admin/pedido_detalhe.html', pedido=pedido,
        documento_destinatario_invalido=not validate_documento(cpf_digitos),
        telefone_destinatario_invalido=not validate_phone(telefone_digitos),
    )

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
@admin_bp.route('/configuracoes', methods=['GET', 'POST'])
@admin_required
def configuracoes():
    """Configurações editáveis da loja e do frete (ConfiguracaoSistema)."""
    campos = {
        'loja.nome': ('string', 'Nome da loja', 'InNovaEcom'),
        'loja.email_contato': ('string', 'E-mail de contato', ''),
        'frete.valor_fixo': ('float', 'Valor fixo do frete', '15.00'),
        'frete.gratis_acima_de': ('float', 'Frete grátis acima de', '200.00'),
    }
    if request.method == 'POST':
        try:
            valores = {}
            for chave, (tipo, _descricao, _padrao) in campos.items():
                bruto = (request.form.get(chave) or '').strip()
                if tipo == 'float':
                    valor = _decimal_form(chave, obrigatorio=True)
                    if chave == 'frete.gratis_acima_de' and valor <= 0:
                        raise ValueError(
                            'Frete grátis acima de deve ser maior que zero '
                            '(0 liberaria frete grátis para todos).'
                        )
                    if valor < 0:
                        raise ValueError('Os valores de frete não podem ser negativos.')
                    valores[chave] = str(valor)
                else:
                    if chave == 'loja.nome' and not bruto:
                        raise ValueError('Informe o nome da loja.')
                    if chave == 'loja.email_contato' and bruto and not validate_email(bruto):
                        raise ValueError('E-mail de contato inválido.')
                    valores[chave] = bruto
        except ValueError as exc:
            flash(str(exc), 'danger')
            return render_template('admin/configuracoes.html', valores=request.form), 400
        for chave, (tipo, descricao, _padrao) in campos.items():
            config = ConfiguracaoSistema.query.filter_by(chave=chave).first()
            if config is None:
                config = ConfiguracaoSistema(
                    chave=chave, tipo=tipo, descricao=descricao,
                    categoria=chave.split('.')[0],
                )
                db.session.add(config)
            config.valor = valores[chave]
            config.tipo = tipo
        db.session.commit()
        flash('Configurações salvas com sucesso.', 'success')
        return redirect(url_for('admin.configuracoes'))

    valores = {}
    for chave, (_tipo, _descricao, padrao) in campos.items():
        atual = ConfiguracaoSistema.get(chave)
        valores[chave] = padrao if atual is None else (
            f"{atual:.2f}" if isinstance(atual, float) else str(atual)
        )
    return render_template('admin/configuracoes.html', valores=valores)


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
    
    from app.models.pedido_item import PedidoItem

    populares = (
        db.session.query(
            Produto.nome,
            func.sum(PedidoItem.quantidade).label('quantidade'),
        )
        .join(PedidoItem, PedidoItem.produto_id == Produto.id)
        .join(Pedido, Pedido.id == PedidoItem.pedido_id)
        .filter(Pedido.status_pagamento.in_(['pago', 'confirmado']))
        .group_by(Produto.nome)
        .order_by(func.sum(PedidoItem.quantidade).desc())
        .limit(10)
        .all()
    )

    relatorios = {
        'vendas_mes': {
            'quantidade': vendas_mes[0] or 0,
            'valor': float(vendas_mes[1] or 0)
        },
        'produtos_populares': [
            {'nome': nome, 'quantidade': int(quantidade or 0)}
            for nome, quantidade in populares
        ],
    }
    
    return render_template('admin/relatorios.html', relatorios=relatorios)


@admin_bp.route("/pedidos/<int:pedido_id>/estorno", methods=["POST"])
@admin_required
def solicitar_estorno_admin(pedido_id):
    """Solicita estorno a partir da área administrativa protegida por sessão e CSRF."""
    pedido = Pedido.query.filter_by(id=pedido_id).with_for_update().first()
    if not pedido:
        flash("Pedido não encontrado.", "danger")
        return redirect(url_for("admin.pedidos"))

    if pedido.metodo_pagamento != "asaas" or not pedido.transacao_id:
        db.session.rollback()
        flash("Este pedido não possui uma cobrança Asaas vinculada.", "warning")
        return redirect(url_for("admin.detalhe_pedido", pedido_id=pedido.id))

    if pedido.status_pagamento not in {"pago", "confirmado", "estorno_parcial"}:
        db.session.rollback()
        flash("Somente pagamentos confirmados podem ser estornados.", "warning")
        return redirect(url_for("admin.detalhe_pedido", pedido_id=pedido.id))

    descricao = request.form.get("descricao", "").strip()
    if len(descricao) < 3:
        db.session.rollback()
        flash("Informe o motivo do estorno.", "danger")
        return redirect(url_for("admin.detalhe_pedido", pedido_id=pedido.id))

    saldo = Decimal(str(pedido.total)) - Decimal(str(pedido.valor_estornado or 0))
    if saldo <= 0:
        db.session.rollback()
        flash("Este pedido já foi estornado integralmente.", "warning")
        return redirect(url_for("admin.detalhe_pedido", pedido_id=pedido.id))

    valor_raw = request.form.get("valor", "").strip()
    valor = None
    if valor_raw:
        try:
            valor = Decimal(valor_raw.replace(",", ".")).quantize(Decimal("0.01"))
        except (InvalidOperation, ValueError):
            db.session.rollback()
            flash("Valor de estorno inválido.", "danger")
            return redirect(url_for("admin.detalhe_pedido", pedido_id=pedido.id))
        if valor <= 0 or valor > saldo:
            db.session.rollback()
            flash(
                f"O valor deve ser positivo e não pode exceder o saldo "
                f"estornável de R$ {saldo:.2f}.", "danger",
            )
            return redirect(url_for("admin.detalhe_pedido", pedido_id=pedido.id))
    valor_efetivo = valor if valor is not None else saldo

    try:
        AsaasService.solicitar_estorno(
            pedido.transacao_id,
            value=valor if valor is not None or saldo < pedido.total else None,
            description=descricao,
        )
        pedido.valor_estornado = (
            Decimal(str(pedido.valor_estornado or 0)) + valor_efetivo
        )
        pedido.status_pagamento = "estorno_solicitado"
        db.session.commit()
        flash("Estorno solicitado. A confirmação será atualizada pelo Webhook Asaas.", "success")
    except AsaasInconclusiveError:
        db.session.rollback()
        flash(
            "O gateway não confirmou o estorno; ele pode ter sido "
            "processado. Confira no Asaas antes de repetir.", "danger",
        )
    except AsaasError as exc:
        db.session.rollback()
        flash(str(exc), "danger")
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Falha ao solicitar estorno do pedido %s.", pedido.id)
        flash("Não foi possível solicitar o estorno.", "danger")

    return redirect(url_for("admin.detalhe_pedido", pedido_id=pedido.id))


# =========================================================
# CRUD — PRODUTOS
# =========================================================
def _produto_valores(produto=None):
    if produto is None:
        return {'ativo': 'on'}
    return {
        'nome': produto.nome, 'sku': produto.sku,
        'categoria_id': str(produto.categoria_id),
        'preco': f"{produto.preco:.2f}",
        'preco_promocional': f"{produto.preco_promocional:.2f}" if produto.preco_promocional else '',
        'custo': f"{produto.custo:.2f}" if produto.custo else '',
        'estoque': produto.estoque, 'estoque_minimo': produto.estoque_minimo,
        'descricao': produto.descricao or '',
        'descricao_curta': produto.descricao_curta or '',
        'marca': produto.marca or '', 'modelo': produto.modelo or '',
        'tags': produto.tags or '',
        'peso': str(produto.peso) if produto.peso else '',
        'altura': (produto.dimensoes or {}).get('altura', '') if isinstance(produto.dimensoes, dict) else '',
        'largura': (produto.dimensoes or {}).get('largura', '') if isinstance(produto.dimensoes, dict) else '',
        'comprimento': (produto.dimensoes or {}).get('comprimento', '') if isinstance(produto.dimensoes, dict) else '',
        'slug': produto.slug or '',
        'imagem_principal': produto.imagem_principal or '',
        'ativo': 'on' if produto.ativo else '',
        'destaque': 'on' if produto.destaque else '',
    }


def _salvar_produto(produto):
    """Valida o formulário e grava o produto; levanta ValueError em erro."""
    nome = (request.form.get('nome') or '').strip()
    sku = (request.form.get('sku') or '').strip()
    if not nome or not sku:
        raise ValueError('Informe nome e SKU do produto.')
    categoria_id = _int_form('categoria_id')
    categoria = db.session.get(Categoria, categoria_id) if categoria_id else None
    if categoria is None:
        raise ValueError('Selecione uma categoria válida.')
    duplicado = Produto.query.filter_by(sku=sku)
    if produto.id:
        duplicado = duplicado.filter(Produto.id != produto.id)
    if duplicado.first():
        raise ValueError(f'Já existe um produto com o SKU {sku}.')
    preco = _decimal_form('preco', obrigatorio=True)
    if preco <= 0:
        raise ValueError('O preço deve ser maior que zero.')
    promocional = _decimal_form('preco_promocional')
    if promocional is not None and not (0 < promocional < preco):
        raise ValueError('O preço promocional deve ser maior que zero e menor que o preço.')
    custo = _decimal_form('custo')
    if custo is not None and custo < 0:
        raise ValueError('O custo não pode ser negativo.')
    peso_bruto = (request.form.get('peso') or '').strip()
    peso = None
    if peso_bruto:
        try:
            peso = Decimal(peso_bruto.replace(',', '.'))
        except InvalidOperation:
            raise ValueError('Peso inválido.')
        if peso < 0:
            raise ValueError('O peso não pode ser negativo.')
        if peso > 30:
            raise ValueError(
                'Peso acima de 30 kg: confira a unidade — o campo é em kg '
                '(ex.: 150 g = 0,150).'
            )

    produto.nome = nome
    produto.sku = sku
    produto.categoria_id = categoria.id
    produto.preco = preco
    produto.preco_promocional = promocional
    produto.custo = custo
    produto.estoque = _int_form('estoque', padrao=0, minimo=0)
    produto.estoque_minimo = _int_form('estoque_minimo', padrao=5, minimo=0)
    produto.descricao = (request.form.get('descricao') or '').strip() or None
    produto.descricao_curta = (request.form.get('descricao_curta') or '').strip() or None
    produto.marca = (request.form.get('marca') or '').strip() or None
    produto.modelo = (request.form.get('modelo') or '').strip() or None
    produto.tags = (request.form.get('tags') or '').strip() or None
    produto.peso = peso
    dimensoes = {}
    for campo in ('altura', 'largura', 'comprimento'):
        valor_dim = _int_form(campo, padrao=None, minimo=0)
        if valor_dim:
            dimensoes[campo] = valor_dim
    produto.dimensoes = dimensoes or None
    produto.ativo = _check('ativo')
    produto.destaque = _check('destaque')
    slug_bruto = (request.form.get('slug') or '').strip()
    produto.slug = _slug_unico(Produto, slug_bruto or nome, ignorar_id=produto.id)
    db.session.add(produto)
    db.session.flush()

    url_imagem = (request.form.get('imagem_principal') or '').strip()
    principal = produto.imagens.filter_by(principal=True).first()
    if url_imagem:
        if principal is None:
            principal = ImagemProduto(produto_id=produto.id, ordem=0, principal=True)
            db.session.add(principal)
        principal.url = url_imagem
        principal.alt_text = nome
    elif principal is not None:
        db.session.delete(principal)
    db.session.commit()
    return produto


@admin_bp.route('/produtos/novo', methods=['GET', 'POST'])
@admin_required
def novo_produto():
    categorias = Categoria.query.order_by(Categoria.nome).all()
    if request.method == 'POST':
        try:
            produto = _salvar_produto(Produto())
        except ValueError as exc:
            db.session.rollback()
            return _erro_form(str(exc), 'admin/produto_form.html',
                              produto=None, categorias=categorias)
        flash(f'Produto {produto.nome} criado com sucesso.', 'success')
        return redirect(url_for('admin.produtos'))
    return render_template('admin/produto_form.html', produto=None,
                           categorias=categorias, valores=_produto_valores())


@admin_bp.route('/produtos/editar/<int:produto_id>', methods=['GET', 'POST'])
@admin_required
def editar_produto(produto_id):
    produto = db.session.get(Produto, produto_id) or abort(404)
    categorias = Categoria.query.order_by(Categoria.nome).all()
    if request.method == 'POST':
        try:
            _salvar_produto(produto)
        except ValueError as exc:
            db.session.rollback()
            return _erro_form(str(exc), 'admin/produto_form.html',
                              produto=produto, categorias=categorias)
        flash(f'Produto {produto.nome} atualizado com sucesso.', 'success')
        return redirect(url_for('admin.produtos'))
    return render_template('admin/produto_form.html', produto=produto,
                           categorias=categorias, valores=_produto_valores(produto))


@admin_bp.route('/produtos/<int:produto_id>/alternar-ativo', methods=['POST'])
@admin_required
def alternar_ativo_produto(produto_id):
    produto = db.session.get(Produto, produto_id) or abort(404)
    produto.ativo = not produto.ativo
    db.session.commit()
    estado = 'ativado' if produto.ativo else 'desativado'
    flash(f'Produto {produto.nome} {estado}.', 'success')
    return redirect(url_for('admin.produtos'))


# =========================================================
# CRUD — CATEGORIAS
# =========================================================
def _categoria_valores(categoria=None):
    if categoria is None:
        return {'ativa': 'on', 'ordem': 0}
    return {
        'nome': categoria.nome, 'descricao': categoria.descricao or '',
        'imagem_url': categoria.imagem_url or '', 'ordem': categoria.ordem,
        'slug': categoria.slug or '', 'ativa': 'on' if categoria.ativa else '',
    }


def _salvar_categoria(categoria):
    nome = (request.form.get('nome') or '').strip()
    if not nome:
        raise ValueError('Informe o nome da categoria.')
    duplicada = Categoria.query.filter_by(nome=nome)
    if categoria.id:
        duplicada = duplicada.filter(Categoria.id != categoria.id)
    if duplicada.first():
        raise ValueError(f'Já existe uma categoria chamada {nome}.')
    categoria.nome = nome
    categoria.descricao = (request.form.get('descricao') or '').strip() or None
    categoria.imagem_url = (request.form.get('imagem_url') or '').strip() or None
    categoria.ordem = _int_form('ordem', padrao=0)
    categoria.ativa = _check('ativa')
    slug_bruto = (request.form.get('slug') or '').strip()
    categoria.slug = _slug_unico(Categoria, slug_bruto or nome, ignorar_id=categoria.id)
    db.session.add(categoria)
    db.session.commit()
    return categoria


@admin_bp.route('/categorias/nova', methods=['GET', 'POST'])
@admin_required
def nova_categoria():
    if request.method == 'POST':
        try:
            categoria = _salvar_categoria(Categoria())
        except ValueError as exc:
            db.session.rollback()
            return _erro_form(str(exc), 'admin/categoria_form.html', categoria=None)
        flash(f'Categoria {categoria.nome} criada com sucesso.', 'success')
        return redirect(url_for('admin.categorias'))
    return render_template('admin/categoria_form.html', categoria=None,
                           valores=_categoria_valores())


@admin_bp.route('/categorias/editar/<int:categoria_id>', methods=['GET', 'POST'])
@admin_required
def editar_categoria(categoria_id):
    categoria = db.session.get(Categoria, categoria_id) or abort(404)
    if request.method == 'POST':
        try:
            _salvar_categoria(categoria)
        except ValueError as exc:
            db.session.rollback()
            return _erro_form(str(exc), 'admin/categoria_form.html', categoria=categoria)
        flash(f'Categoria {categoria.nome} atualizada com sucesso.', 'success')
        return redirect(url_for('admin.categorias'))
    return render_template('admin/categoria_form.html', categoria=categoria,
                           valores=_categoria_valores(categoria))


@admin_bp.route('/categorias/<int:categoria_id>/alternar-ativa', methods=['POST'])
@admin_required
def alternar_ativa_categoria(categoria_id):
    categoria = db.session.get(Categoria, categoria_id) or abort(404)
    categoria.ativa = not categoria.ativa
    db.session.commit()
    estado = 'ativada' if categoria.ativa else 'desativada'
    flash(f'Categoria {categoria.nome} {estado}.', 'success')
    return redirect(url_for('admin.categorias'))


# =========================================================
# CRUD — CUPONS
# =========================================================
def _cupom_valores(cupom=None):
    if cupom is None:
        return {'ativo': 'on', 'tipo': 'percentual', 'limite_por_usuario': 1}
    return {
        'codigo': cupom.codigo, 'descricao': cupom.descricao or '',
        'tipo': cupom.tipo, 'valor': f"{cupom.valor:.2f}",
        'valor_minimo': f"{cupom.valor_minimo:.2f}" if cupom.valor_minimo else '',
        'valor_maximo_desconto': (
            f"{cupom.valor_maximo_desconto:.2f}" if cupom.valor_maximo_desconto else ''
        ),
        'data_inicio': cupom.data_inicio.strftime('%Y-%m-%dT%H:%M'),
        'data_fim': cupom.data_fim.strftime('%Y-%m-%dT%H:%M'),
        'limite_uso': cupom.limite_uso if cupom.limite_uso is not None else '',
        'limite_por_usuario': cupom.limite_por_usuario,
        'produtos_ids': ', '.join(
            str(i) for i in sorted(Cupom._ids(cupom.produtos_ids))
        ),
        'categorias_ids': ', '.join(
            str(i) for i in sorted(Cupom._ids(cupom.categorias_ids))
        ),
        'ativo': 'on' if cupom.ativo else '',
    }


def _data_form(campo):
    bruto = (request.form.get(campo) or '').strip()
    if not bruto:
        raise ValueError(f'Informe o campo {campo}.')
    try:
        return datetime.strptime(bruto, '%Y-%m-%dT%H:%M').replace(tzinfo=timezone.utc)
    except ValueError:
        raise ValueError(f'Data inválida no campo {campo}.')


def _ids_form(campo, rotulo):
    """IDs separados por vírgula -> lista de ints únicos (None se vazio)."""
    bruto = (request.form.get(campo) or '').strip()
    if not bruto:
        return None
    ids = []
    for parte in bruto.split(','):
        parte = parte.strip()
        if not parte:
            continue
        if not parte.isdigit() or int(parte) <= 0:
            raise ValueError(
                f'IDs de {rotulo} inválidos: informe números inteiros '
                'positivos separados por vírgula.'
            )
        if int(parte) not in ids:
            ids.append(int(parte))
    return ids or None


def _salvar_cupom(cupom):
    codigo = (request.form.get('codigo') or '').strip().upper()
    if not codigo:
        raise ValueError('Informe o código do cupom.')
    duplicado = Cupom.query.filter_by(codigo=codigo)
    if cupom.id:
        duplicado = duplicado.filter(Cupom.id != cupom.id)
    if duplicado.first():
        raise ValueError(f'Já existe um cupom com o código {codigo}.')
    tipo = request.form.get('tipo')
    if tipo not in ('percentual', 'valor_fixo', 'frete_gratis'):
        raise ValueError('Tipo de cupom inválido.')
    valor = _decimal_form('valor', obrigatorio=True)
    if valor < 0:
        raise ValueError('O valor do cupom não pode ser negativo.')
    if tipo == 'percentual' and not (0 < valor <= 100):
        raise ValueError('Cupom percentual deve estar entre 0 e 100.')
    if tipo == 'valor_fixo' and valor <= 0:
        raise ValueError('Cupom de valor fixo deve ser maior que zero.')
    valor_minimo = _decimal_form('valor_minimo') or Decimal('0.00')
    teto = _decimal_form('valor_maximo_desconto')
    if valor_minimo < 0 or (teto is not None and teto <= 0):
        raise ValueError('Valor mínimo/teto de desconto inválido.')
    inicio, fim = _data_form('data_inicio'), _data_form('data_fim')
    if fim <= inicio:
        raise ValueError('A data final deve ser posterior à data inicial.')

    cupom.codigo = codigo
    cupom.descricao = (request.form.get('descricao') or '').strip() or None
    cupom.tipo = tipo
    cupom.valor = valor
    cupom.valor_minimo = valor_minimo
    cupom.valor_maximo_desconto = teto
    cupom.data_inicio = inicio
    cupom.data_fim = fim
    cupom.limite_uso = _int_form('limite_uso', minimo=1)
    cupom.limite_por_usuario = _int_form('limite_por_usuario', padrao=1, minimo=1)
    cupom.produtos_ids = _ids_form('produtos_ids', 'produtos')
    cupom.categorias_ids = _ids_form('categorias_ids', 'categorias')
    cupom.ativo = _check('ativo')
    db.session.add(cupom)
    db.session.commit()
    return cupom


@admin_bp.route('/cupons/novo', methods=['GET', 'POST'])
@admin_required
def novo_cupom():
    if request.method == 'POST':
        try:
            cupom = _salvar_cupom(Cupom())
        except ValueError as exc:
            db.session.rollback()
            return _erro_form(str(exc), 'admin/cupom_form.html', cupom=None)
        flash(f'Cupom {cupom.codigo} criado com sucesso.', 'success')
        return redirect(url_for('admin.cupons'))
    return render_template('admin/cupom_form.html', cupom=None, valores=_cupom_valores())


@admin_bp.route('/cupons/editar/<int:cupom_id>', methods=['GET', 'POST'])
@admin_required
def editar_cupom(cupom_id):
    cupom = db.session.get(Cupom, cupom_id) or abort(404)
    if request.method == 'POST':
        try:
            _salvar_cupom(cupom)
        except ValueError as exc:
            db.session.rollback()
            return _erro_form(str(exc), 'admin/cupom_form.html', cupom=cupom)
        flash(f'Cupom {cupom.codigo} atualizado com sucesso.', 'success')
        return redirect(url_for('admin.cupons'))
    return render_template('admin/cupom_form.html', cupom=cupom, valores=_cupom_valores(cupom))


@admin_bp.route('/cupons/<int:cupom_id>/alternar-ativo', methods=['POST'])
@admin_required
def alternar_ativo_cupom(cupom_id):
    cupom = db.session.get(Cupom, cupom_id) or abort(404)
    cupom.ativo = not cupom.ativo
    db.session.commit()
    estado = 'ativado' if cupom.ativo else 'desativado'
    flash(f'Cupom {cupom.codigo} {estado}.', 'success')
    return redirect(url_for('admin.cupons'))


# =========================================================
# CRUD — USUÁRIOS
# =========================================================
def _usuario_valores(usuario=None):
    if usuario is None:
        return {'ativo': 'on'}
    return {
        'nome': usuario.nome, 'email': usuario.email,
        'telefone': usuario.telefone or '',
        'ativo': 'on' if usuario.ativo else '',
        'admin': 'on' if usuario.admin else '',
        'email_verificado': 'on' if usuario.email_verificado else '',
    }


def _outros_admins_ativos(usuario_id):
    return Usuario.query.filter(
        Usuario.admin.is_(True), Usuario.ativo.is_(True), Usuario.id != usuario_id,
    ).count()


def _salvar_usuario(usuario, criando):
    nome = (request.form.get('nome') or '').strip()
    if not nome:
        raise ValueError('Informe o nome do usuário.')
    ativo, admin = _check('ativo'), _check('admin')
    if not criando:
        if usuario.id == session.get('admin_user_id') and (not ativo or not admin):
            raise ValueError('Você não pode desativar nem remover o seu próprio acesso administrativo.')
        if usuario.admin and usuario.ativo and (not ativo or not admin) \
                and _outros_admins_ativos(usuario.id) == 0:
            raise ValueError('Não é possível remover o último administrador ativo.')
    usuario.nome = nome
    usuario.telefone = (request.form.get('telefone') or '').strip() or None
    usuario.ativo = ativo
    usuario.admin = admin
    usuario.email_verificado = _check('email_verificado')
    senha = request.form.get('senha') or ''
    if criando or senha:
        valida, mensagem = validate_password_strength(senha)
        if not valida:
            raise ValueError(mensagem)
        usuario.set_senha(senha)
    db.session.add(usuario)
    db.session.commit()
    return usuario


@admin_bp.route('/usuarios/novo', methods=['GET', 'POST'])
@admin_required
def novo_usuario():
    if request.method == 'POST':
        email = (request.form.get('email') or '').strip().lower()
        try:
            if not validate_email(email):
                raise ValueError('E-mail inválido.')
            if Usuario.query.filter_by(email=email).first():
                raise ValueError('Já existe um usuário com este e-mail.')
            usuario = _salvar_usuario(Usuario(email=email), criando=True)
        except ValueError as exc:
            db.session.rollback()
            return _erro_form(str(exc), 'admin/usuario_form.html', usuario=None)
        flash(f'Usuário {usuario.nome} criado com sucesso.', 'success')
        return redirect(url_for('admin.usuarios'))
    return render_template('admin/usuario_form.html', usuario=None,
                           valores=_usuario_valores())


@admin_bp.route('/usuarios/editar/<int:usuario_id>', methods=['GET', 'POST'])
@admin_required
def editar_usuario(usuario_id):
    usuario = db.session.get(Usuario, usuario_id) or abort(404)
    if request.method == 'POST':
        try:
            _salvar_usuario(usuario, criando=False)
        except ValueError as exc:
            db.session.rollback()
            return _erro_form(str(exc), 'admin/usuario_form.html', usuario=usuario)
        flash(f'Usuário {usuario.nome} atualizado com sucesso.', 'success')
        return redirect(url_for('admin.usuarios'))
    return render_template('admin/usuario_form.html', usuario=usuario,
                           valores=_usuario_valores(usuario))


@admin_bp.route('/usuarios/<int:usuario_id>/alternar-ativo', methods=['POST'])
@admin_required
def alternar_ativo_usuario(usuario_id):
    usuario = db.session.get(Usuario, usuario_id) or abort(404)
    if usuario.ativo:
        if usuario.id == session.get('admin_user_id'):
            flash('Você não pode desativar a sua própria conta.', 'danger')
            return redirect(url_for('admin.usuarios'))
        if usuario.admin and _outros_admins_ativos(usuario.id) == 0:
            flash('Não é possível desativar o último administrador ativo.', 'danger')
            return redirect(url_for('admin.usuarios'))
    usuario.ativo = not usuario.ativo
    db.session.commit()
    estado = 'ativado' if usuario.ativo else 'desativado'
    flash(f'Usuário {usuario.nome} {estado}.', 'success')
    return redirect(url_for('admin.usuarios'))


# =========================================================
# PEDIDOS — STATUS OPERACIONAL
# =========================================================
STATUS_PEDIDO = ('pendente', 'confirmado', 'processando', 'enviado', 'entregue', 'cancelado')


@admin_bp.route('/pedidos/<int:pedido_id>/status', methods=['POST'])
@admin_required
def atualizar_status_pedido_admin(pedido_id):
    pedido = Pedido.query.filter_by(id=pedido_id).with_for_update().first() or abort(404)
    novo_status = request.form.get('status')
    if novo_status not in STATUS_PEDIDO:
        db.session.rollback()
        flash('Status de pedido inválido.', 'danger')
        return redirect(url_for('admin.detalhe_pedido', pedido_id=pedido.id))
    if novo_status == pedido.status:
        db.session.rollback()
        flash('O pedido já está neste status.', 'info')
        return redirect(url_for('admin.detalhe_pedido', pedido_id=pedido.id))
    if pedido.status == 'cancelado':
        # Cancelado é terminal: sair dele e cancelar de novo devolveria
        # o estoque uma segunda vez (achado P1 da revisão da PR #11).
        db.session.rollback()
        flash('Pedido cancelado não pode mudar de status.', 'danger')
        return redirect(url_for('admin.detalhe_pedido', pedido_id=pedido.id))
    if novo_status == 'cancelado' and pedido.status in ('enviado', 'entregue'):
        db.session.rollback()
        flash('Pedido já enviado/entregue não pode ser cancelado.', 'danger')
        return redirect(url_for('admin.detalhe_pedido', pedido_id=pedido.id))
    if novo_status == 'cancelado' and pedido.status_pagamento in (
        'pago', 'confirmado', 'estorno_parcial', 'estorno_solicitado',
        'estorno_em_processamento',
    ):
        # Cancelar pago devolveria estoque sem devolver o dinheiro.
        db.session.rollback()
        flash(
            'Pedido pago não pode ser cancelado sem estorno prévio. '
            'Solicite o estorno integral primeiro.', 'danger',
        )
        return redirect(url_for('admin.detalhe_pedido', pedido_id=pedido.id))

    anterior = pedido.status
    if novo_status == 'cancelado':
        PedidoService.devolver_estoque_e_cupom(pedido)
    pedido.status = novo_status
    if novo_status == 'enviado' and not pedido.data_envio:
        pedido.data_envio = datetime.now(timezone.utc)
    elif novo_status == 'entregue' and not pedido.data_entrega:
        pedido.data_entrega = datetime.now(timezone.utc)
    db.session.add(LogPedido(
        pedido_id=pedido.id, status_anterior=anterior, status_novo=novo_status,
        observacao=(request.form.get('observacao') or '').strip() or 'Status alterado pelo administrador.',
        usuario_id=session.get('admin_user_id'),
    ))
    db.session.commit()
    if novo_status == 'cancelado':
        PedidoService.invalidar_cobranca(pedido)
    flash(f'Status do pedido {pedido.numero_pedido} alterado para {novo_status}.', 'success')
    return redirect(url_for('admin.detalhe_pedido', pedido_id=pedido.id))


# =========================================================
# PEDIDOS — ETIQUETA MELHOR ENVIO
# =========================================================
@admin_bp.route('/pedidos/<int:pedido_id>/etiqueta', methods=['POST'])
@admin_required
def gerar_etiqueta_admin(pedido_id):
    """Gera a etiqueta retomando da etapa pendente, sem recomprar.

    Cada etapa persiste antes da próxima chamada HTTP e nenhum lock é
    segurado durante HTTP: etiqueta_id+status 'carrinho' após o
    carrinho, 'comprada' após o débito, 'gerada' após gerar. Falha no
    meio deixa a etapa salva e o novo clique continua dali.
    """
    pedido = db.session.get(Pedido, pedido_id) or abort(404)
    if pedido.etiqueta_id and pedido.etiqueta_url:
        flash('Este pedido já possui etiqueta; compra não repetida.', 'info')
        return redirect(url_for('admin.detalhe_pedido', pedido_id=pedido.id))
    if pedido.status_pagamento not in ('pago', 'confirmado'):
        flash('Somente pedidos pagos podem gerar etiqueta.', 'warning')
        return redirect(url_for('admin.detalhe_pedido', pedido_id=pedido.id))

    if not pedido.etiqueta_id:
        # Pedidos antigos podem não ter o documento do cliente salvo: o
        # admin pode informá-lo aqui e ele fica gravado no cadastro.
        documento = re.sub(r'\D', '', request.form.get('documento_destinatario') or '')
        if documento and len(documento) not in (11, 14):
            flash('Documento do destinatário inválido: informe CPF (11 dígitos) '
                  'ou CNPJ (14 dígitos).', 'warning')
            return redirect(url_for('admin.detalhe_pedido', pedido_id=pedido.id))
        cpf_atual = re.sub(
            r'\D', '', (pedido.usuario.cpf if pedido.usuario else '') or ''
        )
        if documento and not validate_documento(documento):
            flash('Documento do destinatário inválido: confira os dígitos '
                  'do CPF/CNPJ.', 'warning')
            return redirect(url_for('admin.detalhe_pedido', pedido_id=pedido.id))
        telefone = somente_digitos(request.form.get('telefone_destinatario'))
        if telefone and not validate_phone(telefone):
            flash('Telefone do destinatário inválido: informe DDD + número.',
                  'warning')
            return redirect(url_for('admin.detalhe_pedido', pedido_id=pedido.id))
        if pedido.usuario:
            if documento and not validate_documento(cpf_atual):
                # Grava por cima de CPF legado inválido; válido não é trocado.
                pedido.usuario.cpf = documento
            if telefone and not validate_phone(pedido.usuario.telefone):
                pedido.usuario.telefone = telefone
            db.session.commit()
        # Validação local antes de chamar o Melhor Envio.
        faltando = []
        if not pedido.usuario or not validate_documento(pedido.usuario.cpf):
            faltando.append('documento')
        if not pedido.usuario or not validate_phone(pedido.usuario.telefone):
            faltando.append('telefone')
        if faltando:
            flash(
                'Destinatário incompleto para etiqueta: '
                + ', '.join(faltando) + '.', 'warning',
            )
            return redirect(url_for('admin.detalhe_pedido', pedido_id=pedido.id))

    def _gravar_etapa(etiqueta_id, etapa, url=None):
        """Persiste a etapa com lock curto e revalidação."""
        atual = (
            Pedido.query.filter_by(id=pedido_id)
            .with_for_update().populate_existing().first()
        )
        if atual.etiqueta_id and atual.etiqueta_id != etiqueta_id:
            # Outro clique venceu a corrida: usa a etiqueta dele; o
            # carrinho perdedor não foi comprado, sem débito.
            db.session.rollback()
            return atual.etiqueta_id, atual.etiqueta_status
        atual.etiqueta_id = etiqueta_id
        if etapa:
            atual.etiqueta_status = etapa
        if url:
            atual.etiqueta_url = url
        db.session.commit()
        return etiqueta_id, etapa

    etiqueta_id = pedido.etiqueta_id
    etapa = pedido.etiqueta_status
    url = pedido.etiqueta_url
    acabou_de_gerar = False
    try:
        if not etiqueta_id:
            etiqueta_id = MelhorEnvioService.adicionar_carrinho(pedido)
            etiqueta_id, etapa = _gravar_etapa(etiqueta_id, 'carrinho')
        if etapa == 'carrinho':
            MelhorEnvioService.comprar_etiqueta(etiqueta_id)
            etiqueta_id, etapa = _gravar_etapa(etiqueta_id, 'comprada')
        if etapa == 'comprada':
            MelhorEnvioService.gerar_etiqueta(etiqueta_id)
            etiqueta_id, etapa = _gravar_etapa(etiqueta_id, 'gerada')
            acabou_de_gerar = True

        # A geração do Melhor Envio é assíncrona. Não solicitar impressão
        # na mesma requisição: a API pode ainda não ter disponibilizado o PDF.
        # O próximo clique retoma de "gerada", sem inserir/comprar novamente.
        if not acabou_de_gerar and not url:
            url = MelhorEnvioService.link_impressao(etiqueta_id)
            etiqueta_id, etapa = _gravar_etapa(etiqueta_id, etapa, url=url)
        rastreio = {}
        if not acabou_de_gerar:
            try:
                rastreio = MelhorEnvioService.rastreio(etiqueta_id)
            except MelhorEnvioError:
                pass  # rastreio pode demorar a existir; botão atualiza depois
    except MelhorEnvioError as exc:
        db.session.rollback()
        if etiqueta_id:
            flash(
                f'Não foi possível concluir a etiqueta: {exc} '
                'A etapa já concluída ficou salva; clique novamente '
                'para retomar sem comprar outra etiqueta.', 'danger',
            )
        else:
            flash(f'Não foi possível gerar a etiqueta: {exc}', 'danger')
        return redirect(url_for('admin.detalhe_pedido', pedido_id=pedido_id))

    if acabou_de_gerar:
        flash(
            'Etiqueta comprada e geração solicitada ao Melhor Envio. '
            'A geração é assíncrona: aguarde alguns minutos e clique em '
            '"Obter PDF da etiqueta". A compra não será repetida.',
            'info',
        )
        return redirect(url_for('admin.detalhe_pedido', pedido_id=pedido_id))

    pedido = (
        Pedido.query.filter_by(id=pedido_id)
        .with_for_update().populate_existing().first()
    )
    pedido.etiqueta_id = etiqueta_id
    pedido.etiqueta_url = url
    if rastreio.get('status'):
        pedido.etiqueta_status = rastreio['status']
    elif pedido.etiqueta_status in ('carrinho', 'comprada', None):
        pedido.etiqueta_status = 'gerada'
    if rastreio.get('codigo_rastreio'):
        pedido.codigo_rastreio = rastreio['codigo_rastreio']
        pedido.codigo_rastreamento = rastreio['codigo_rastreio']
    if pedido.status in ('pendente', 'confirmado'):
        anterior = pedido.status
        pedido.status = 'processando'
        db.session.add(LogPedido(
            pedido_id=pedido.id, status_anterior=anterior,
            status_novo='processando',
            observacao='Etiqueta Melhor Envio gerada pelo administrador.',
            usuario_id=session.get('admin_user_id'),
        ))
    db.session.commit()
    flash('Etiqueta gerada. Baixe o PDF, imprima e poste o pacote.', 'success')
    return redirect(url_for('admin.detalhe_pedido', pedido_id=pedido.id))


@admin_bp.route('/pedidos/<int:pedido_id>/rastreio', methods=['POST'])
@admin_required
def atualizar_rastreio_admin(pedido_id):
    pedido = Pedido.query.filter_by(id=pedido_id).with_for_update().first() or abort(404)
    if not pedido.etiqueta_id:
        flash('Este pedido ainda não possui etiqueta.', 'warning')
        return redirect(url_for('admin.detalhe_pedido', pedido_id=pedido.id))
    try:
        rastreio = MelhorEnvioService.rastreio(pedido.etiqueta_id)
    except MelhorEnvioError as exc:
        db.session.rollback()
        flash(f'Não foi possível atualizar o rastreio: {exc}', 'danger')
        return redirect(url_for('admin.detalhe_pedido', pedido_id=pedido.id))
    pedido.etiqueta_status = rastreio['status']
    if rastreio.get('codigo_rastreio'):
        pedido.codigo_rastreio = rastreio['codigo_rastreio']
        pedido.codigo_rastreamento = rastreio['codigo_rastreio']
    if rastreio['status'] == 'posted' and pedido.status != 'entregue':
        pedido.status = 'enviado'
        pedido.data_envio = pedido.data_envio or datetime.now(timezone.utc)
    elif rastreio['status'] == 'delivered':
        pedido.status = 'entregue'
        pedido.data_entrega = pedido.data_entrega or datetime.now(timezone.utc)
    db.session.commit()
    flash(f"Rastreio atualizado: {rastreio['status']}.", 'success')
    return redirect(url_for('admin.detalhe_pedido', pedido_id=pedido.id))
