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
  -d '{"username":"testuser","password":<test-password>"}'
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

### Phase 2.4: Channels and channel-based WebSocket

Implemented in `backend/app/routers/channels.py` and `backend/app/routers/ws.py` (commits 38808af, 9a4881a, 8dded76, 727dde4). Schema in `backend/db/schema.sql` has four tables: users, channels, channel_members, messages. Verified on 2026-12-19 with small test scripts kept outside the repo; passwords were typed at the prompt and are not shown here.

Add member to a group channel (channel 1 was created by `deneme`). Order of results: not creator 403, creator 201 (in a later run, user `ali` was already a member, so 409 appeared instead), duplicate 409, missing channel 404, missing user 404:

~~~
$ python3 ~/test_members.py
OK | expected 403 got 403 | 1 ali adds deneme to channel 1 | {"detail":"Not allowed to add members"}
MISMATCH | expected 201 got 409 | 2 deneme adds ali to channel 1 | {"detail":"Already a member"}
OK | expected 409 got 409 | 3 deneme adds ali again | {"detail":"Already a member"}
OK | expected 404 got 404 | 4 deneme adds ali to channel 9999 | {"detail":"Channel not found"}
OK | expected 404 got 404 | 5 deneme adds unknown user | {"detail":"User not found"}
~~~

The 201 case was proven with a fresh user `veli`, who first had no channels, then was added, then saw the channel in the own list:

~~~
$ python3 ~/test_veli.py
veli channels BEFORE: [] (expected: 1 not in list)
OK | expected 201 got 201 | {"channel_id":1,"username":"veli"}
veli channels AFTER: [1] (expected: 1 in list)
~~~

Direct chat: the same channel id comes back from both directions, so no duplicate is created. Opening a chat with yourself gives 400, an unknown user 404:

~~~
$ python3 ~/test_direct.py
OK | expected 201 got 201 | 1 deneme opens direct with ali | {"id":2,"type":"direct","with":"ali"}
OK | expected 200 got 200 | 2 deneme opens it again | {"id":2,"type":"direct","with":"ali"}
OK | expected 200 got 200 | 3 ali opens direct with deneme | {"id":2,"type":"direct","with":"deneme"}
OK | expected 400 got 400 | 4 deneme opens direct with self | {"detail":"Cannot open a direct chat with yourself"}
OK | expected 404 got 404 | 5 deneme opens direct with unknown | {"detail":"User not found"}
~~~

Adding a member to a direct channel is refused (the caller is the creator, so only the type check can cause this 403):

~~~
$ curl -sS -i -X POST -H "Content-Type: application/json" -H "Authorization: Bearer $TOKEN" -d '{"username":"veli"}' http://localhost:8000/channels/2/members
HTTP/1.1 403 Forbidden
date: Sat, 19 Dec 2026 18:44:57 GMT
server: uvicorn
content-length: 39
content-type: application/json

{"detail":"Not allowed to add members"}
~~~

WebSocket: messages go only to members of the channel. `veli` is a member of channel 1 but not of channel 2. A non-member gets an error, and a message without `channel_id` gets an error while the server stays up:

~~~
$ docker exec -it vpcchat-backend python /tmp/test_ws.py
1 deneme -> channel 1 (expect deneme and ali get it, veli too since veli is member)
   deneme received: message hello group
   ali received: message hello group
   veli received: message hello group
2 veli -> channel 2 (expect error: not a member)
   veli received: error Not a member of this channel
3 deneme -> channel 2 (expect deneme and ali get it, veli nothing)
   deneme received: message hello direct
   ali received: message hello direct
   veli received: nothing
4 bad message from deneme (expect error: invalid format)
   deneme received: error Invalid message format
~~~

Messages are saved only when accepted. After the run above, exactly the two accepted messages were in the table, the rejected ones were not:

~~~
$ docker exec vpcchat-db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT id, user_id, channel_id, content FROM messages ORDER BY id;"'
 id | user_id | channel_id |   content
----+---------+------------+--------------
  1 |       1 |          1 | hello group
  2 |       1 |          2 | hello direct
(2 rows)
~~~

Message history: members can read, non-members get 403, unknown channel 404, `limit=0` is rejected with 422:

