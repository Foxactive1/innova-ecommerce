# app/services/__init__.py
from app.services.auth_service import AuthService
from app.services.usuario_service import UsuarioService
from app.services.produto_service import ProdutoService
from app.services.categoria_service import CategoriaService
from app.services.carrinho_service import CarrinhoService
from app.services.pedido_service import PedidoService
from app.services.cupom_service import CupomService
from app.services.admin_service import AdminService
from app.services.frete_service import FreteService

__all__ = [
    'AuthService',
    'UsuarioService',
    'ProdutoService',
    'CategoriaService',
    'CarrinhoService',
    'PedidoService',
    'CupomService',
    'AdminService',
    'FreteService',
]