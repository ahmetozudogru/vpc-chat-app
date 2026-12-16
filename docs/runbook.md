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

### Phase 2.2: PostgreSQL and backend database connection

Both containers run on the user-defined Docker network `vpcchat-net` (created manually, to be replaced by Docker Compose in Phase 2.8). The database port is not published and there is no volume yet. Verified on 2026-12-16.

~~~
$ docker ps
CONTAINER ID   IMAGE                 COMMAND                  CREATED        STATUS         PORTS                                         NAMES
d29bfeca7f0a   vpcchat-backend:dev   "uvicorn app.main:ap…"   22 hours ago   Up 3 seconds   0.0.0.0:8000->8000/tcp, [::]:8000->8000/tcp   vpcchat-backend
f9cc6f5a70ed   postgres:17           "docker-entrypoint.s…"   23 hours ago   Up 4 seconds   5432/tcp                                      vpcchat-db
~~~

The database accepts connections and both tables from `backend/db/schema.sql` exist:

~~~
$ docker exec vpcchat-db pg_isready -U vpcchat -d vpcchat
/var/run/postgresql:5432 - accepting connections

$ docker exec vpcchat-db psql -U vpcchat -d vpcchat -c '\dt'
          List of relations
 Schema |   Name   | Type  |  Owner
--------+----------+-------+---------
 public | messages | table | vpcchat
 public | users    | table | vpcchat
(2 rows)
~~~

The backend reaches the database:

~~~
$ curl -i http://localhost:8000/health/db
HTTP/1.1 200 OK
date: Wed, 16 Dec 2026 17:26:02 GMT
server: uvicorn
content-length: 32
content-type: application/json

{"status":"ok","db":"connected"}
~~~

### Phase 2.3: Authentication with Argon2id and HMAC bearer token

Implemented `POST /auth/register`, `POST /auth/login`, and `GET /auth/me` in `backend/app/main.py` using `pwdlib[argon2]` (`argon2id`) for password hashing and HMAC-SHA256 bearer tokens signed with `AUTH_SECRET`. Verified on 2026-12-16.

~~~
$ curl -s -i -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"testuser","password":"Password123!"}'
HTTP/1.1 201 Created
date: Wed, 16 Dec 2026 18:05:51 GMT
server: uvicorn
content-length: 78
content-type: application/json

{"id":1,"username":"testuser","created_at":"2026-12-16T18:05:52.194319+00:00"}

$ curl -s -i http://localhost:8000/auth/me \
  -H "Authorization: Bearer $TOKEN"
HTTP/1.1 200 OK
date: Wed, 16 Dec 2026 18:29:41 GMT
server: uvicorn
content-length: 35
content-type: application/json

{"user_id":2,"username":"testuser"}

$ curl -s -i http://localhost:8000/auth/me \
  -H "Authorization: Bearer unvalid.token"
HTTP/1.1 401 Unauthorized
date: Wed, 16 Dec 2026 18:42:03 GMT
server: uvicorn
content-length: 45
content-type: application/json

{"detail":"Invalid token signature encoding"}
~~~

## Error log
| Date | Error | Fix |
|------|-------|-----|
| 2026-12-15 | `failed to connect to the docker API` on `docker build` | Docker Desktop was not running on Windows. Open it, then rerun the build. |
| 2026-12-15 | `ensurepip is not available` on `python3 -m venv .venv` | Ubuntu ships venv as a separate package: `sudo apt install python3.14-venv` |
| 2026-12-15 | `Could not find a version that satisfies the requirement psycopg-binary==3.2.4` on `docker build` | No such release for Python 3.14. Use a range starting at an available version: `psycopg[binary]>=3.2.10,<3.4` |
| 2026-12-15 | `/health/db` returns 503: `failed to resolve host 'vpcchat-db'` | The default Docker network does not resolve container names. Run `docker network create vpcchat-net`, then `docker network connect` both containers. |
