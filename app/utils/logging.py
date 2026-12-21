# app/utils/logging.py
import os
import logging
from logging.handlers import RotatingFileHandler

def setup_logging(app):
    """Configura sistema de logging para a aplicação."""
    log_level = app.config.get('LOG_LEVEL', 'INFO').upper()
    log_file = app.config.get('LOG_FILE', 'app.log')
    log_dir = 'logs'

    if not os.path.exists(log_dir):
        os.makedirs(log_dir)

    log_path = os.path.join(log_dir, log_file)

    # Formato do log
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s'
    )

    # File handler com rotação
    file_handler = RotatingFileHandler(
        log_path,
        maxBytes=10 * 1024 * 1024,  # 10 MB
        backupCount=10
    )
    file_handler.setLevel(log_level)
    file_handler.setFormatter(formatter)

    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    console_handler.setFormatter(formatter)

    # Adicionar handlers ao logger da aplicação
    app.logger.addHandler(file_handler)
    app.logger.addHandler(console_handler)
    app.logger.setLevel(log_level)

    # Configurar logger do SQLAlchemy
    if app.config.get('SQLALCHEMY_ECHO', False):
        logging.getLogger('sqlalchemy.engine').setLevel(logging.INFO)

    app.logger.info("Sistema de logging configurado")