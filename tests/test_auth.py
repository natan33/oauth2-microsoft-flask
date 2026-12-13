"""Testes offline do fluxo de login, com cliente MSAL falso.

Nenhum teste acessa a rede nem usa credencial real: a fábrica do
cliente MSAL é substituída por um dublê que imita as duas chamadas
que a aplicação faz.
"""

import os

import pytest

# Configuração fictícia só para os testes (valores inventados).
os.environ.setdefault("CLIENT_ID", "cliente-de-teste")
os.environ.setdefault("CLIENT_SECRET", "segredo-de-teste")
os.environ.setdefault("TENANT_ID", "tenant-de-teste")
os.environ.setdefault("REDIRECT_URI", "http://localhost:5000/auth/callback")
os.environ.setdefault("FLASK_SECRET_KEY", "chave-de-teste")
os.environ.setdefault("SESSION_COOKIE_SECURE", "0")

from app import create_app  # noqa: E402


class MsalFalso:
    """Imita initiate_auth_code_flow e acquire_token_by_auth_code_flow."""

    def __init__(self, resultado=None):
        self.resultado = resultado or {
            "id_token_claims": {
                "name": "Usuária de Teste",
                "preferred_username": "teste@exemplo.com",
                "oid": "oid-de-teste",
                "tid": "tid-de-teste",
            }
        }
        self.fluxo_recebido = None
        self.resposta_recebida = None

    def initiate_auth_code_flow(self, scopes, redirect_uri):
        assert scopes == ["User.Read"]
        assert redirect_uri.endswith("/auth/callback")
        return {
            "auth_uri": "https://login.microsoftonline.com/fake/authorize?state=abc",
            "state": "abc",
            "nonce": "nonce-de-teste",
            "code_verifier": "verifier-de-teste",
        }

    def acquire_token_by_auth_code_flow(self, fluxo, resposta):
        self.fluxo_recebido = fluxo
        self.resposta_recebida = resposta
        return self.resultado


@pytest.fixture()
def cliente():
    msal_falso = MsalFalso()
    app = create_app(msal_factory=lambda _app: msal_falso)
    app.config["TESTING"] = True
    with app.test_client() as test_client:
        test_client.msal_falso = msal_falso
        yield test_client


def test_home_sem_login_mostra_link_de_entrada(cliente):
    resposta = cliente.get("/")
    assert resposta.status_code == 200
    assert "Entrar com a conta Microsoft" in resposta.get_data(as_text=True)


def test_perfil_exige_login(cliente):
    resposta = cliente.get("/perfil")
    assert resposta.status_code == 302
    assert "/login" in resposta.headers["Location"]


def test_login_redireciona_para_microsoft(cliente):
    resposta = cliente.get("/login")
    assert resposta.status_code == 302
    assert resposta.headers["Location"].startswith(
        "https://login.microsoftonline.com/"
    )


def test_callback_completa_login_e_mostra_perfil(cliente):
    cliente.get("/login")
    resposta = cliente.get("/auth/callback?code=codigo-falso&state=abc")
    assert resposta.status_code == 302
    assert "/perfil" in resposta.headers["Location"]
    # O fluxo guardado na sessão foi entregue à MSAL para validação.
    assert cliente.msal_falso.fluxo_recebido["state"] == "abc"
    assert cliente.msal_falso.resposta_recebida["code"] == "codigo-falso"

    perfil = cliente.get("/perfil")
    assert perfil.status_code == 200
    texto = perfil.get_data(as_text=True)
    assert "Usuária de Teste" in texto
    assert "teste@exemplo.com" in texto


def test_callback_sem_fluxo_na_sessao_falha(cliente):
    resposta = cliente.get("/auth/callback?code=x&state=y")
    assert resposta.status_code == 400


def test_callback_com_erro_da_microsoft_falha():
    msal_falso = MsalFalso(
        resultado={"error": "invalid_grant", "error_description": "código expirado"}
    )
    app = create_app(msal_factory=lambda _app: msal_falso)
    app.config["TESTING"] = True
    with app.test_client() as test_client:
        test_client.get("/login")
        resposta = test_client.get("/auth/callback?code=x&state=abc")
        assert resposta.status_code == 401


def test_logout_limpa_sessao(cliente):
    cliente.get("/login")
    cliente.get("/auth/callback?code=codigo-falso&state=abc")
    assert cliente.get("/perfil").status_code == 200
    cliente.get("/logout")
    resposta = cliente.get("/perfil")
    assert resposta.status_code == 302
    assert "/login" in resposta.headers["Location"]


def test_configuracao_ausente_falha_claro(monkeypatch):
    monkeypatch.delenv("CLIENT_SECRET", raising=False)
    with pytest.raises(RuntimeError, match="CLIENT_SECRET"):
        create_app(msal_factory=lambda _app: MsalFalso())
