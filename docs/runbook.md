# Runbook

## Phase completion evidence

### Phase 2.1: FastAPI skeleton and backend Docker image

Container started from the image `vpcchat-backend:dev`:

~~~
$ docker ps
CONTAINER ID   IMAGE                 COMMAND                  CREATED         STATUS        PORTS                                         NAMES
23dfbb86ef34   vpcchat-backend:dev   "uvicorn app.main:ap…"   2 seconds ago   Up 1 second   0.0.0.0:8000->8000/tcp, [::]:8000->8000/tcp   vpcchat-backend
~~~

Health endpoint answers 200 with the expected body:

~~~
$ curl -i http://localhost:8000/health
HTTP/1.1 200 OK
date: Tue, 15 Dec 2026 17:25:57 GMT
server: uvicorn
content-length: 15
content-type: application/json

{"status":"ok"}
~~~

## Error log
| Date | Error | Fix |
|------|-------|-----|
| 2026-12-15 | `failed to connect to the docker API` on `docker build` | Docker Desktop was not running on Windows. Open it, then rerun the build. |
| 2026-12-15 | `ensurepip is not available` on `python3 -m venv .venv` | Ubuntu ships venv as a separate package: `sudo apt install python3.14-venv` |
