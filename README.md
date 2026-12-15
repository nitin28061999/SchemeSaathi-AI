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

## Next milestones
1. Replace demo fixtures with a reviewed official-source corpus.
2. Add PDF/HTML ingestion, chunking, embeddings and retrieval citations.
3. Add Gemini-backed conversational intake and grounded explanations.
4. Add PostgreSQL persistence, case history and reminder jobs.
5. Add evaluation tests, observability, authentication and deployment.

## Safety boundaries
- Outputs are informational and not government decisions.
- A match is a preliminary indication, never an approval guarantee.
- Missing or conflicting criteria must be surfaced, not guessed.
- No application submission or external action is performed.
