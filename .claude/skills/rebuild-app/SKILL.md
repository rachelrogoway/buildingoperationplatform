---
name: rebuild-app
description: Rebuild and restart the BuildingOperationManager application whenever the frontend or backend code changes, Docker images need rebuilding, or the user asks to restart the application.
---

# Rebuild Application Skill

This skill rebuilds the Docker images for the BuildingOperationManager application and restarts all services.

## Project

Project directory:

```powershell
c:\Users\Rachel Rogoway\RR Projects\BusinessOperationPlatform\Code\BuildingOperationManager
```

Always execute commands from this directory.

---

# Full Rebuild Procedure

## 1. Navigate to project

```powershell
cd "c:\Users\Rachel Rogoway\RR Projects\BusinessOperationPlatform\Code\BuildingOperationManager"
```

---

## 2. Rebuild Frontend

```powershell
docker-compose build frontend 2>&1 | Select-Object -Last 10
```

Review the output for build failures.

---

## 3. Rebuild Backend

```powershell
docker-compose build backend 2>&1 | Select-Object -Last 10
```

Review the output for build failures.

---

## 4. Restart all services

```powershell
docker-compose up -d
```

Wait for containers to initialize:

```powershell
Start-Sleep -Seconds 10
```

---

## 5. Check frontend logs

```powershell
docker logs buildingoperationmanager-frontend-1 --tail 20 2>&1
```

Look for:

- Build completed
- Next.js/Vite started
- Listening on port
- No runtime errors

---

## 6. Check backend logs

```powershell
docker logs buildingoperationmanager-backend-1 --tail 20 2>&1
```

Look for:

- FastAPI/Uvicorn started
- Database connection successful
- No Python exceptions
- API listening successfully

---

# Success Criteria

The rebuild is considered successful only if:

- Frontend image builds successfully.
- Backend image builds successfully.
- docker-compose up completes.
- Frontend container is running.
- Backend container is running.
- Frontend logs contain no errors.
- Backend logs contain no errors.

If any step fails:

1. Stop.
2. Explain the error.
3. Suggest the most likely fix.
4. Do not continue until the failure is resolved.

---

# Usage

Use this skill whenever the user says things like:

- rebuild the app
- rebuild frontend
- rebuild backend
- restart docker
- restart my app
- redeploy locally
- refresh containers
- rebuild everything
- restart services

Unless the user explicitly requests otherwise, always rebuild **both frontend and backend** before restarting the application.