~~~
$ python3 ~/test_history.py
OK | expected 200 got 200 | 1 deneme reads channel 1 | [{"id":1,"channel_id":1,"username":"deneme","text":"hello group","created_at":"2026-12-19T20:35:06.882895+00:00"}]
OK | expected 200 got 200 | 2 ali reads channel 2 | [{"id":2,"channel_id":2,"username":"deneme","text":"hello direct","created_at":"2026-12-19T20:35:06.922960+00:00"}]
OK | expected 403 got 403 | 3 veli reads channel 2 (not a member) | {"detail":"Not a member of this channel"}
OK | expected 404 got 404 | 4 deneme reads channel 9999 | {"detail":"Channel not found"}
OK | expected 422 got 422 | 5 deneme reads channel 1 with limit=0 | {"detail":[{"type":"greater_than_equal","loc":["query","limit"],"msg":"Input should be greater than or equal to 1","input":"0","ctx":{"ge":1}}]}
~~~

Order and limit: after three more messages in channel 1, `limit=2` returned only the newest two, oldest first:

~~~
$ docker exec -it vpcchat-backend python /tmp/test_order.py
count: 2 (expected 2)
texts: ['order two', 'order three'] (expected ['order two', 'order three'])
~~~

Follow-up checks for the three items that were not verified earlier:

1. A WebSocket that sends no token is closed after 5 seconds with code 1008:

~~~
$ docker exec vpcchat-backend python /tmp/test_timeout.py
closed after 5.0 seconds
code: 1008
~~~

2. A login with a username of only spaces returns 422, and the reason is the username length, not the password (headers other than the status line omitted):

~~~
$ curl -i -X POST http://localhost:8000/auth/login -H 'Content-Type: application/json' -d '{"username":"    ","password":"dummy-pass-123"}'
HTTP/1.1 422 Unprocessable Content
{"detail":[{"type":"string_too_short","loc":["body","username"],"msg":"String should have at least 3 characters","input":"    ","ctx":{"min_length":3}}]}
~~~

3. The WebSocket stays open after invalid messages (bad JSON, missing text, blank text):

~~~
$ docker exec -it vpcchat-backend python /tmp/test_invalid.py
first reply: {"type":"ready","username":"deneme"}
bad JSON -> {"type":"error","detail":"Invalid message format"}
missing text -> {"type":"error","detail":"Invalid message format"}
blank text -> {"type":"error","detail":"Text must be 1-2000 characters"}
PASS: connection stayed open after 3 invalid messages
~~~

Not verified yet: two concurrent requests creating a single direct channel through ON CONFLICT, and the CHECK and UNIQUE rules seen on the live table with `\d channels`.

### Phase 2.6 to 2.9: Frontend, Nginx and Docker Compose

Verified on 2026-12-28. All three services are healthy and only nginx publishes a host port (IMAGE, COMMAND and CREATED columns omitted):

~~~
$ docker compose ps
NAME                             SERVICE           STATUS                        PORTS
vpc-chat-app-vpcchat-backend-1   vpcchat-backend   Up About a minute (healthy)   8000/tcp
vpc-chat-app-vpcchat-db-1        vpcchat-db        Up About a minute (healthy)   5432/tcp
vpc-chat-app-vpcchat-nginx-1     vpcchat-nginx     Up 55 seconds (healthy)       0.0.0.0:8080->80/tcp, [::]:8080->80/tcp
~~~

Nginx serves the frontend and forwards API requests to the backend (some headers omitted):

~~~
$ curl -I http://localhost:8080/
HTTP/1.1 200 OK
Server: nginx/1.31.10
Content-Type: text/html

$ curl -i http://localhost:8080/health/db
HTTP/1.1 200 OK
Server: nginx/1.31.10

{"status":"ok","db":"connected"}
~~~

Registration: a new username gives 201, the same username again 409, a too short username 422. The password was read into `$PW` with `read -s`:

~~~
$ curl -i -X POST http://localhost:8080/auth/register -H "Content-Type: application/json" -d "{\"username\":\"kanit1\",\"password\":\"$PW\"}"
HTTP/1.1 201 Created
{"id":3,"username":"kanit1","created_at":"2026-12-28T18:12:21.020897+00:00"}

(same command again)
HTTP/1.1 409 Conflict
{"detail":"Username already exists"}

