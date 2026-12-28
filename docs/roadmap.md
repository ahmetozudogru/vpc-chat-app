## Roadmap



Estimated durations assume 1-2 hours of study per day.



| Phase | Duration | Content | Status |
|---|---|---|---|
| 0 | 2-4 days | Finish remaining AWS course sections | Done |
| 1 | 1-1.5 weeks | Docker and Linux basics | Done |
| 2 | 2-3 weeks | Local MVP with docker-compose: Nginx, API, PostgreSQL (Redis optional, step 2.10) | Done |
| 3 | 1-2 weeks | Manual AWS setup: VPC, subnets, security groups, EC2, RDS, S3, IAM | In Progress |
| 4 | 1 week | WireGuard VPN, private-only access | Todo |
| 5 | 1-2 weeks | Rebuild the infrastructure with Terraform, then configure servers with Ansible | Todo |
| 6 | 1 week | CI/CD with GitHub Actions, CloudWatch and Budget alarms, documentation | Todo |
| 7 (optional) | - | Public access: ALB, ACM, Route 53 | Todo |

### Phase 2 breakdown

- [x] 2.0 Repo preparation: SSH to GitHub, .gitignore, docs skeleton
- [x] 2.1 Backend skeleton: FastAPI with /health, Dockerfile
- [x] 2.2 PostgreSQL container, .env and .env.example, users and messages tables
- [x] 2.3 Authentication: register and login with hashed passwords
- [x] 2.4 Channels and real-time messaging
  - [x] 2.4a Authenticated /ws (token as first message)
  - [x] 2.4b Broadcast to all connected clients (single shared room)
  - [x] 2.4c Channel schema: channels, channel_members, messages(channel_id)
  - [x] 2.4d Split code into db.py, security.py and routers/
  - [x] 2.4e POST and GET /channels
  - [x] 2.4f POST /channels/{id}/members (creator only)
  - [x] 2.4g Direct chats: two-member direct channel, direct_key prevents duplicates
  - [x] 2.4h Channel-based WebSocket, messages saved, GET /channels/{id}/messages
  - [x] 2.4i Evidence in runbook.md, decisions.md and roadmap.md updated
- [x] 2.6 Frontend: auth, channel list, direct/group chats, message box, message list
  - [x] 2.6a Serve static frontend files from backend
  - [x] 2.6b Login form and auth flow (localStorage)
  - [x] 2.6c Dark theme stylesheet
  - [x] 2.6d Channel list and session restore (/auth/me)
  - [x] 2.6e Message history, composer, and live WebSocket (/ws)
  - [x] 2.6f Leave group / close DM (hidden flag for DMs; group closes for everyone when creator leaves)
  - [x] 2.6g Register UI (toggle on login screen, POST /auth/register)
  - [x] 2.6h Direct chat creation by username (unhide if previously closed)
  - [x] 2.6i Group creation, add member by username and member list
- [x] 2.7 Nginx: static files, API and WebSocket proxying
- [x] 2.8 Compose layout: one docker-compose.yml, network, named volume, healthcheck
- [x] 2.9 README: setup and run steps
- [ ] 2.10 (optional) Redis pub/sub for message distribution, only if a second backend instance is needed (see decisions.md)

### Phase 3 breakdown

One sub-phase is meant to fit in one session.

- [x] 3.1 Account safety: root MFA, AWS Budgets alert, admin user for daily work
- [x] 3.2 Region and CIDR plan in architecture.md
- [x] 3.3 VPC, subnets, Internet Gateway, route tables
- [ ] 3.4 Security groups, two EC2 instances, SSH with ProxyJump
- [ ] 3.5 NAT, Docker and repo on the private instance
- [ ] 3.6 RDS, apply schema.sql, Compose layout for RDS
- [ ] 3.7 S3, least-privilege IAM role, evidence and tag

### Phase 4 breakdown

- [ ] 4.1 WireGuard server setup
- [ ] 4.2 Routing and Windows client
- [ ] 4.3 VPN on/off test, evidence and tag

### Phase 5 breakdown

- [ ] 5.1 Terraform basics
- [ ] 5.2 Network code
- [ ] 5.3 Security groups and EC2
- [ ] 5.4 RDS, S3 and IAM
- [ ] 5.5 Ansible basics
- [ ] 5.6 Docker and WireGuard playbooks
- [ ] 5.7 App deployment and Ansible Vault
- [ ] 5.8 Rebuild from scratch, evidence and tag

### Phase 6 breakdown

- [ ] 6.1 GitHub Actions
- [ ] 6.2 CloudWatch
- [ ] 6.3 Database backup to S3
- [ ] 6.4 Final documentation and tag
