# app/api/helpers.py
from flask import jsonify
from datetime import datetime, timezone

def api_response(success=True, message="", data=None, status_code=200):
    """Resposta padronizada para a API."""
    response = {
        'success': success,
        'message': message,
        'data': data if data is not None else {},
        'timestamp': datetime.now(timezone.utc).isoformat()
    }
    return jsonify(response), status_code