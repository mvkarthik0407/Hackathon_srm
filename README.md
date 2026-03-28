# AI Sentinel (Flask + React)

This version keeps the original backend routing logic and replaces the Streamlit frontend with a React UI.

## 1) Backend setup

```bash
pip install -r requirements.txt
```

Set your OpenRouter key:

- PowerShell:

```powershell
$env:OPENROUTER_API_KEY="your_openrouter_key"
```

Run backend:

```bash
python app.py
```

Backend runs at `http://localhost:5000`.

## 2) Frontend setup

```bash
cd frontend
npm install
npm run dev
```

Frontend runs at `http://localhost:5173` and proxies `/api/*` to the backend.

## API endpoints

- `GET /api/overview`
- `POST /api/candidates`
- `POST /api/failover`
- `POST /api/battle`
- `GET /api/health`
