# vpc-chat-app

A Discord-like web chat app. The goal is to run it inside a private AWS VPC,
reachable only through a WireGuard VPN. It currently runs locally with Docker Compose.

## Features

- Register and log in
- Group chats and direct messages
- Real-time messaging over WebSocket with message history

## Architecture (local)

Browser -> Nginx (port 8080) -> FastAPI backend -> PostgreSQL

Nginx serves the static frontend and proxies API and WebSocket requests.

## Run locally

Requires Git and Docker with Docker Compose.

    git clone https://github.com/ahmetozudogru/vpc-chat-app.git
    cd vpc-chat-app
    cp .env.example .env

Edit `.env`: set a new database password (in both `POSTGRES_PASSWORD` and
`DATABASE_URL`) and a long random `AUTH_SECRET`. Then start the app:

    docker compose up -d --build
    docker compose ps

Open http://localhost:8080.

## Stop

    docker compose down

Data is kept in a named volume. `docker compose down -v` deletes it.
The database schema is applied only when the volume is empty.

## Tech stack

Python (FastAPI), PostgreSQL, Nginx, Docker Compose

Planned: AWS (VPC, EC2, RDS, S3), WireGuard, Terraform, Ansible

## Status

Work in progress. See [docs/roadmap.md](docs/roadmap.md) for the plan.
