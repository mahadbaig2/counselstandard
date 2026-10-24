# SAK OS Operations Runbook & Runtime Conventions

**Status:** Operational Runbook for Milestone P01  
**Operating Environment:** Windows PowerShell / Developer Workstation  
**Repository Root:** `C:\Mahad\sak_os`  

---

## 1. System Requirements & Runtime Locations

On this Windows host, runtimes are located at:
- **Node.js (v24.21.0):** `C:\Program Files\nodejs\node.exe`
- **npm (v11.19.0):** `C:\Program Files\nodejs\npm.cmd`
- **Git (v2.56.0):** `C:\Program Files\Git\cmd\git.exe`
- **Python (v3.14.8):** `C:\Users\ValueTech\AppData\Local\Python\pythoncore-3.14-64\python.exe`

### Setting Environment PATH in PowerShell
If PATH does not include these executables in the active terminal session, initialize PATH using:
```powershell
$env:PATH = "C:\Program Files\nodejs;C:\Program Files\Git\cmd;C:\Users\ValueTech\AppData\Local\Python\pythoncore-3.14-64;C:\Users\ValueTech\AppData\Local\Python\pythoncore-3.14-64\Scripts;" + $env:PATH
```

---

## 2. Standard Development & Service Commands

### 2.1 Next.js Web Interface (`apps/web` / root)
- **Install dependencies:** `npm.cmd install`
- **Run development server:** `npm.cmd run dev` (Runs on http://localhost:3000)
- **Run linter:** `npm.cmd run lint`
- **Run production build:** `npm.cmd run build`

### 2.2 Python Backend & MCP Services (`apps/api`, `apps/mcp`)
- **Run backend API & MCP server:**
  ```powershell
  $env:PYTHONPATH = "C:\Mahad\sak_os"
  & "C:\Users\ValueTech\AppData\Local\Python\pythoncore-3.14-64\python.exe" -m uvicorn apps.api.main:app --host 0.0.0.0 --port 8000 --reload
  ```
- **Run automated test suite (all gates):**
  ```powershell
  $env:PYTHONPATH = "C:\Mahad\sak_os"
  & "C:\Users\ValueTech\AppData\Local\Python\pythoncore-3.14-64\python.exe" -m pytest tests/ -v
  ```

---

## 3. Database Deployment & Fixture Management (P01-T08)

### 3.1 Initial Database Setup
The database schema is initialized automatically on application startup via the lifespan context manager in `apps/api/main.py`.
To manually initialize or seed test fixtures:
```powershell
$env:PYTHONPATH = "C:\Mahad\sak_os"
& "C:\Users\ValueTech\AppData\Local\Python\pythoncore-3.14-64\python.exe" -c "import asyncio; from apps.api.db.init_db import init_db; asyncio.run(init_db())"
```

### 3.2 Staging PostgreSQL Cutover
When deploying to staging:
1. Ensure PostgreSQL is accessible via `DATABASE_URL=postgresql+asyncpg://user:password@host:5432/sak_os_staging`.
2. Set `ENVIRONMENT=staging`.
3. Set `SECRET_KEY` and `MCP_AUTH_TOKEN` to secure staging tokens (minimum 32 characters).
4. Run schema initialization: the tables will be created in PostgreSQL without modifying production data.

---

## 4. Disaster Recovery & Rollback

- **Local Database Recovery:** SQLite data is stored in `sak_os.db` (or test database `test_sak_os.db`). To reset the local environment to a clean state, remove the `.db` file and re-run `init_db()`.
- **Audit Preservation:** In production and staging, `audit_events` is append-only. Never run `DROP TABLE` on staging or production databases without an authorized backup snapshot.
- **MCP Failure Fallback:** If the Remote MCP gateway is unreachable from Claude or ChatGPT, all enquiry operations remain fully accessible and functional through the web interface at `http://localhost:3000`.
