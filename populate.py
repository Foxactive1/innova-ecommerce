from app import create_app, criar_dados_exemplo
from models import db

app = create_app()

with app.app_context():
    db.create_all()  # cria as tabelas
    criar_dados_exemplo()  # insere dados fictícios