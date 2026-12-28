# Decisions

One line per decision, with the reason.

- Language: the repo and all docs are written in English.
- Backend: Python & FastAPI. Real-time chat needs many long-lived WebSocket connections; FastAPI supports WebSockets natively and lets WebSocket endpoints use Depends/Cookie/Query, which I will use to identify the connecting user. Suggested during planning; other FastAPI-specific reasons still to be verified.
- Database: PostgreSQL. Relational data (users, channels, messages) with concurrent reads and writes. Suggested during planning.
- Database driver: psycopg, the current official PostgreSQL driver for Python.
- Containers: Docker, to learn core DevOps tooling.
- Reverse proxy: Nginx is the single entry point. It serves the static files from frontend/ and forwards /auth, /channels, /health and /ws to the backend, which publishes no port to the host.
- No /api prefix: the API paths do not collide with static files, so the existing routes stay unchanged.
- Docker Compose: the database, backend and nginx start with one command, health checks control the startup order, and database data lives in a named volume.
- Cloud: AWS, because I already know it.
- Access control: WireGuard, the app is reachable only over VPN.
- Infrastructure as code: Terraform. Ansible will be added to the roadmap.
- Password storage: Argon2 via pwdlib, a slow memory-hard hash, so stolen hashes are expensive to crack.
- Sessions: own HMAC-signed token valid for 24 hours, to learn how tokens work. Downside: a single token cannot be revoked.
- Input rules: defined once in the Pydantic model, trimming happens before the length check, so a username of only spaces is rejected.
- WebSocket auth: the token is sent as the first message, not in the URL, because browsers cannot set an Authorization header on WebSockets and URLs end up in logs. No token within 5 seconds or an invalid one closes the connection with code 1008.
- Channel model: group chats and direct messages use the same tables, no roles. Anyone logged in can create a group channel, only its creator adds members. A direct chat is a two-member channel of type direct.
- Duplicate direct chats: direct_key (smaller id, colon, larger id) is UNIQUE and the insert uses ON CONFLICT DO NOTHING, so the database prevents duplicates even for simultaneous requests.
- Direct channels never accept extra members, so they always stay two people.
- WebSocket messages: membership is checked in the database on every message, not only at connect time, and the message is saved before it is delivered, only to members who are connected.
- Blocking database code inside WebSocket handlers runs with asyncio.to_thread, so one slow query does not freeze all connections.
- Message history: GET /channels/{id}/messages returns the newest 50 messages (limit 1-200), oldest first. A non-existing channel gives 404 and a non-member gets 403, which tells outsiders that a channel id exists; accepted for this project.
- Code layout: main.py only creates the app and includes routers; db.py holds the database connection, security.py holds password and token code, routers/ holds auth, channels and ws.
- Redis: not used for now. One backend instance is enough, and the in-memory connected dict in ws.py serves it. A second backend instance would need Redis pub/sub so messages reach users connected to the other instance. Planned as optional step 2.10.
- Frontend: plain HTML, CSS, and JavaScript in frontend/, served only by nginx. Single-page layout with two sections toggled via hidden.
- Auth token storage: localStorage (acceptable for a private VPN-gated project; sessionStorage and JWT remain open).
- Leaving: closing a DM only hides it; when the group creator leaves, all memberships are removed (the group closes for everyone) but messages stay in the database. No roles.
- Adding people: DMs and group members are added by typing a username; there is no list of all users. Only the creator adds members; members can see their group's member list.

Known weaknesses (to fix later): tokens cannot be revoked one by one.

Open: JWT library instead of own token, NAT option, region, WireGuard routing to the VPC (MASQUERADE or route table), Terraform and Ansible intro study before phase 5.
