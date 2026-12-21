# create_tables.py
import sys
import os

# Garante que o diretório atual esteja no path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app import create_app
from app.extensions import db

app = create_app()

with app.app_context():
    db.create_all()
    print("✅ Tabelas criadas com sucesso!")