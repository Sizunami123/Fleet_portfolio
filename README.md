# Fleet Futures

A multiplayer workshop game about fleet investment and maritime emissions. Players run shipping companies, allocate orders across four vessel types, and negotiate environmental rules in groups. The simulation covers 2026–2050 in three rounds.

This repository contains the workshop game from the Hiekata Lab Fleet Portfolio project. Contributors to the original project include Kazuho Nonomura and Heng Zhong (visiontale7). This standalone snapshot includes the simulation, input parameters, workshop API and English/Japanese frontend.

## Run locally

Use Python 3.11+ and Node.js 22.12+.

Start the backend from the repository root.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn workshop_api:app --host 127.0.0.1 --port 8000
```

In a second terminal, start the frontend.

```sh
cd frontend
npm ci
npm run dev
```

Open [the presenter console](http://127.0.0.1:5173/presenter) to create a room. Open [the participant view](http://127.0.0.1:5173/) in a separate browser profile and enter the room code. Assign players to groups before opening the first round.

Room data is saved in a local SQLite file. Keep the API on a trusted machine. Presenter endpoints do not require authentication.

The end-of-workshop survey is optional. To enable it, set VITE_WORKSHOP_FORM_URL to your survey URL in frontend/.env.local before starting the frontend.

## Checks

```sh
python -m unittest test_workshop_simulation
cd frontend
node scripts/check-localization.mjs
npm run build
```
