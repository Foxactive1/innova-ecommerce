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

    @app.cli.command("create-admin")
    def create_admin():
        """Cria ou promove uma conta administrativa de forma interativa."""
        import click
        from app.extensions import db
        from app.models.usuario import Usuario
        from app.utils.validators import validate_email, validate_password_strength

        email = click.prompt("Email do administrador").strip().lower()
        if not validate_email(email):
            raise click.ClickException("Formato de email inválido.")

        usuario = Usuario.query.filter_by(email=email).first()
        nome = click.prompt("Nome do administrador", default=(usuario.nome if usuario else "Administrador"))
        senha = click.prompt("Senha (mínimo 8 caracteres)", hide_input=True, confirmation_prompt=True)
        senha_valida, mensagem = validate_password_strength(senha)
        if not senha_valida:
            raise click.ClickException(mensagem)

        if usuario is None:
            usuario = Usuario(nome=nome.strip(), email=email, email_verificado=True)
            db.session.add(usuario)
        usuario.admin = True
        usuario.ativo = True
        usuario.email_verificado = True
        usuario.set_senha(senha)
        db.session.commit()
        click.echo("Conta administrativa criada/atualizada com sucesso.")

    @app.cli.command("expirar-pedidos")
    def expirar_pedidos():
        """Cancela pedidos não pagos vencidos e libera estoque/cupom.

        Prazo: PEDIDO_EXPIRACAO_HORAS (default 24). Agende via cron onde
        houver shell; no Render free (sem shell/cron) a expiração
        oportunista no checkout/dashboard cobre o piloto.
        """
        import click
        from app.services.pedido_service import PedidoService

        total = PedidoService.expirar_pedidos(limite=500)
        click.echo(f"Pedidos expirados: {total}")


    import click as _click

    @app.cli.command("aplicar-migrations")
    @_click.option("--dry-run", is_flag=True,
                   help="Lista as migrations pendentes sem aplicar.")
    @_click.option("--diretorio", default=None,
                   help="Pasta das migrations (default: migrations/manual/).")
    def aplicar_migrations_cmd(dry_run, diretorio):
        """Aplica migrations SQL pendentes de migrations/manual/.

        Roda no boot (Start Command), antes do gunicorn. Falha em
        qualquer migration interrompe o boot (exit != 0) para não subir
        código sem o schema correspondente. Ver docs/migrations.md.
        """
        from app.migrations_runner import MigrationError, aplicar_migrations

        try:
            aplicar_migrations(diretorio=diretorio, dry_run=dry_run,
                               echo=_click.echo)
        except MigrationError as exc:
            raise _click.ClickException(str(exc))
