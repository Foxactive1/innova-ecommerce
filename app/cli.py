# app/cli.py
def register_commands(app):
    @app.cli.command('clear-cache')
    def clear_cache():
        """Limpa o cache da aplicação."""
        from app.extensions import cache
        cache.clear()
        print("✅ Cache limpo com sucesso")

    @app.cli.command('list-routes')
    def list_routes():
        """Lista todas as rotas registradas."""
        print("\n📍 Rotas disponíveis:")
        for rule in app.url_map.iter_rules():
            methods = ','.join(sorted(rule.methods - {'HEAD', 'OPTIONS'}))
            print(f"{methods:15s} {rule.rule}")

    @app.cli.command('create-db')
    def create_db():
        """Cria todas as tabelas do banco de dados."""
        from app.extensions import db
        db.create_all()
        print("✅ Tabelas criadas com sucesso")

    @app.cli.command('seed-db')
    def seed_db():
        """Insere dados iniciais no banco de dados."""
        from app.extensions import db
        from app.models.categoria import Categoria
        from app.models.configuracao_sistema import ConfiguracaoSistema

        categorias = [
            ('Eletrônicos', 'eletronicos'),
            ('Moda', 'moda'),
            ('Casa', 'casa'),
            ('Esportes', 'esportes'),
        ]
        for nome, slug in categorias:
            if not Categoria.query.filter_by(slug=slug).first():
                db.session.add(Categoria(nome=nome, slug=slug, ativa=True))

        configs = [
            ('frete.valor_fixo', '15.00', 'float', 'Valor fixo do frete'),
            ('frete.gratis_acima_de', '200.00', 'float', 'Valor mínimo para frete grátis'),
        ]
        for chave, valor, tipo, desc in configs:
            if not ConfiguracaoSistema.query.filter_by(chave=chave).first():
                db.session.add(ConfiguracaoSistema(
                    chave=chave, valor=valor, tipo=tipo, descricao=desc
                ))

        db.session.commit()
        print("✅ Dados iniciais inseridos")