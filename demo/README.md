# CloudPulse SRE - live demo

A deployed version of the toolkit in this repo: the same DNS, TCP, TLS and HTTP checks as
`cloudpulse/checks.py`, the same load harness as `loadtest/harness.py`, and the same log rules as
`cloudpulse/logalert.py`, run as serverless functions so anyone can try them from a browser.

Live: https://cloudpulse-sre-demo.vercel.app (see the deployment link on the repo).

## What it does

| Panel | What runs | Mirrors |
| --- | --- | --- |
| Diagnostics | DNS resolution, TCP connect, TLS certificate expiry, HTTP status and latency against the target you pick | `cloudpulse/checks.py` |
| Load test | A real burst of HTTP requests with p50/p95/p99, throughput and error rate, then the alarm verdict and the SNS payload it would publish | `loadtest/harness.py`, `terraform/modules/alerting` |
| Log scan | JSON-lines log parsing with error-volume and slow-request thresholds | `cloudpulse/logalert.py` |

## What it does not do

- It does not touch AWS. The Terraform in `terraform/` is validated in CI and never applied, so no
  VPC, RDS, EKS or CloudWatch resource exists. The alarm and SNS payload is built from the measured
  load-test result and is not published to a real topic.
- It is not the Python code running. The checks are reimplemented in `api/diag.js` for the serverless
  runtime; the Python modules remain the reference implementation and are what the unit tests cover.

## Guards

- Only `http` and `https` targets, only ports 80 and 443.
- Hostnames are resolved first and refused when any address is private, loopback, link-local or
  reserved, so the demo cannot be pointed at internal networks or cloud metadata.
- Load tests are capped at 100 requests and 10 workers, with a per-IP request limit.

## Files

```
api/diag.js      diagnostics, load test and log scan (one function, ?op=diag|load|logs)
api/health.js    the health endpoint the demo probes when you pick "this deployment"
public/index.html  the page
```

No build step, no dependencies.
