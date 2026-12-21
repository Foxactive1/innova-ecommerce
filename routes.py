# routes.py - Registro LIMPO de Blueprints (JWT ONLY)

# =============================================================

# InNovaEcom | InNovaIdeia Mode

# Arquivo CORRIGIDO para controllers.py refatorado

# =============================================================

from typing import Iterable, Tuple
from flask import Flask


def register_blueprints(app: Flask) -> None:
    """Registra todos os blueprints da aplicação."""
    app.logger.info("📋 Registrando blueprints (modo produção)...")

    # Import direto e explícito (fail fast)
    from controllers import (
        auth_blueprint,
        produtos_blueprint,
        categorias_blueprint,
        cupons_blueprint,
        usuario_blueprint,
        pedidos_blueprint,
        carrinho_blueprint,
    )

    # Importar blueprints adicionais
    from controllers_adicionais import api_extras

    blueprints: Iterable[Tuple[object, str, str]] = [
        (auth_blueprint, '/api/auth', 'Auth'),
        (produtos_blueprint, '/api/produtos', 'Produtos'),
        (categorias_blueprint, '/api/categorias', 'Categorias'),
        (cupons_blueprint, '/api/cupons', 'Cupons'),
        (usuario_blueprint, '/api/usuario', 'Usuário'),
        (pedidos_blueprint, '/api/pedidos', 'Pedidos'),
        (carrinho_blueprint, '/api/carrinho', 'Carrinho'),
        (api_extras, '/api', 'Extras'),
    ]

    for blueprint, prefix, nome in blueprints:
        app.register_blueprint(blueprint, url_prefix=prefix)
        app.logger.info(f"  ✓ {nome}: {prefix}")

    app.logger.info("✅ Blueprints registrados com sucesso")


# =============================================================

# DEBUG OPCIONAL

# =============================================================

def list_registered_blueprints(app: Flask) -> None:
    """Lista os blueprints registrados."""
    app.logger.info("\n📍 Blueprints Registrados:")
    for name, bp in app.blueprints.items():
        app.logger.info(f"  • {name}: {bp.url_prefix}")


def list_available_routes(app: Flask) -> None:
    """Lista todas as rotas disponíveis."""
    app.logger.info("\n🛣️  Rotas Disponíveis:")
    for rule in app.url_map.iter_rules():
        methods = ', '.join(sorted(rule.methods - {'HEAD', 'OPTIONS'}))
        app.logger.info(f"{methods:15s} {rule.rule}")