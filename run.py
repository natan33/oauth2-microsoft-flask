"""Ponto de entrada para desenvolvimento local.

Uso: exporte as variáveis (veja .env.example) e rode `python run.py`.
Em produção, sirva com um servidor WSGI (gunicorn, waitress etc.)
atrás de HTTPS — nunca com o servidor de desenvolvimento do Flask.
"""

import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    # Debug desligado por padrão; ligue só localmente com FLASK_DEBUG=1.
    app.run(
        host="127.0.0.1",
        port=int(os.environ.get("PORT", "5000")),
        debug=os.environ.get("FLASK_DEBUG") == "1",
    )
