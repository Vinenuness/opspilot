# OpsPilot

**Automação de infraestrutura com política de risco, aprovação humana e trilha de auditoria.**

OpsPilot é um projeto de portfólio executável que demonstra como padronizar a resposta a tarefas operacionais sem transformar acesso SSH em execução arbitrária. Playbooks versionados descrevem as ações; uma política simples decide quando automatizar e quando exigir aprovação.

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)
![Docker Compose](https://img.shields.io/badge/Lab-Docker%20Compose-2496ED?logo=docker&logoColor=white)
![Project status](https://img.shields.io/badge/Status-Portfolio%20MVP-7C3AED)

## Visão do produto

Operadores costumam alternar entre alertas, terminais e registros manuais para diagnosticar incidentes ou fazer tarefas repetitivas. Isso aumenta o MTTR, consome tempo especializado e torna difícil revisar quem autorizou uma mudança. O OpsPilot centraliza essas ações num painel e aplica governança no fluxo:

| Risco | Política | Exemplo |
|---|---|---|
| Baixo | Execução automática | Diagnóstico e limpeza do cache temporário gerenciado |
| Médio ou alto | Aprovação humana obrigatória | Reinício do Nginx |

Cada decisão e resultado é registrado com incidente, ator declarado, playbook, risco, status e saída do terminal. O dashboard apresenta taxa de sucesso, incidentes resolvidos, fila de aprovação e economia estimada.

### Dashboard e fila de aprovação

![Dashboard do OpsPilot em execução](docs/screenshots/dashboard.png)

### Catálogo de playbooks

![Playbooks e políticas de risco](docs/screenshots/playbooks.png)

## Demonstração

1. Abra o dashboard e selecione **Coleta de diagnóstico** ou **Limpeza de disco**.
2. Clique **Simular Incidente**: o risco baixo executa automaticamente no servidor de laboratório via SSH.
3. Selecione **Reinício do Nginx**: o incidente aguarda aprovação, sem executar antes dela.
4. Aprove ou recuse e confira o resultado em **Trilha de auditoria**.

O projeto não detecta alertas de terceiros automaticamente; o operador inicia o fluxo pelo painel ou pela API. Webhooks opcionais notificam pendências e resultados.

## Arquitetura

```mermaid
flowchart LR
    OP[Operador] --> UI[Painel web]
    UI --> API[FastAPI · API + OpenAPI]
    API --> POLICY[Motor de política]
    POLICY -->|Baixo risco| ENGINE[Executor Paramiko]
    POLICY -->|Médio/alto risco| APPROVAL[Aprovação humana]
    APPROVAL --> ENGINE
    ENGINE -->|SSH · comandos fixos dos YAML| TARGET[target-server-01 · Alpine + Nginx]
    API --> DB[(SQLite · incidentes e auditoria append-only)]
    ENGINE --> DB
    API -. webhook opcional .-> ALERTS[Discord / Telegram]
```

- **Core:** FastAPI, SQLAlchemy e SQLite em volume persistente.
- **Execução:** Paramiko, timeouts e comandos estáticos revisáveis nos três arquivos YAML; a API não recebe comandos SSH livres.
- **Alvo de laboratório:** Alpine Linux, OpenSSH e Nginx em container separado. O acesso SSH fica na rede interna do Compose.
- **Interface:** HTML renderizado com Jinja2, CSS/JavaScript, Tailwind e Chart.js via CDN.
- **Auditoria:** tabela append-only protegida por triggers SQLite contra UPDATE e DELETE.
- **Qualidade:** testes Pytest e workflow GitHub Actions para compilação e testes a cada push/PR.

## Executar com Docker Compose

Requer Docker Engine/Desktop e Docker Compose v2.

```bash
docker compose up --build -d
```

No PowerShell, copie as configurações de exemplo antes de iniciar se quiser customizar:

```powershell
Copy-Item .env.example .env
docker compose up --build -d
```

Interfaces:

- Dashboard: <http://localhost:8000>
- Swagger/OpenAPI: <http://localhost:8000/docs>
- Health check: <http://localhost:8000/api/health>

Para encerrar: `docker compose down`. A base SQLite persiste no volume `opspilot-data`.

### Executar um incidente pela API

```bash
curl -X POST http://localhost:8000/api/incidents \
  -H "Content-Type: application/json" \
  -d '{"playbook_id":"collect_diag","triggered_by":"operador-demo"}'
```

Playbooks disponíveis: `cleanup_disk`, `collect_diag`, `restart_nginx`. Endpoints para consulta: `GET /api/incidents`, `GET /api/audit` e `GET /api/stats`. Aprovação e recusa usam `POST /api/incidents/{id}/approve` e `/reject`, com `{"actor":"ops-admin"}`.

Alertas são opcionais: configure `ALERT_WEBHOOK_URL` e `ALERT_WEBHOOK_PLATFORM` (`discord`, `telegram` ou `generic`). Telegram Bot API também requer `ALERT_TELEGRAM_CHAT_ID`.

## Testes locais

Python 3.12+:

```bash
python -m venv .venv
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

## Segurança, conformidade e limites do MVP

O projeto é uma demonstração de portfólio e **não deve ser exposto como serviço de produção**. Ainda não há login, RBAC ou identidade verificada: o ator enviado pela API é declarativo. O executor do laboratório aceita a chave SSH do alvo automaticamente e a senha de exemplo é apenas para uso local. Antes de uso real, implemente autenticação forte, autorização por papel, gestão de segredos, validação de host key, TLS, retenção e controles de acesso à auditoria. A trilha append-only ajuda na revisão, mas não é armazenamento inviolável contra administradores do host nem uma certificação de compliance.

Saídas de diagnóstico podem conter dados operacionais sensíveis. Minimize e retenha esses dados apenas pelo período e finalidade necessários, com atenção à LGPD.

## Estrutura do repositório

```text
app/
├── engine/          # Política de risco e execução SSH
├── playbooks/       # Remediações YAML revisáveis
├── static/          # CSS e JavaScript do painel
├── templates/       # Dashboard, auditoria e catálogo
├── config.py
├── database.py
└── main.py
lab/target-server/   # Imagem do alvo de laboratório
tests/               # Testes de política e catálogo
docs/screenshots/    # Imagens da aplicação em execução
```
