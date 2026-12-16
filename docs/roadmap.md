## Roadmap



Estimated durations assume 1-2 hours of study per day.



| Phase | Duration | Content | Status |
|---|---|---|---|
| 0 | 2-4 days | Finish remaining AWS course sections | Done |
| 1 | 1-1.5 weeks | Docker and Linux basics | Done |
| 2 | 2-3 weeks | Local MVP with docker-compose: Nginx, API, PostgreSQL, Redis | In progress |
| 3 | 1-2 weeks | Manual AWS setup: VPC, subnets, security groups, EC2, RDS, S3, IAM | Todo |
| 4 | 1 week | WireGuard VPN, private-only access | Todo |
| 5 | 1-2 weeks | Rebuild the infrastructure with Terraform | Todo |
| 6 | 1 week | CI/CD with GitHub Actions, CloudWatch and Budget alarms, documentation | Todo |
| 7 (optional) | - | Public access: ALB, ACM, Route 53 | Todo |

### Phase 2 breakdown

- [x] 2.0 Repo preparation: SSH to GitHub, .gitignore, docs skeleton
- [x] 2.1 Backend skeleton: FastAPI with /health, Dockerfile
- [x] 2.2 PostgreSQL container, .env and .env.example, users and messages tables
- [x] 2.3 Authentication: register and login with hashed passwords
- [ ] 2.4 WebSocket messaging, messages saved to the database
- [ ] 2.5 Redis pub/sub for message distribution (if the Redis decision says yes)
- [ ] 2.6 Frontend: login screen, channel, message box, message list
- [ ] 2.7 Nginx: static files, /api and WebSocket proxying
- [ ] 2.8 Compose layout: one docker-compose.yml, network, volume, healthcheck
- [ ] 2.9 README: setup and run steps
