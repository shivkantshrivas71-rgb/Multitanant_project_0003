# Multi-Tenant AI Chatbot Backend

## Run from project root (`D:\adminproject0003`)

```powershell
uvicorn app.main:app --app-dir backend --reload
```

Or:

```powershell
uvicorn backend.app.main:app --reload
```

## Run from `backend` folder (`D:\adminproject0003\backend`)

```powershell
cd D:\adminproject0003\backend
uvicorn app.main:app --reload
```

## Run Unit & RBAC Tests

```powershell
cd D:\adminproject0003\backend
python -m unittest discover -s tests -v
```
