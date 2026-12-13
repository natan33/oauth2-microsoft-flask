# oauth2-microsoft-flask

Tutorial em Flask de **login com conta Microsoft** usando OAuth2/OIDC
(Microsoft Entra ID, o antigo Azure AD), com o fluxo
**authorization code + PKCE** através da biblioteca oficial da
Microsoft, a [MSAL for Python](https://github.com/AzureAD/microsoft-authentication-library-for-python).

> Por que MSAL e não Authlib? As duas são boas. Para um tutorial
> focado na Microsoft, a MSAL é mais didática: é a biblioteca oficial,
> já gera e valida `state`, `nonce` e o PKCE, e o código fica curto —
> dá para ler o fluxo inteiro em um arquivo (`app/auth.py`). Authlib
> vale mais a pena quando você precisa falar com vários provedores
> diferentes usando a mesma interface.

## O fluxo, em palavras simples

1. Você clica em **Entrar** e a aplicação te manda para a página de
   login da Microsoft (a senha nunca passa por esta aplicação).
2. A Microsoft confirma quem você é e devolve o navegador para
   `/auth/callback` com um **código temporário**.
3. No servidor, a aplicação troca esse código por tokens direto com a
   Microsoft, provando que é ela mesma (segredo do cliente + PKCE).
4. Com a identidade confirmada, a aplicação guarda só as informações
   básicas (nome, usuário, IDs) na sessão e libera a página `/perfil`.

## Pré-requisitos

- Python 3.10 ou mais novo
- Uma conta com acesso ao [portal Azure](https://portal.azure.com)
  para registrar o aplicativo (pode ser um tenant de desenvolvedor
  gratuito do Microsoft 365 / Entra ID)

## 1. Registrar o app no portal Azure

1. No portal, abra **Microsoft Entra ID → Registros de aplicativo →
   Novo registro**.
2. Dê um nome (ex.: `oauth2-microsoft-flask`) e escolha quem pode
   entrar. Para testar só com a sua conta/organização, a opção
   **"Somente contas neste diretório organizacional"** é a mais restrita.
3. Em **URI de redirecionamento**, escolha a plataforma **Web** e
   informe exatamente:
   `http://localhost:5000/auth/callback`
   (em produção, troque pelo seu domínio com HTTPS — o valor precisa
   ser idêntico ao `REDIRECT_URI` da aplicação).
4. Depois de criar, anote na página **Visão geral**:
   - **ID do aplicativo (cliente)** → será o `CLIENT_ID`
   - **ID do diretório (tenant)** → será o `TENANT_ID`
5. Em **Certificados e segredos → Novo segredo do cliente**, crie um
   segredo e copie o **valor** na hora (ele só aparece uma vez) →
   será o `CLIENT_SECRET`.
6. Em **Permissões de API**, confira se existe a permissão delegada
   **Microsoft Graph → User.Read** (geralmente já vem). É a única que
   este tutorial usa: identidade básica de quem fez login. Não peça
   permissões além do necessário.

## 2. Configurar as variáveis de ambiente

A aplicação lê tudo do ambiente e **falha ao iniciar** se faltar
alguma variável — sem valores padrão escondidos no código.

```bash
cp .env.example .env
# edite o .env com os valores do seu registro
set -a; source .env; set +a
```

| Variável | O que é |
|---|---|
| `CLIENT_ID` | ID do aplicativo registrado no portal |
| `CLIENT_SECRET` | Segredo do cliente gerado no portal |
| `TENANT_ID` | ID do diretório (tenant) |
| `REDIRECT_URI` | Idêntico ao URI registrado, terminando em `/auth/callback` |
| `FLASK_SECRET_KEY` | Chave aleatória para assinar o cookie de sessão |
| `FLASK_DEBUG` | Opcional. `1` liga o debug — só em desenvolvimento local |
| `SESSION_COOKIE_SECURE` | Opcional. `0` apenas para testar em `http://localhost` sem HTTPS |
| `PORT` | Opcional. Porta local (padrão `5000`) |

Gere a `FLASK_SECRET_KEY` com:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

## 3. Rodar

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

Abra <http://localhost:5000>, clique em **Entrar com a conta
Microsoft**, faça login e você cai em `/perfil` com suas informações
básicas. **Sair** limpa a sessão local.

> Rodando em `http://localhost`, o navegador pode recusar o cookie de
> sessão marcado como `Secure`. Se o login "voltar" para a home sem
> logar, defina `SESSION_COOKIE_SECURE=0` **só nesse teste local**.

## Rotas

| Rota | O que faz |
|---|---|
| `/` | Página inicial, mostra se você está logado |
| `/login` | Inicia o fluxo e redireciona para a Microsoft |
| `/auth/callback` | Recebe o retorno, valida e cria a sessão |
| `/perfil` | Protegida: mostra as claims básicas do usuário |
| `/logout` | Limpa a sessão local |

## Testes

Os testes rodam **offline**, com um cliente MSAL falso — sem rede e
sem credencial real:

```bash
pip install -r requirements-dev.txt
pytest -q
```

## Aviso de segurança

- **Nunca** commite o `.env` preenchido nem cole segredo em código,
  README ou print. O `.gitignore` já ignora `.env`, mas confira antes
  de cada commit.
- Se um segredo vazar, **revogue e gere outro** no portal — apagar do
  repositório não apaga o histórico do Git.
- Em produção: HTTPS sempre, `SESSION_COOKIE_SECURE` ligado (padrão),
  debug desligado e um servidor WSGI de verdade (gunicorn, waitress)
  atrás de um proxy — nunca o servidor de desenvolvimento do Flask.
- O cookie de sessão é `HttpOnly` e `SameSite=Lax`; `state`, `nonce`
  e PKCE são validados pela MSAL. Não desative verificação de
  certificado TLS (`verify=False`) em nenhuma chamada.

## Estrutura

```
app/
  __init__.py   # fábrica da aplicação e configuração por ambiente
  auth.py       # rotas de login/callback/perfil/logout
run.py          # ponto de entrada local
tests/          # testes offline com mock da MSAL
```

## Licença

MIT — veja [LICENSE](LICENSE).
