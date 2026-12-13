"""Rotas de autenticação com Microsoft Entra ID via MSAL.

Fluxo usado: authorization code com PKCE. A MSAL gera e valida
``state``, ``nonce`` e o ``code_verifier``/``code_challenge`` do PKCE;
a aplicação só guarda o fluxo em andamento na sessão do servidor
(cookie assinado) e confere o retorno.
"""

from __future__ import annotations

from functools import wraps
from urllib.parse import urlparse

import msal
from flask import (
    Flask,
    abort,
    current_app,
    redirect,
    render_template_string,
    request,
    session,
    url_for,
)

# Permissões delegadas mínimas: identidade básica do usuário logado.
# "openid" e "profile" são adicionados automaticamente pela MSAL.
ESCOPOS = ["User.Read"]

PAGINA_HOME = """
<!doctype html>
<html lang="pt-BR">
<head><meta charset="utf-8"><title>Login com Microsoft — exemplo</title></head>
<body>
  <h1>Login com Microsoft Entra ID</h1>
  <p>Exemplo de OAuth2/OIDC (authorization code + PKCE) com Flask e MSAL.</p>
  {% if usuario %}
    <p>Você está logado como <strong>{{ usuario.get("name") or usuario.get("preferred_username") }}</strong>.</p>
    <p><a href="{{ url_for('perfil') }}">Ver meu perfil</a> ·
       <a href="{{ url_for('logout') }}">Sair</a></p>
  {% else %}
    <p><a href="{{ url_for('login') }}">Entrar com a conta Microsoft</a></p>
  {% endif %}
</body>
</html>
"""

PAGINA_PERFIL = """
<!doctype html>
<html lang="pt-BR">
<head><meta charset="utf-8"><title>Meu perfil</title></head>
<body>
  <h1>Meu perfil</h1>
  <p>Claims básicas retornadas pelo Microsoft Entra ID:</p>
  <ul>
    <li><strong>Nome:</strong> {{ usuario.get("name", "—") }}</li>
    <li><strong>Usuário:</strong> {{ usuario.get("preferred_username", "—") }}</li>
    <li><strong>ID do usuário (oid):</strong> {{ usuario.get("oid", "—") }}</li>
    <li><strong>ID do tenant (tid):</strong> {{ usuario.get("tid", "—") }}</li>
  </ul>
  <p><a href="{{ url_for('home') }}">Voltar</a> ·
     <a href="{{ url_for('logout') }}">Sair</a></p>
</body>
</html>
"""


def criar_msal_app(app: Flask) -> msal.ConfidentialClientApplication:
    """Cliente confidencial da MSAL a partir da configuração do ambiente."""
    autoridade = f"https://login.microsoftonline.com/{app.config['TENANT_ID']}"
    return msal.ConfidentialClientApplication(
        client_id=app.config["CLIENT_ID"],
        client_credential=app.config["CLIENT_SECRET"],
        authority=autoridade,
    )


def _msal() -> msal.ConfidentialClientApplication:
    return current_app.extensions["msal_app"]


def login_obrigatorio(view):
    @wraps(view)
    def embrulho(*args, **kwargs):
        if not session.get("usuario"):
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return embrulho


def registrar_rotas(app: Flask) -> None:
    @app.route("/")
    def home():
        return render_template_string(PAGINA_HOME, usuario=session.get("usuario"))

    @app.route("/login")
    def login():
        # initiate_auth_code_flow gera state, nonce e o par PKCE
        # (code_verifier/code_challenge) e devolve a URL de autorização.
        fluxo = _msal().initiate_auth_code_flow(
            scopes=ESCOPOS,
            redirect_uri=current_app.config["REDIRECT_URI"],
        )
        session["fluxo_auth"] = fluxo
        return redirect(fluxo["auth_uri"])

    @app.route("/auth/callback")
    def callback():
        fluxo = session.pop("fluxo_auth", None)
        if not fluxo:
            abort(400, "Fluxo de login não encontrado na sessão. Tente de novo.")

        # A MSAL valida state/nonce/PKCE e troca o código por tokens.
        resultado = _msal().acquire_token_by_auth_code_flow(
            fluxo, dict(request.args)
        )
        if "error" in resultado:
            abort(
                401,
                "Falha no login: "
                + resultado.get("error_description", resultado["error"]),
            )

        claims = resultado.get("id_token_claims") or {}
        # Guardamos só as claims básicas de identidade na sessão.
        session["usuario"] = {
            chave: claims.get(chave)
            for chave in ("name", "preferred_username", "oid", "tid")
        }
        return redirect(url_for("perfil"))

    @app.route("/perfil")
    @login_obrigatorio
    def perfil():
        return render_template_string(PAGINA_PERFIL, usuario=session["usuario"])

    @app.route("/logout")
    def logout():
        session.clear()
        return redirect(url_for("home"))

    @app.before_request
    def _garantir_redirect_uri_configurado():
        # Aviso cedo (só em log) se o REDIRECT_URI não apontar para o
        # callback desta aplicação — erro comum de configuração.
        caminho = urlparse(current_app.config["REDIRECT_URI"]).path
        if caminho and not caminho.endswith("/auth/callback"):
            current_app.logger.warning(
                "REDIRECT_URI não termina em /auth/callback; confira o "
                "registro do app no portal Azure."
            )
