# app/api/__init__.py
def register_api_blueprints(app):
    """Registra todos os blueprints da API REST."""
    from app.api.auth import auth_bp
    from app.api.usuario import usuario_bp
    from app.api.produtos import produtos_bp
    from app.api.categorias import categorias_bp
    from app.api.carrinho import carrinho_bp
    from app.api.pedidos import pedidos_bp
    from app.api.cupons import cupons_bp

    blueprints = [
        (auth_bp, '/api/auth'),
        (usuario_bp, '/api/usuario'),
        (produtos_bp, '/api/produtos'),
        (categorias_bp, '/api/categorias'),
        (carrinho_bp, '/api/carrinho'),
        (pedidos_bp, '/api/pedidos'),
        (cupons_bp, '/api/cupons'),
    ]

    for bp, prefix in blueprints:
        app.register_blueprint(bp, url_prefix=prefix)
        app.logger.info(f"  ✓ API Blueprint '{bp.name}' registrado em {prefix}")