(username "ab")
HTTP/1.1 422 Unprocessable Content
{"detail":[{"type":"string_too_short","loc":["body","username"],"msg":"String should have at least 3 characters","input":"ab","ctx":{"min_length":3}}]}
~~~

### Phase 3.4: Security groups, EC2 and SSH ProxyJump

Security groups (inbound rules):

- `vpc-chat-vpn-sg`: TCP 22 from my IP, UDP 51820 from 0.0.0.0/0
- `vpc-chat-app-sg`: TCP 22 and 80 from `vpc-chat-vpn-sg`
- `vpc-chat-db-sg`: TCP 5432 from `vpc-chat-app-sg`

EC2 instances (t3.micro, key pair `vpc-chat-key`):

- `vpc-chat-vpn`: pub-a, public IP (changes after stop/start)
- `vpc-chat-app`: priv-app-a, 10.0.11.199, no public IP, Ubuntu 26.04.1 LTS

The hosts `vpc-vpn` and `vpc-app` are defined in `~/.ssh/config`; `vpc-app` uses `ProxyJump vpc-vpn`.

Verification: `ssh vpc-app` followed by `hostname -I` returned `10.0.11.199`.

### Phase 3.5: NAT, Docker and repository on the app server

- NAT Gateway `vpc-chat-nat` in pub-a with an Elastic IP
- Route table `vpc-chat-private-rt`: 0.0.0.0/0 to the NAT Gateway, associated with priv-app-a only
- Docker Engine 29.10.2 and Compose v5.8.1 installed from Docker's apt repository
- Repository cloned over HTTPS to `~/vpc-chat-app`

Verification: `curl -I https://download.docker.com` returned 200, `docker run --rm hello-world` succeeded, and the clone was at commit `a80a09f`.

Cleanup: NAT Gateway deleted, Elastic IP released, default route removed. Recreate them when the app server needs internet access again.

### Phase 3.6: RDS and AWS Compose layout

- DB subnet group `vpc-chat-db-subnet-group`: priv-db-a (10.0.21.0/24), priv-db-b (10.0.22.0/24)
- RDS `vpc-chat-db`: PostgreSQL 17.12, db.t4g.micro, eu-central-1a, security group `vpc-chat-db-sg`, no public access
- `docker-compose.aws.yml`: no database container, nginx published on port 80
- `.env` created by hand on the app server (`DATABASE_URL` with `sslmode=require`, `AUTH_SECRET`), mode 600
- `schema.sql` applied once with `psql` from a temporary `postgres:17` container
- Start: `docker compose -f docker-compose.aws.yml up -d --build`

Verification: `/health/db` returned `"db":"connected"`; `curl http://10.0.11.199/health` returned 200 from the VPN server and timed out from the local machine; the RDS endpoint resolved to 10.0.21.138.

Cleanup: NAT Gateway deleted, Elastic IP released, default route removed.

## Error log
| Date | Error | Fix |
|------|-------|-----|
| 2026-12-15 | `failed to connect to the docker API` on `docker build` | Docker Desktop was not running on Windows. Open it, then rerun the build. |
| 2026-12-15 | `ensurepip is not available` on `python3 -m venv .venv` | Ubuntu ships venv as a separate package: `sudo apt install python3.14-venv` |
| 2026-12-15 | `Could not find a version that satisfies the requirement psycopg-binary==3.2.4` on `docker build` | No such release for Python 3.14. Use a range starting at an available version: `psycopg[binary]>=3.2.10,<3.4` |
| 2026-12-15 | `/health/db` returns 503: `failed to resolve host 'vpcchat-db'` | The default Docker network does not resolve container names. Run `docker network create vpcchat-net`, then `docker network connect` both containers. |
| 2026-12-19 | `-bash: !\: event not found` when a command contains a password with `!` inside double quotes | Bash history expansion treats `!` in double quotes as a history call and cancels the command. Read the password with `read -s -p "password: " PW` and use `$PW`, or use single quotes. |
| 2026-12-19 | `ModuleNotFoundError: No module named 'websockets'` when running a WebSocket test with the WSL `python3`; `docker exec -it ... python - < file` fails with `cannot attach stdin to a TTY-enabled container` | The package exists only inside the backend image. Copy the script with `docker cp script.py vpcchat-backend:/tmp/script.py`, then run `docker exec -it vpcchat-backend python /tmp/script.py`. |
