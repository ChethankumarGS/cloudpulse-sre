# CloudPulse SRE: AWS Terraform Stack, Load Harness and Self-Service Diagnostics
**Live demo:** https://cloudpulse-sre-demo.vercel.app runs the checks, the load harness and the log scanner as a serverless demo (source in `demo/`).

A reference stack and toolkit for running a small service on AWS: Terraform for the VPC, PostgreSQL (RDS),
a Kubernetes cluster (EKS) and CloudWatch alerting, plus a Python load-test harness and a Python
self-service diagnostic CLI.

## What is in the repo

| Piece | What it is | Verified |
| --- | --- | --- |
| `terraform/` | Root config plus four modules: `network` (VPC, public and private subnets, NAT, routes), `database` (RDS PostgreSQL 16, private, encrypted, only reachable from the cluster security group), `eks` (cluster, managed node group, IAM roles) and `alerting` (SNS topic with email subscription, CloudWatch alarms for DB CPU and free storage, log metric filter and alarm for error volume) | `terraform fmt`, `init` and `validate` pass locally and in CI. **Never applied**: no AWS account was used, so nothing here has been created on AWS and the plan and apply behaviour is untested |
| `k8s/` | Deployment (probes, resource limits), Service and CPU-based HorizontalPodAutoscaler for the sample service | YAML parses in tests. **Not applied to a cluster** |
| `docker/` | Dockerfile and `docker-compose.yml` (sample health service plus PostgreSQL 16) for local use | **Not built or run in CI** |
| `loadtest/harness.py` | Threaded HTTP load harness. Reports requests per second, error rate and p50/p95/p99, and exits non-zero when a p95 or error-rate limit is exceeded | Yes, unit tests against a local server |
| `cloudpulse/` | Self-service diagnostic CLI: DNS, TCP, HTTP latency, TLS certificate expiry, optional PostgreSQL port check and a JSON-lines log scan with error and slow-request alert thresholds | Yes, unit tests. The TLS check is only tested for the expiry calculation, not against a live TLS server |

## Limits (read this)

- Terraform is **validated, not applied**. Running `terraform apply` creates paid AWS resources (NAT gateway,
  EKS control plane, RDS and nodes). Review the plan first. The database password comes from
  `TF_VAR_db_password` and is never stored in the repo.
- The EKS module is a minimal cluster. It has no ingress controller, no cluster add-ons and no IRSA roles.
- The "service" in `docker/` is a small stand-in health server, not a real application.
- Alerting is CloudWatch alarms and a log scanner. The repo does not run Prometheus or a tracing backend.
- DNS, load balancing, TLS and security-group baselines appear as the VPC and security-group rules in Terraform
  and the checks in the CLI. There is no Route 53 zone, load balancer or ACM certificate in the Terraform.
- The repo does not measure how much environment spin-up or triage time it saves, and makes no such claim.

## Use it

Diagnostics and load test (no AWS needed):

```
python docker/health_server.py &
python -m loadtest.harness http://127.0.0.1:8080/health --requests 300 --workers 10 --max-p95-ms 300
python -m cloudpulse diag http://127.0.0.1:8080/health
python -m cloudpulse logs app.log --error-threshold 5
python -m unittest discover -s tests -v
```

Example output on a laptop (numbers vary):

```
{ "requests": 300, "errors": 0, "rps": 1837.6, "p50_ms": 4.9, "p95_ms": 9.0, "p99_ms": 10.5 }
[OK  ] dns           127.0.0.1
[OK  ] tcp-service   127.0.0.1:8080 reachable
[OK  ] http          status 200, 2.2 ms (limit 500 ms)
[OK  ] logs          no alerts
```

Terraform (validate only):

```
cd terraform
terraform init -backend=false
terraform validate
```

## Layout

```
terraform/   root config + modules/{network,database,eks,alerting}
k8s/         deployment, service, hpa
docker/      Dockerfile, docker-compose.yml, health_server.py
loadtest/    harness.py
cloudpulse/  CLI: checks, logalert, cli
tests/       unittest suite (13 tests)
.github/workflows/ci.yml   terraform fmt/validate and unit tests
```
