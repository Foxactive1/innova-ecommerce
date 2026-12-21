# Em um terminal Python interativo
from app import create_app
from database import db
from models import Usuario

app = create_app()
with app.app_context():
    admin = Usuario(
        nome="Admin",
        email="innovaideia2023@gmail.com",
        admin=True
    )
    admin.set_senha("84151200Di@@@@")
    db.session.add(admin)
    db.session.commit()