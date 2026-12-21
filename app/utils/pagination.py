# app/utils/pagination.py
from flask import request, url_for

def paginate_query(query, schema=None):
    """
    Aplica paginação a uma consulta SQLAlchemy.
    Retorna dicionário com itens e metadados de paginação.
    """
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    per_page = min(per_page, 100)  # Limite máximo de 100 por página

    paginated = query.paginate(page=page, per_page=per_page, error_out=False)

    items = paginated.items
    if schema:
        items = [schema.dump(item) for item in items]

    return {
        'items': items,
        'total': paginated.total,
        'page': paginated.page,
        'per_page': paginated.per_page,
        'pages': paginated.pages,
        'has_prev': paginated.has_prev,
        'has_next': paginated.has_next,
        'prev_num': paginated.prev_num,
        'next_num': paginated.next_num,
    }