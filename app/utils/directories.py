# app/utils/directories.py
import os

def create_directories(app):
    """Cria diretórios necessários para a aplicação."""
    base_dir = os.path.abspath(os.path.dirname(__file__))

    directories = [
        os.path.join(base_dir, '..', 'static', 'uploads'),
        os.path.join(base_dir, '..', 'static', 'uploads', 'products'),
        os.path.join(base_dir, '..', 'static', 'uploads', 'categories'),
        os.path.join(base_dir, '..', 'static', 'uploads', 'users'),
        os.path.join(base_dir, '..', 'logs'),
    ]

    for directory in directories:
        abs_path = os.path.abspath(directory)
        if not os.path.exists(abs_path):
            try:
                os.makedirs(abs_path)
                app.logger.info(f"Diretório criado: {abs_path}")
            except Exception as e:
                app.logger.error(f"Erro ao criar diretório {abs_path}: {e}")