# AuthFlow — End-to-End Authentication System

Full-stack authentication workflow implementing **Registration**, **Login**, and **Protected Profile Access** with **React**, **jQuery / AJAX**, **Bootstrap 5**, **FastAPI**, **MongoDB**, and **Redis**.

---

## Architecture

- **Frontend (`frontend/`)**: React 18 SPA styled with Bootstrap 5 + custom CSS (`src/styles/custom.css`). All API communication uses jQuery `$.ajax` in `src/services/apiClient.js` with relative `/api/*` paths and `withCredentials: true`.
- **Backend & Static Hosting (`backend/`, root `Dockerfile`)**: Async FastAPI service with `bcrypt` password hashing, MongoDB (`motor`) persistent user/profile storage with a unique `email` index, and Redis (`redis.asyncio`) for stateful session tokens, per-IP and per-email rate limiting, and profile caching. In production/Docker, FastAPI serves the built React app from `backend/static` on a single origin so `HttpOnly` session cookies work seamlessly.
- **Docker Compose (`docker-compose.yml`)**: Runs 3 services: `app` (FastAPI + built React on port `8000`), `mongo` (`mongo:7`), and `redis` (`redis:7-alpine` with AOF persistence).

---

## Quick Start with Docker Compose

1. Copy `.env.example` to `.env`:
   ```powershell
   Copy-Item .env.example .env
   ```
   *(Keep `COOKIE_SECURE=false` for local HTTP on `http://localhost:8000`.)*
2. Build and start all 3 services (`app`, `mongo`, `redis`):
   ```powershell
   docker compose up --build -d
   ```
3. Open `http://localhost:8000` in your browser.
4. Verify API health at `http://localhost:8000/api/health`.

---

## Local Development Setup (Hot Reload)

### 1. Start MongoDB & Redis
Run local instances of MongoDB (`localhost:27017`) and Redis (`localhost:6379`), or start them with ports exposed (`-p 27017:27017` and `-p 6379:6379`).

### 2. Run the FastAPI Backend
Create `backend/.env` with `MONGO_URI=mongodb://localhost:27017` and `REDIS_URL=redis://localhost:6379/0`, then:
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Run backend tests:
```powershell
cd backend
pytest -v
```

### 3. Run the React Frontend
```powershell
cd frontend
npm install
npm run dev
```
The Vite dev server starts on `http://localhost:5173` and proxies `/api/*` to `http://localhost:8000`.

---

## Cloud Deployment (Render + MongoDB Atlas + Upstash)

Because FastAPI serves the built React app on the same domain, you only need **one** web service on Render:

1. **MongoDB Atlas**: Create a free M0 cluster, add a database user, allow network access (`0.0.0.0/0` for a demo or Render outbound IPs), and copy the connection string (`MONGO_URI`).
2. **Upstash Redis**: Create a free Redis database and copy its `rediss://...` URL (`REDIS_URL`).
3. **Render Web Service**:
   - Push this repository to GitHub (`.env` is excluded by `.gitignore`).
   - On Render, create a **Web Service** using **Docker** (root directory `.` and root `Dockerfile`). Render automatically sets `PORT` and builds both React and FastAPI in one image.
   - Set these environment variables on Render:
     - `ENVIRONMENT=production`
     - `MONGO_URI=<your MongoDB Atlas URI>`
     - `MONGO_DB_NAME=auth_db`
     - `REDIS_URL=<your Upstash rediss:// URL>`
     - `SESSION_TTL_SECONDS=3600`
     - `COOKIE_SECURE=true` *(required over HTTPS on Render)*
     - `COOKIE_SAMESITE=lax`
     - `CORS_ORIGINS=["https://<your-render-service>.onrender.com"]`
4. **Verify live**: Open `https://<your-render-service>.onrender.com/api/health` and test registration, login, `/profile`, refresh on `/profile`, and logout.
