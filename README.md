<div align="center">

# 🦉 TCC Athena

**Professora virtual de idiomas com inteligência artificial**

Converse em inglês, espanhol ou mandarim, receba correções explicadas em português e acompanhe sua evolução com XP, metas diárias e sequência de estudos.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3-000000?logo=flask&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI-Chat%20Completions-412991?logo=openai&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![Bootstrap](https://img.shields.io/badge/Bootstrap-5-7952B3?logo=bootstrap&logoColor=white)
![Testes](https://img.shields.io/badge/testes-66%20passando-brightgreen)

![Tela inicial da Athena](./static/img/telainicial.png)

</div>

---

## Sobre o projeto

A **Athena** é uma aplicação web desenvolvida como Trabalho de Conclusão de Curso (TCC) em Engenharia da Computação. Ela simula uma professora experiente: conversa com o aluno no idioma escolhido, reescreve cada mensagem marcando os erros, explica o motivo **em português** e propõe um novo tema para manter a prática.

Além do chat, a Athena traz elementos de gamificação inspirados em apps como Duolingo, Speak e ELSA: cada resposta vale XP, existe uma meta diária e a sequência de dias estudados é registrada no painel de progresso.

## Capturas de tela

| Chat com correções destacadas | Painel de progresso |
| :---: | :---: |
| ![Chat da Athena corrigindo uma frase](./docs/img/chat.png) | ![Painel com sequência, meta diária, gráfico e calendário](./docs/img/painel.png) |

## Funcionalidades

### 💬 Chat com a Athena

- Correção guiada: o erro aparece ~~tachado~~, a correção em **negrito** destacado, seguidos da explicação e das versões formal e informal.
- Três idiomas: **inglês** (`en-US`), **espanhol** (`es-ES`) e **mandarim** (`zh-CN`, com pinyin).
- Nível do aluno (Iniciante, Intermediário ou Avançado), salvo na conta e usado no prompt.
- Histórico salvo no banco, separado por usuário e idioma, com limite de mensagens recentes enviadas à IA para controlar o consumo de tokens.
- Entrada por voz (Web Speech API) e leitura em voz alta da última resposta.
- `Enter` envia, `Shift+Enter` quebra linha, indicador de "Athena está digitando..." e mensagens de erro amigáveis.
- Botão para reiniciar a conversa do idioma atual.

### 📈 Painel de progresso

- **XP:** cada mensagem respondida vale 10 XP.
- **Meta diária** configurável: Leve (20 XP), Regular (50), Sério (100) ou Intenso (150).
- **Sequência de dias** (atual e recorde). Ela continua valendo até o fim do dia seguinte.
- Gráfico dos últimos 7 dias, calendário de atividade das últimas 12 semanas, prática por idioma e atividades recentes.
- Barra de progresso do dia dentro do chat, com aviso de "+10 XP".

### 🔐 Conta e segurança

- Cadastro e login com senha em hash, sessão de 30 dias e cookies `HttpOnly` e `SameSite`.
- Proteção contra CSRF em formulários e na API.
- Redirecionamento pós-login restrito a caminhos do próprio site (sem *open redirect*).
- Respostas da IA renderizadas por nós DOM, sem `innerHTML`, o que protege contra XSS.

## Stack

| Camada | Tecnologias |
| --- | --- |
| Backend | Python, Flask 3 (application factory e blueprints), SQLite |
| IA | SDK oficial `openai` (Chat Completions), modelo configurável (padrão `gpt-4o-mini`) |
| Frontend | HTML (Jinja2), CSS, JavaScript puro (`fetch`) e Bootstrap 5 |
| Testes | pytest, com a OpenAI mockada e um banco temporário por teste |

## Estrutura

```
TCC/
├── Athena.py              # Ponto de entrada (carrega o .env e cria a aplicação)
├── athena_app/
│   ├── __init__.py        # create_app: configuração e registro dos blueprints
│   ├── auth.py            # Cadastro, login, logout e @login_obrigatorio
│   ├── chat.py            # Páginas e API do chat, integração com a OpenAI
│   ├── painel.py          # Home, painel de progresso e preferências
│   ├── progresso.py       # Regras de XP, meta diária, sequência e calendário
│   ├── prompts.py         # Idiomas, níveis e prompt de sistema da Athena
│   ├── seguranca.py       # Token CSRF
│   └── db.py              # Conexão SQLite e schema
├── templates/             # base, index, chat, painel e auth/
├── static/                # CSS, chat.js e imagens
├── docs/img/              # Capturas de tela do README
├── tests/                 # Testes automatizados (pytest)
├── requirements.txt
└── .env.example
```

## Como rodar localmente

Pré-requisitos: Python 3.10 ou superior e uma chave da [API da OpenAI](https://platform.openai.com/api-keys).

1. **Clone o repositório**

   ```bash
   git clone https://github.com/kaiolincoln/TCC.git
   cd TCC
   ```

2. **Crie e ative um ambiente virtual**

   ```bash
   python -m venv .venv
   # Windows (PowerShell)
   .\.venv\Scripts\Activate.ps1
   # Linux/macOS
   source .venv/bin/activate
   ```

3. **Instale as dependências**

   ```bash
   pip install -r requirements.txt
   ```

4. **Configure as variáveis de ambiente**

   ```bash
   # Windows (PowerShell)
   Copy-Item .env.example .env
   # Linux/macOS
   cp .env.example .env
   ```

   Abra o `.env` e preencha ao menos `OPENAI_API_KEY` e `FLASK_SECRET_KEY`.

   | Variável | Descrição | Padrão |
   | --- | --- | --- |
   | `OPENAI_API_KEY` | Chave da API da OpenAI (obrigatória para o chat responder) | — |
   | `OPENAI_MODEL` | Modelo usado nas conversas | `gpt-4o-mini` |
   | `FLASK_SECRET_KEY` | Chave que assina o cookie de sessão | aleatória a cada execução |
   | `FLASK_DEBUG` | `1` ativa o modo debug (somente em desenvolvimento) | `0` |
   | `PORT` / `HOST` | Porta e endereço do servidor | `5000` / `127.0.0.1` |
   | `HISTORY_MAX_MESSAGES` | Mensagens recentes enviadas como contexto | `20` |
   | `DATABASE_PATH` | Arquivo do banco SQLite | `instance/athena.db` |
   | `APP_TIMEZONE` | Fuso usado para contar os dias de estudo | `America/Sao_Paulo` |
   | `SESSION_COOKIE_SECURE` | `1` envia o cookie de sessão só por HTTPS (produção) | `0` |

   > Sem `FLASK_SECRET_KEY` fixa, as sessões expiram a cada reinicialização do servidor.

5. **Inicie o servidor**

   ```bash
   python Athena.py
   ```

   Acesse <http://127.0.0.1:5000> e crie sua conta. O banco e as tabelas são criados automaticamente no primeiro acesso.

> O reconhecimento de voz depende do navegador e funciona no Google Chrome e no Microsoft Edge. Nos demais, a Athena exibe um aviso e o chat por texto continua funcionando.

## Testes

```bash
python -m pytest
```

A suíte tem 66 testes e cobre:

- cadastro, login, logout, rotas protegidas, redirecionamento seguro e CSRF;
- renderização das páginas, validação de payload, histórico por usuário e idioma, reset e tratamento de erros (chave ausente e falha da API);
- regras de progresso (sequência, recorde, fuso horário, calendário) e o painel refletindo as mensagens do chat.

A OpenAI é sempre mockada e cada teste usa um banco SQLite temporário, então nenhuma chamada real é feita e seus dados locais não são alterados.

## API

Todas as rotas exigem login e o cabeçalho `X-CSRF-Token` (o token está na meta tag `csrf-token` das páginas).

| Método | Rota | Corpo | Resposta |
| --- | --- | --- | --- |
| POST | `/api/chat/<idioma>` | `{"mensagem": "...", "nivel": "iniciante"}` | `{"ok": true, "content": "...", "progresso": {...}}` |
| POST | `/api/chat/<idioma>/reset` | — | `{"ok": true}` |

`<idioma>` pode ser `ingles`, `espanhol` ou `mandarim`. O objeto `progresso` traz `xp_ganho`, `xp_hoje`, `meta`, `meta_pct`, `meta_batida`, `sequencia`, `recorde` e `xp_total`.

Em caso de erro, a API retorna `{"ok": false, "error": "..."}` com o status adequado: `400` (mensagem ou token inválido), `401` (sem login), `404` (idioma inexistente), `503` (falta a chave da OpenAI), `502` (falha na API da OpenAI) e `500` (erro inesperado).

## Deploy

- Defina as variáveis de ambiente no provedor, use uma `FLASK_SECRET_KEY` fixa e **nunca** ative `FLASK_DEBUG` em produção.
- Com HTTPS, ative `SESSION_COOKIE_SECURE=1`.
- Use um servidor WSGI, por exemplo `gunicorn Athena:app`.
- O SQLite precisa de disco persistente. Em plataformas com disco efêmero, aponte `DATABASE_PATH` para um volume persistente.

## Roadmap

O painel já registra o tipo de cada atividade (tabela `atividades`), então novos módulos entram no mesmo sistema de XP. Os próximos planejados, inspirados em ELSA, Speak, Duolingo e em projetos open source como FreeLingo e OpenLingo:

- [x] Contas, XP, meta diária e sequência de estudos
- [ ] Teste de nivelamento (A1 a C2)
- [ ] Exercícios gerados por IA (múltipla escolha, lacunas, ordenar frases)
- [ ] Flashcards com repetição espaçada (SM-2)
- [ ] Roleplay de situações do dia a dia
- [ ] Prática de pronúncia com nota por palavra
- [ ] Listening e ditado
- [ ] Leitura guiada e redação com correção

## Autores

Projeto desenvolvido durante a graduação em Engenharia da Computação por:

- Kaio Lincoln
- Rhickley
- Josenilton
