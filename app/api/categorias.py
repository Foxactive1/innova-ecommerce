# app/api/categorias.py
from flask import Blueprint
from app.api.helpers import api_response
from app.services.categoria_service import CategoriaService

categorias_bp = Blueprint('categorias', __name__)

@categorias_bp.route('/', methods=['GET'])
def listar_categorias():
    categorias = CategoriaService.listar(ativas=True)
    return api_response(True, "Categorias carregadas", [c.to_dict() for c in categorias])

@categorias_bp.route('/<int:categoria_id>', methods=['GET'])
def obter_categoria(categoria_id):
    categoria = CategoriaService.obter_por_id(categoria_id)
    if not categoria or not categoria.ativa:
        return api_response(False, "Categoria não encontrada", status_code=404)
    return api_response(True, "Categoria carregada", categoria.to_dict())

@categorias_bp.route('/slug/<slug>', methods=['GET'])
def obter_categoria_por_slug(slug):
    categoria = CategoriaService.obter_com_produtos(slug)
    if not categoria:
        return api_response(False, "Categoria não encontrada", status_code=404)
    data = categoria.to_dict()
    data['produtos'] = [p.to_dict() for p in categoria.produtos_ativos]
    return api_response(True, "Categoria carregada", data)