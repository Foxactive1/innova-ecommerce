"""Envio de e-mails transacionais (verificação de conta e recuperação de senha).

O envio é sempre *best-effort*: falha ou ausência de configuração SMTP nunca
derruba cadastro, login ou os endpoints de solicitação — apenas é registrada
em log. Tokens e links nunca são logados fora do modo de desenvolvimento.
"""

import html

from flask import current_app, has_request_context, request
from flask_mail import Message

from app.extensions import mail


class EmailService:
    @staticmethod
    def _mail_configured():
        config = current_app.config
        if config.get("MAIL_SUPPRESS_SEND"):
            return True
        return bool(config.get("MAIL_USERNAME") and config.get("MAIL_PASSWORD"))

    @staticmethod
    def _base_url():
        configured = (current_app.config.get("PUBLIC_BASE_URL") or "").strip()
        producao = current_app.config.get("ENV") == "production"
        if configured:
            if configured.startswith("https://") or (
                configured.startswith("http://") and not producao
            ):
                return configured.rstrip("/")
            current_app.logger.error(
                "PUBLIC_BASE_URL inválida para o ambiente (produção exige "
                "https://); link de e-mail não será gerado."
            )
            return None
        if producao:
            # Nunca montar link com o Host da requisição em produção:
            # Host forjado vazaria o token de recuperação/verificação.
            current_app.logger.error(
                "PUBLIC_BASE_URL não configurada em produção; "
                "e-mail com link não será enviado."
            )
            return None
        if has_request_context():
            return request.host_url.rstrip("/")
        return ""

    @classmethod
    def build_link(cls, path):
        base = cls._base_url()
        if base is None:
            return None
        return f"{base}{path}"

    @classmethod
    def _send(cls, *, recipient, subject, text_body, html_body, dev_link=None):
        if not cls._mail_configured():
            current_app.logger.warning(
                "E-mail transacional não configurado (MAIL_USERNAME/MAIL_PASSWORD); "
                "mensagem para %s não enviada.", recipient,
            )
            if current_app.debug and dev_link:
                current_app.logger.info("[dev] Link que seria enviado: %s", dev_link)
            return False
        message = Message(
            subject=subject,
            recipients=[recipient],
            body=text_body,
            html=html_body,
            sender=current_app.config.get("MAIL_DEFAULT_SENDER") or None,
        )
        try:
            mail.send(message)
        except Exception:
            current_app.logger.exception(
                "Falha ao enviar e-mail transacional para %s.", recipient
            )
            return False
        return True

    @classmethod
    def enviar_verificacao(cls, usuario, token):
        link = cls.build_link(f"/verificar-email/{token}")
        if link is None:
            return False
        horas = max(1, int(current_app.config.get(
            "EMAIL_VERIFICATION_TOKEN_MAX_AGE", 48 * 3600
        )) // 3600)
        nome = html.escape(usuario.nome or "")
        text = (
            f"Olá, {usuario.nome}!\n\n"
            "Confirme seu e-mail para concluir o cadastro no InNovaEcom:\n"
            f"{link}\n\n"
            f"O link vale por {horas} horas. Se você não criou esta conta, "
            "ignore esta mensagem."
        )
        html_body = (
            f"<p>Olá, {nome}!</p>"
            "<p>Confirme seu e-mail para concluir o cadastro no InNovaEcom:</p>"
            f'<p><a href="{html.escape(link, quote=True)}">Confirmar meu e-mail</a></p>'
            f"<p>O link vale por {horas} horas. Se você não criou esta conta, "
            "ignore esta mensagem.</p>"
        )
        return cls._send(
            recipient=usuario.email,
            subject="Confirme seu e-mail - InNovaEcom",
            text_body=text,
            html_body=html_body,
            dev_link=link,
        )

    @classmethod
    def enviar_recuperacao_senha(cls, usuario, token):
        link = cls.build_link(f"/redefinir-senha/{token}")
        if link is None:
            return False
        minutos = max(1, int(current_app.config.get(
            "PASSWORD_RESET_TOKEN_MAX_AGE", 3600
        )) // 60)
        nome = html.escape(usuario.nome or "")
        text = (
            f"Olá, {usuario.nome}!\n\n"
            "Recebemos um pedido para redefinir a senha da sua conta InNovaEcom:\n"
            f"{link}\n\n"
            f"O link vale por {minutos} minutos e só pode ser usado uma vez. "
            "Se você não fez esse pedido, ignore esta mensagem e sua senha "
            "continua a mesma."
        )
        html_body = (
            f"<p>Olá, {nome}!</p>"
            "<p>Recebemos um pedido para redefinir a senha da sua conta InNovaEcom:</p>"
            f'<p><a href="{html.escape(link, quote=True)}">Redefinir minha senha</a></p>'
            f"<p>O link vale por {minutos} minutos e só pode ser usado uma vez. "
            "Se você não fez esse pedido, ignore esta mensagem e sua senha "
            "continua a mesma.</p>"
        )
        return cls._send(
            recipient=usuario.email,
            subject="Redefinição de senha - InNovaEcom",
            text_body=text,
            html_body=html_body,
            dev_link=link,
        )
