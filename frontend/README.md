# SignalDesk Frontend

Next.js frontend for the SignalDesk portfolio workspace, risk analysis report, and report-grounded copilot.

## Requirements

* Node.js 20+
* npm
* SignalDesk backend running on `http://127.0.0.1:8000`

## First-Time Setup

Run from the project root:

```bash
cd frontend
cp .env.example .env.local
npm install
```

## Start Frontend Server

Use a separate terminal:

```bash
cd frontend
npm run dev
```

Frontend URL:

```text
http://localhost:3000
```

The frontend reads the backend URL from `NEXT_PUBLIC_API_BASE_URL`.

Default value in `frontend/.env.example`:

```text
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
```

If the backend is running on `127.0.0.1`, either `localhost` or `127.0.0.1` should work locally.

## Useful Commands

Run lint:

```bash
npm run lint
```

Run production build:

```bash
npm run build
```

Run production server after build:

```bash
npm run start
```
