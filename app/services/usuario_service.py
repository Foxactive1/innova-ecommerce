# app/services/usuario_service.py
from app.extensions import db
from app.models.usuario import Usuario
from app.models.endereco import Endereco

class UsuarioService:
    @staticmethod
    def obter_por_id(user_id):
        return Usuario.query.get(user_id)

    @staticmethod
    def atualizar_perfil(user_id, dados):
        """Atualiza dados do perfil do usuário."""
        usuario = Usuario.query.get(user_id)
        if not usuario:
            return None, "Usuário não encontrado"
        
        if 'nome' in dados:
            nome = dados['nome'].strip()
            if len(nome) < 2:
                return None, "Nome deve ter pelo menos 2 caracteres"
            usuario.nome = nome
        
        if 'telefone' in dados:
            usuario.telefone = dados['telefone']
        
        if 'data_nascimento' in dados:
            from datetime import datetime
            if not dados['data_nascimento']:
                usuario.data_nascimento = None
            else:
                try:
                    usuario.data_nascimento = datetime.strptime(
                        dados['data_nascimento'], '%Y-%m-%d'
                    ).date()
                except (TypeError, ValueError):
                    return None, "Data de nascimento inválida (formato YYYY-MM-DD)"
        
        db.session.commit()
        return usuario, None

    @staticmethod
    def alterar_senha(user_id, senha_atual, nova_senha):
        """Altera senha do usuário."""
        usuario = Usuario.query.get(user_id)
        if not usuario:
            return False, "Usuário não encontrado"
        
        if not usuario.check_senha(senha_atual):
            return False, "Senha atual incorreta"
        
        if len(nova_senha) < 8:
            return False, "Nova senha deve ter pelo menos 8 caracteres"
        
        usuario.set_senha(nova_senha)
        db.session.commit()
        return True, "Senha alterada com sucesso"

    @staticmethod
    def listar_enderecos(user_id):
        """Lista endereços do usuário."""
        return Endereco.query.filter_by(usuario_id=user_id).order_by(Endereco.principal.desc()).all()

    @staticmethod
    def adicionar_endereco(user_id, dados):
        """Adiciona novo endereço."""
        # Se for o primeiro endereço, define como principal
        existe_outro = Endereco.query.filter_by(usuario_id=user_id).first() is not None
        
        endereco = Endereco(
            usuario_id=user_id,
            nome=dados.get('nome', 'Principal'),
            cep=dados['cep'],
            logradouro=dados['logradouro'],
            numero=dados['numero'],
            complemento=dados.get('complemento', ''),
            bairro=dados['bairro'],
            cidade=dados['cidade'],
            estado=dados['estado'].upper(),
            principal=not existe_outro  # primeiro endereço é principal
        )
        
        db.session.add(endereco)
        db.session.commit()
        return endereco, None

    @staticmethod
    def atualizar_endereco(user_id, endereco_id, dados):
        """Atualiza endereço existente."""
        endereco = Endereco.query.filter_by(id=endereco_id, usuario_id=user_id).first()
        if not endereco:
            return None, "Endereço não encontrado"
        
        for campo in ['nome', 'cep', 'logradouro', 'numero', 'complemento', 'bairro', 'cidade', 'estado']:
            if campo in dados:
                setattr(endereco, campo, dados[campo])
        
        if 'principal' in dados and dados['principal']:
            # Remove principal de outros endereços
            Endereco.query.filter_by(usuario_id=user_id).update({'principal': False})
            endereco.principal = True
        
        db.session.commit()
        return endereco, None

    @staticmethod
    def excluir_endereco(user_id, endereco_id):
        """Exclui endereço."""
        endereco = Endereco.query.filter_by(id=endereco_id, usuario_id=user_id).first()
        if not endereco:
            return False, "Endereço não encontrado"
        
        era_principal = endereco.principal
        db.session.delete(endereco)
        
        # Se era principal, define outro como principal
        if era_principal:
            novo_principal = Endereco.query.filter_by(usuario_id=user_id).first()
            if novo_principal:
                novo_principal.principal = True
        
        db.session.commit()
        return True, "Endereço excluído com sucesso"