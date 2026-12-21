# admin.py - Configuração do Painel Administrativo
from flask import render_template, jsonify, redirect, url_for, flash, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from functools import wraps
from database import db


def admin_required_page(f):
    """Decorator para páginas que requerem admin"""
    @wraps(f)
    @jwt_required()
    def decorated_function(*args, **kwargs):
        from models import Usuario
        user_id = get_jwt_identity()
        user = Usuario.query.get(user_id)
        
        if not user or not user.admin:
            flash('Acesso negado. Apenas administradores.', 'danger')
            return redirect(url_for('index'))
        
        return f(*args, **kwargs)
    return decorated_function


def setup_admin(app, db):
    """
    Configuração do painel administrativo do InNovaEcom.
    
    Implementação básica sem dependências extras.
    Para painel completo, instale: pip install flask-admin
    """
    app.logger.info("🔧 Configurando painel administrativo...")
    
    # ==================== DASHBOARD ====================
    
    @app.route('/admin')
    @app.route('/admin/dashboard')
    @admin_required_page
    def admin_dashboard():
        """Dashboard principal do admin"""
        from models import Usuario, Produto, Categoria, Pedido, Cupom
        from sqlalchemy import func
        from datetime import datetime, timedelta
        
        try:
            # Estatísticas gerais
            stats = {
                'total_usuarios': Usuario.query.count(),
                'total_produtos': Produto.query.count(),
                'total_categorias': Categoria.query.count(),
                'total_pedidos': Pedido.query.count(),
                'total_cupons': Cupom.query.count(),
                'usuarios_ativos': Usuario.query.filter_by(ativo=True).count(),
                'produtos_ativos': Produto.query.filter_by(ativo=True).count(),
                'produtos_destaque': Produto.query.filter_by(destaque=True).count(),
            }
            
            # Pedidos recentes (últimos 7 dias)
            data_limite = datetime.utcnow() - timedelta(days=7)
            stats['pedidos_recentes'] = Pedido.query.filter(
                Pedido.data_criacao >= data_limite
            ).count()
            
            # Produtos com estoque baixo
            produtos_baixo_estoque = Produto.query.filter(
                Produto.estoque <= Produto.estoque_minimo,
                Produto.ativo == True
            ).all()
            stats['alertas_estoque'] = len(produtos_baixo_estoque)
            
            # Receita total (simplificado)
            receita_query = db.session.query(
                func.sum(Pedido.valor_total)
            ).filter(
                Pedido.status.in_(['confirmado', 'enviado', 'entregue'])
            ).scalar()
            stats['receita_total'] = float(receita_query or 0)
            
            return render_template('admin/dashboard.html', stats=stats)
            
        except Exception as e:
            app.logger.error(f'Erro no dashboard admin: {e}')
            return jsonify({'error': str(e)}), 500
    
    # ==================== USUÁRIOS ====================
    
    @app.route('/admin/usuarios')
    @admin_required_page
    def admin_usuarios():
        """Lista de usuários"""
        from models import Usuario
        
        try:
            page = request.args.get('page', 1, type=int)
            per_page = 20
            
            usuarios_query = Usuario.query.order_by(Usuario.data_criacao.desc())
            usuarios_paginados = usuarios_query.paginate(
                page=page,
                per_page=per_page,
                error_out=False
            )
            
            return render_template(
                'admin/usuarios.html',
                usuarios=usuarios_paginados.items,
                pagination=usuarios_paginados
            )
            
        except Exception as e:
            app.logger.error(f'Erro ao listar usuários: {e}')
            return jsonify({'error': str(e)}), 500
    
    @app.route('/admin/api/usuarios')
    @admin_required_page
    def admin_api_usuarios():
        """API para listagem de usuários (JSON)"""
        from models import Usuario
        
        try:
            usuarios = Usuario.query.order_by(Usuario.data_criacao.desc()).limit(50).all()
            
            return jsonify({
                'success': True,
                'usuarios': [u.to_dict() for u in usuarios],
                'total': Usuario.query.count()
            })
            
        except Exception as e:
            app.logger.error(f'Erro na API de usuários: {e}')
            return jsonify({'success': False, 'error': str(e)}), 500
    
    # ==================== PRODUTOS ====================
    
    @app.route('/admin/produtos')
    @admin_required_page
    def admin_produtos():
        """Lista de produtos"""
        from models import Produto, Categoria
        
        try:
            page = request.args.get('page', 1, type=int)
            categoria_id = request.args.get('categoria', type=int)
            per_page = 20
            
            produtos_query = Produto.query
            
            if categoria_id:
                produtos_query = produtos_query.filter_by(categoria_id=categoria_id)
            
            produtos_query = produtos_query.order_by(Produto.data_criacao.desc())
            produtos_paginados = produtos_query.paginate(
                page=page,
                per_page=per_page,
                error_out=False
            )
            
            categorias = Categoria.query.order_by(Categoria.nome).all()
            
            return render_template(
                'admin/produtos.html',
                produtos=produtos_paginados.items,
                categorias=categorias,
                pagination=produtos_paginados
            )
            
        except Exception as e:
            app.logger.error(f'Erro ao listar produtos: {e}')
            return jsonify({'error': str(e)}), 500
    
    @app.route('/admin/produtos/estoque-baixo')
    @admin_required_page
    def admin_produtos_estoque_baixo():
        """Produtos com estoque baixo"""
        from models import Produto
        
        try:
            produtos = Produto.query.filter(
                Produto.estoque <= Produto.estoque_minimo,
                Produto.ativo == True
            ).order_by(Produto.estoque).all()
            
            return render_template('admin/estoque_baixo.html', produtos=produtos)
            
        except Exception as e:
            app.logger.error(f'Erro ao buscar produtos com estoque baixo: {e}')
            return jsonify({'error': str(e)}), 500
    
    # ==================== PEDIDOS ====================
    
    @app.route('/admin/pedidos')
    @admin_required_page
    def admin_pedidos():
        """Lista de pedidos"""
        from models import Pedido
        
        try:
            page = request.args.get('page', 1, type=int)
            status = request.args.get('status')
            per_page = 20
            
            pedidos_query = Pedido.query
            
            if status:
                pedidos_query = pedidos_query.filter_by(status=status)
            
            pedidos_query = pedidos_query.order_by(Pedido.data_criacao.desc())
            pedidos_paginados = pedidos_query.paginate(
                page=page,
                per_page=per_page,
                error_out=False
            )
            
            return render_template(
                'admin/pedidos.html',
                pedidos=pedidos_paginados.items,
                pagination=pedidos_paginados
            )
            
        except Exception as e:
            app.logger.error(f'Erro ao listar pedidos: {e}')
            return jsonify({'error': str(e)}), 500
    
    # ==================== CATEGORIAS ====================
    
    @app.route('/admin/categorias')
    @admin_required_page
    def admin_categorias():
        """Lista de categorias"""
        from models import Categoria
        
        try:
            categorias = Categoria.query.order_by(Categoria.ordem).all()
            return render_template('admin/categorias.html', categorias=categorias)
            
        except Exception as e:
            app.logger.error(f'Erro ao listar categorias: {e}')
            return jsonify({'error': str(e)}), 500
    
    # ==================== CUPONS ====================
    
    @app.route('/admin/cupons')
    @admin_required_page
    def admin_cupons():
        """Lista de cupons"""
        from models import Cupom
        from datetime import datetime
        
        try:
            cupons = Cupom.query.order_by(Cupom.data_criacao.desc()).all()
            
            # Verificar validade
            agora = datetime.utcnow()
            for cupom in cupons:
                cupom.valido = (
                    cupom.ativo and
                    cupom.data_inicio <= agora <= cupom.data_fim and
                    (cupom.limite_uso is None or cupom.usos < cupom.limite_uso)
                )
            
            return render_template('admin/cupons.html', cupons=cupons)
            
        except Exception as e:
            app.logger.error(f'Erro ao listar cupons: {e}')
            return jsonify({'error': str(e)}), 500
    
    # ==================== CONFIGURAÇÕES ====================
    
    @app.route('/admin/configuracoes')
    @admin_required_page
    def admin_configuracoes():
        """Configurações do sistema"""
        from models import ConfiguracaoSistema
        
        try:
            configs = ConfiguracaoSistema.query.order_by(ConfiguracaoSistema.chave).all()
            
            # Agrupar por categoria
            configs_agrupadas = {}
            for config in configs:
                categoria = config.chave.split('.')[0]
                if categoria not in configs_agrupadas:
                    configs_agrupadas[categoria] = []
                configs_agrupadas[categoria].append(config)
            
            return render_template(
                'admin/configuracoes.html',
                configs_agrupadas=configs_agrupadas
            )
            
        except Exception as e:
            app.logger.error(f'Erro ao listar configurações: {e}')
            return jsonify({'error': str(e)}), 500
    
    # ==================== RELATÓRIOS ====================
    
    @app.route('/admin/relatorios')
    @admin_required_page
    def admin_relatorios():
        """Página de relatórios"""
        from models import Pedido, Produto
        from sqlalchemy import func
        from datetime import datetime, timedelta
        
        try:
            # Vendas por período
            hoje = datetime.utcnow()
            inicio_mes = hoje.replace(day=1)
            
            vendas_mes = db.session.query(
                func.count(Pedido.id),
                func.sum(Pedido.valor_total)
            ).filter(
                Pedido.data_criacao >= inicio_mes,
                Pedido.status.in_(['confirmado', 'enviado', 'entregue'])
            ).first()
            
            # Produtos mais vendidos
            produtos_populares = db.session.query(
                Produto.nome,
                func.sum(Pedido.itens).label('total_vendido')
            ).join(
                Pedido
            ).group_by(
                Produto.id
            ).order_by(
                func.sum(Pedido.itens).desc()
            ).limit(10).all()
            
            relatorios = {
                'vendas_mes': {
                    'quantidade': vendas_mes[0] or 0,
                    'valor': float(vendas_mes[1] or 0)
                },
                'produtos_populares': [
                    {'nome': p[0], 'quantidade': p[1]} 
                    for p in produtos_populares
                ]
            }
            
            return render_template('admin/relatorios.html', relatorios=relatorios)
            
        except Exception as e:
            app.logger.error(f'Erro ao gerar relatórios: {e}')
            return jsonify({'error': str(e)}), 500
    
    app.logger.info("✅ Painel administrativo configurado com sucesso")
    
    # ==================== FLASK-ADMIN (OPCIONAL) ====================
    """
    Para implementação completa com Flask-Admin, descomente e instale:
    pip install flask-admin
    
    try:
        from flask_admin import Admin
        from flask_admin.contrib.sqla import ModelView
        from flask_admin.menu import MenuLink
        
        admin = Admin(
            app,
            name='InNovaEcom Admin',
            template_mode='bootstrap4',
            base_template='admin/custom_base.html'
        )
        
        from models import Usuario, Produto, Categoria, Pedido, Cupom
        
        # Views customizadas
        class SecureModelView(ModelView):
            def is_accessible(self):
                from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity
                try:
                    verify_jwt_in_request()
                    user_id = get_jwt_identity()
                    user = Usuario.query.get(user_id)
                    return user and user.admin
                except:
                    return False
            
            def inaccessible_callback(self, name, **kwargs):
                return redirect(url_for('login_page'))
        
        class UsuarioAdminView(SecureModelView):
            column_list = ['id', 'nome', 'email', 'admin', 'ativo', 'data_criacao']
            column_searchable_list = ['nome', 'email', 'cpf']
            column_filters = ['admin', 'ativo', 'email_verificado']
            column_exclude_list = ['senha_hash']
            form_excluded_columns = ['senha_hash', 'pedidos']
        
        class ProdutoAdminView(SecureModelView):
            column_list = ['id', 'nome', 'preco', 'estoque', 'ativo', 'destaque']
            column_searchable_list = ['nome', 'sku', 'tags']
            column_filters = ['categoria', 'ativo', 'destaque', 'marca']
            form_excluded_columns = ['data_criacao', 'data_atualizacao']
        
        # Adicionar views
        admin.add_view(UsuarioAdminView(Usuario, db.session, name='Usuários'))
        admin.add_view(ProdutoAdminView(Produto, db.session, name='Produtos'))
        admin.add_view(SecureModelView(Categoria, db.session, name='Categorias'))
        admin.add_view(SecureModelView(Pedido, db.session, name='Pedidos'))
        admin.add_view(SecureModelView(Cupom, db.session, name='Cupons'))
        
        # Links personalizados
        admin.add_link(MenuLink(name='Voltar ao Site', url='/'))
        admin.add_link(MenuLink(name='Relatórios', url='/admin/relatorios'))
        
        app.logger.info("✅ Flask-Admin configurado com sucesso")
        
    except ImportError:
        app.logger.warning("⚠️ Flask-Admin não instalado. Use: pip install flask-admin")
    except Exception as e:
        app.logger.error(f"❌ Erro ao configurar Flask-Admin: {e}")
    """