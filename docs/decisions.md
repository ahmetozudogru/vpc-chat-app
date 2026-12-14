# Decisions

One line per decision, with the reason.

- Language: the repo and all docs are written in English.
- Backend: Python & FastAPI. Real-time chat needs many long-lived WebSocket connections; FastAPI supports WebSockets natively and lets WebSocket endpoints use Depends/Cookie/Query, which I will use to identify the connecting user. Suggested during planning; other FastAPI-specific reasons still to be verified.
- Database: PostgreSQL. Relational data (users, messages) with concurrent reads and writes. Suggested during planning.
- Containers: Docker, to learn core DevOps tooling.
- Reverse proxy: Nginx, serves the frontend and forwards /api and WebSocket traffic.
- Cloud: AWS, because I already know it.
- Access control: WireGuard, the app is reachable only over VPN.
- Infrastructure as code: Terraform. Ansible will be added to the roadmap.

Open: Redis role (decide when WebSocket works), frontend choice, NAT option, region.
