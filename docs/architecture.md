# Architecture

## Overview
Private Discord-like chat app inside an AWS VPC, reachable only over WireGuard VPN.
Region: eu-central-1 (Frankfurt)

## CIDR plan
| Name | CIDR | AZ | Purpose |
|------|------|----|---------|
| vpc | 10.0.0.0/16 | eu-central-1 (region) | Main VPC |
| pub-a | 10.0.1.0/24 | eu-central-1a | WireGuard EC2, NAT Gateway (if used) |
| priv-app-a | 10.0.11.0/24 | eu-central-1a | App EC2 (nginx + FastAPI, no public IP) |
| priv-db-a | 10.0.21.0/24 | eu-central-1a | RDS PostgreSQL (primary) |
| priv-db-b | 10.0.22.0/24 | eu-central-1b | Secondary private subnet for DB subnet group |

## Manually created resources
(to be filled in Phase 3, will be rebuilt with Terraform in Phase 5)
