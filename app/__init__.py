"""Aplicação Flask de exemplo: login com Microsoft Entra ID (Azure AD).

Tutorial de OAuth2/OIDC usando o fluxo authorization code com PKCE,
através da biblioteca oficial da Microsoft (MSAL for Python).
"""

from __future__ import annotations

import os
from typing import Callable, Optional

from flask import Flask

from .auth import criar_msal_app, registrar_rotas

VARIAVEIS_OBRIGATORIAS = (
    "CLIENT_ID",
    "CLIENT_SECRET",
    "TENANT_ID",
    "REDIRECT_URI",
    "FLASK_SECRET_KEY",
)


def _carregar_configuracao(app: Flask) -> None:
    """Lê a configuração somente de variáveis de ambiente.

    Falha de forma clara, listando o que falta, em vez de subir com
    valores padrão inseguros.
    """
    faltando = [nome for nome in VARIAVEIS_OBRIGATORIAS if not os.environ.get(nome)]
    if faltando:
        raise RuntimeError(
            "Variáveis de ambiente obrigatórias ausentes: "
            + ", ".join(faltando)
            + ". Copie .env.example para .env, preencha os valores e "
            "exporte as variáveis antes de iniciar (veja o README)."
        )

    app.config.update(
        CLIENT_ID=os.environ["CLIENT_ID"],
        CLIENT_SECRET=os.environ["CLIENT_SECRET"],
        TENANT_ID=os.environ["TENANT_ID"],
        REDIRECT_URI=os.environ["REDIRECT_URI"],
        SECRET_KEY=os.environ["FLASK_SECRET_KEY"],
        # Cookie de sessão seguro por padrão; SESSION_COOKIE_SECURE só
        # deve ser desligado em desenvolvimento local via http://localhost.
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE", "1") == "1",
    )


def create_app(msal_factory: Optional[Callable[[Flask], object]] = None) -> Flask:
    """Cria a aplicação.

    ``msal_factory`` permite injetar um cliente MSAL falso nos testes,
    sem rede e sem credencial real.
    """
    app = Flask(__name__)
    _carregar_configuracao(app)

    fabrica = msal_factory or criar_msal_app
    app.extensions["msal_app"] = fabrica(app)

    registrar_rotas(app)
    return app
