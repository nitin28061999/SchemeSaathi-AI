# SchemeSaathi AI

An Agentic AI citizen-assistance prototype for discovering public-benefit schemes and preparing next steps.

## Current milestone
- FastAPI backend
- LangGraph multi-agent workflow
- Streamlit frontend
- Explainable eligibility checks
- Document checklist and local task tracker
- Demo-only seed records (not official scheme data)

> Important: The included scheme records are synthetic fixtures for testing the workflow. Do not present them as real government schemes or use them to make real eligibility decisions. Replace them with reviewed official sources before public use.

## Requirements
- Python 3.11+
- Recommended: Python 3.13
- Optional Gemini API key for later LLM integration; the initial workflow runs without one.

## Windows PowerShell setup

```powershell
cd C:\Dev
Expand-Archive .\SchemeSaathi-AI-starter.zip -DestinationPath .
cd .\SchemeSaathi-AI
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

If PowerShell blocks activation:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## Run the API
```powershell
uvicorn app.main:app --reload --port 8000
```
Open http://127.0.0.1:8000/docs

## Run the UI (second terminal)
```powershell
cd C:\Dev\SchemeSaathi-AI
.\.venv\Scripts\Activate.ps1
streamlit run frontend\streamlit_app.py
```

## Docker Deployment

### Prerequisites
- Docker Desktop installed and running.
- Docker Compose available.
- A valid Fernet encryption key.

### Configure environment

Copy the environment template:

```powershell
Copy-Item .env.example .env
```

Generate a secure encryption key:

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Add the generated value to `.env`:

```dotenv
ENVIRONMENT=production
CASE_ENCRYPTION_KEY=your-generated-fernet-key
```

Keep `.env` private. Never commit it or share the encryption key.

### Create persistent storage

```powershell
docker volume create schemesaathi_cases
```

This volume stores encrypted citizen case records independently of the application container.

### Build and start

```powershell
docker compose -f compose.yaml up -d --build
```

### Verify deployment

```powershell
docker compose -f compose.yaml ps
docker inspect schemesaathi-api --format='{{.State.Health.Status}}'
```

Expected container health status:

```text
healthy
```

API endpoints:

- http://localhost:8001/health
- http://localhost:8001/health/live
- http://localhost:8001/health/ready
- http://localhost:8001/docs

### View logs

```powershell
docker compose -f compose.yaml logs -f api
```

### Stop the application

```powershell
docker compose -f compose.yaml down
```

Stopping the application does not remove the external `schemesaathi_cases` volume.

**Important:** Never remove the persistent volume during routine deployment or cleanup. Back up the database and encryption key securely before upgrades or migrations.

**Important security note:** The current Docker Compose setup reads environment variables from the local `.env` file. For an actual production deployment, inject the encryption key through a secure secrets manager or protected deployment environment. This integration is not configured in the current Compose file.

## Try the API
```powershell
$body = @{
  name = "Demo Citizen"
  state = "Rajasthan"
  occupation = "farmer"
  age = 34
  annual_income_inr = 180000
  land_holding_acres = 2
  preferred_language = "Hindi"
  consent = $true
} | ConvertTo-Json

Invoke-RestMethod -Uri http://127.0.0.1:8000/api/v1/assist `
  -Method Post -ContentType "application/json" -Body $body
```

## Project structure
```text
SchemeSaathi-AI/
├── app/
│   ├── agents/          # LangGraph workflow nodes
│   ├── api/             # HTTP routes
│   ├── core/            # settings
│   ├── data/            # demo-only scheme fixtures
│   ├── schemas/         # request/response models
│   ├── services/        # graph orchestration
│   └── main.py
├── frontend/
├── tests/
├── .env.example
└── requirements.txt
```

## Next Milestones

1. Replace synthetic demo fixtures with a reviewed corpus of official government schemes, including source links and last-reviewed metadata.
2. Add PDF/HTML document ingestion, chunking, embeddings, and retrieval grounded in source citations.
3. Strengthen Gemini-backed conversational intake and grounded scheme explanations.
4. Evaluate PostgreSQL and other infrastructure upgrades based on deployment and scaling requirements.
5. Integrate API Setu after the required access, credentials, and authorisation are available.
6. Strengthen authentication, access control, and deployment protections before public-facing release.

## Safety boundaries
- Outputs are informational and not government decisions.
- A match is a preliminary indication, never an approval guarantee.
- Missing or conflicting criteria must be surfaced, not guessed.
- No application submission or external action is performed.

## Production Operations Checklist

Before deploying beyond a local demonstration:

### Security
- [ ] Set `ENVIRONMENT=production`.
- [ ] Supply a valid Fernet `CASE_ENCRYPTION_KEY` through a secure secrets manager.
- [ ] Never commit `.env`, encryption keys, access tokens, or citizen records.
- [ ] Restrict access to the API and its documentation endpoints.
- [ ] Deploy behind HTTPS using a properly configured reverse proxy.
- [ ] Review application logs to ensure citizen data and credentials are not exposed.

### Data protection
- [ ] Replace synthetic scheme fixtures with reviewed official government sources.
- [ ] Back up the SQLite database regularly.
- [ ] Back up the encryption key separately and securely.
- [ ] Test database restoration and decryption before relying on backups.
- [ ] Protect the persistent Docker volume from accidental deletion.

### Operational checks
- [ ] Confirm `/health` responds successfully.
- [ ] Confirm `/health/live` reports the process is alive.
- [ ] Confirm `/health/ready` reports database availability.
- [ ] Confirm Docker reports the container as healthy.
- [ ] Run the automated test suite before deployment.
- [ ] Verify GitHub Actions CI passes.

### Deployment limitations
- The current Docker Compose configuration is intended as a deployment foundation, not a complete internet-facing production architecture.
- SQLite is used for persistent case storage.
- Gemini availability is not part of the database readiness check.
- API Setu integration is not yet implemented.
- Citizen eligibility decisions and application approvals remain with the relevant government authorities.
