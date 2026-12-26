# OrbitDesk — AI-Powered IT Helpdesk Platform

A practical three-tier application for an enterprise IT support team. Employees raise incidents; support engineers manage the ticket lifecycle; an AI assistant analyses each ticket and recommends a category, priority and first troubleshooting steps.

> **Portfolio project:** React + FastAPI + PostgreSQL + OpenAI Responses API + Docker + Jenkins + Trivy + Amazon ECR + Helm + Argo CD + Kubernetes + Prometheus.

## 1. What problem does it solve?

In a normal service desk, an engineer reads every new issue, decides which queue should own it, estimates urgency and writes the first troubleshooting checklist. OrbitDesk accelerates that first-line triage.

Example employee ticket:

> “I cannot connect to the company VPN. It says authentication failed after I changed my password.”

The AI assistant returns a concise summary, a suggested category such as `VPN / Authentication`, a recommended priority and practical checks for the support engineer. The recommendation is saved with the ticket, while the engineer retains control of the ticket status and final decision.

## 2. Architecture

```mermaid
flowchart TB
    U[Employee / Support Engineer] --> FE[React UI served by Nginx\nTier 1 — Presentation]
    FE -->|REST /api/v1| API[FastAPI service\nTier 2 — Application]
    API --> DB[(PostgreSQL\nTier 3 — Data)]
    API -->|Ticket description| AI[OpenAI Responses API]
    AI -->|Summary, category, priority, suggested steps| API
    API --> DB
    PROM[Prometheus] -->|/metrics| API
    GRAF[Grafana] --> PROM
```

### Three tiers

| Tier | Technology | Responsibility |
|---|---|---|
| Presentation | React + Nginx | Ticket form, dashboard, AI result panel and status updates |
| Application | Python + FastAPI | REST APIs, validation, business logic, AI integration and metrics |
| Data | PostgreSQL | Ticket details, status and persisted AI recommendations |

**Important network design:** the browser calls a same-origin `/api` path. Nginx reverse-proxies that path to FastAPI. In Compose and Kubernetes, the browser does not need direct access to the backend container or pod.

## 3. Where AI is used

The backend calls the OpenAI **Responses API** when `OPENAI_API_KEY` is configured. The model is instructed to return a compact JSON result containing:

- `summary` — a short technical summary.
- `category` — the likely support queue.
- `priority` — a suggested urgency level.
- `suggested_steps` — three to five safe diagnostic steps.

If no API key is provided, the app uses a small deterministic rule-based demo classifier. The UI and API label this as `demo-rules (offline; not generative AI)` so it is not confused with a real model response. Configure an API key to demonstrate genuine generative AI.

AI output is advisory. Do not send passwords, access tokens, private employee data or confidential production logs to an external model. Review your organisation's data policy before using real tickets. The application never changes an account, grants access or resolves a ticket automatically based on AI output.

## 4. Repository layout

```text
ai-helpdesk-platform/
├── backend/
│   ├── app/
│   │   ├── ai_service.py       # OpenAI Responses API + offline demo classifier
│   │   ├── config.py           # Environment-based configuration
│   │   ├── database.py         # SQLAlchemy engine and DB session
│   │   ├── main.py             # FastAPI endpoints and Prometheus metrics
│   │   ├── models.py           # Ticket table
│   │   └── schemas.py          # Request/response validation
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/                    # React dashboard and API client
│   ├── Dockerfile
│   └── nginx.conf               # /api reverse proxy to backend service
├── helm/ai-helpdesk/            # Deployments, Services, HPA, Ingress, ServiceMonitor
├── argocd/application.yaml      # Argo CD Application
├── compose.yaml                 # Local three-container environment
├── Jenkinsfile                  # CI, security checks, image publishing
└── README.md
```

## 5. Run locally with Docker Compose

### Prerequisites

- Docker Desktop or Docker Engine with the Compose plugin.
- An OpenAI API key only when you want real AI analysis. The offline demo mode works without one.

### Start the application

```bash
# 1. Clone the repository
git clone https://github.com/YOUR_GITHUB_USERNAME/ai-helpdesk-platform.git
cd ai-helpdesk-platform

# 2. Create your local environment file
cp .env.example .env

# 3. Optional: edit .env and set OPENAI_API_KEY=your_key
# Keep .env private. Never commit it to Git.

# 4. Build and start frontend, backend and database
docker compose up --build -d

# 5. Check container status and logs
docker compose ps
docker compose logs -f backend
```

Open these URLs:

- Frontend: http://localhost:8080
- FastAPI Swagger UI: http://localhost:8000/docs
- API readiness: http://localhost:8000/health/ready
- Prometheus metrics: http://localhost:8000/metrics

### Test the end-to-end flow

1. Open the frontend and create a ticket with title `VPN authentication failing`.
2. Use a description such as `Authentication failed after I changed my company password. I cannot connect to the VPN.`
3. Select the ticket from the ticket list.
4. Click **Run AI triage**.
5. Inspect the suggested category, priority and first troubleshooting checks.
6. Change the ticket status to `In Progress`, then `Resolved`.
7. Refresh the browser. Ticket and analysis details should still be present because they are persisted in PostgreSQL.

### Verify with curl

```bash
# Readiness check
curl http://localhost:8000/health/ready

# Create a ticket
curl -X POST http://localhost:8000/api/v1/tickets \
  -H 'Content-Type: application/json' \
  -d '{"title":"VPN authentication failing","requester":"Alex Employee","description":"Authentication failed after I changed my company password. I cannot connect to the VPN."}'

# List tickets
curl http://localhost:8000/api/v1/tickets

# Run AI analysis (replace 1 with the returned ticket ID)
curl -X POST http://localhost:8000/api/v1/tickets/1/analyze

# Inspect Prometheus metrics
curl http://localhost:8000/metrics
```

Stop the environment:

```bash
docker compose down

# Remove the local PostgreSQL data volume as well (destructive)
docker compose down -v
```

## 6. Run backend tests without Docker

```bash
cd backend
python -m venv .venv

# Linux/macOS
source .venv/bin/activate

# Windows PowerShell
# .venv\Scripts\Activate.ps1

pip install -r requirements.txt
pytest -q
```

The current unit tests cover the offline classifier. Add API integration tests and mock OpenAI Responses API calls before treating this as a production service.

## 7. Container build commands

Run from the repository root:

```bash
docker build -t ai-helpdesk-backend:dev ./backend
docker build -t ai-helpdesk-frontend:dev ./frontend

docker run --rm -p 8000:8000 \
  -e DATABASE_URL='sqlite:////tmp/helpdesk.db' \
  ai-helpdesk-backend:dev
```

For a standalone frontend container, it expects a service called `backend` on the same Docker network. Compose already provides this service name and network.

## 8. Kubernetes deployment with Helm

The chart deploys frontend and backend separately. PostgreSQL is intentionally external in the cluster design: use Amazon RDS for PostgreSQL (or another managed PostgreSQL service), rather than running the demo database as an unprotected pod.

### Build and push images to ECR

Create two ECR repositories, build the images and push them with a unique Git commit tag:

```bash
export AWS_REGION=ap-south-1
export AWS_ACCOUNT_ID=YOUR_AWS_ACCOUNT_ID
export ECR_REGISTRY="$AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com"
export IMAGE_TAG=$(git rev-parse --short=8 HEAD)

aws ecr get-login-password --region "$AWS_REGION" | \
  docker login --username AWS --password-stdin "$ECR_REGISTRY"

aws ecr create-repository --repository-name ai-helpdesk-backend --region "$AWS_REGION" || true
aws ecr create-repository --repository-name ai-helpdesk-frontend --region "$AWS_REGION" || true

docker build -t "$ECR_REGISTRY/ai-helpdesk-backend:$IMAGE_TAG" ./backend
docker build -t "$ECR_REGISTRY/ai-helpdesk-frontend:$IMAGE_TAG" ./frontend

docker push "$ECR_REGISTRY/ai-helpdesk-backend:$IMAGE_TAG"
docker push "$ECR_REGISTRY/ai-helpdesk-frontend:$IMAGE_TAG"
```

### Create namespace and secrets

The secret must contain `DATABASE_URL`. Add `OPENAI_API_KEY` for real model analysis. Keep secrets out of Helm values and Git. In AWS, prefer Secrets Manager / Parameter Store with the Secrets Store CSI Driver or External Secrets Operator.

```bash
kubectl create namespace ai-helpdesk

kubectl -n ai-helpdesk create secret generic helpdesk-secrets \
  --from-literal=DATABASE_URL='postgresql+psycopg://DB_USER:DB_PASSWORD@RDS_ENDPOINT:5432/DB_NAME' \
  --from-literal=OPENAI_API_KEY='YOUR_OPENAI_API_KEY'
```

### Update chart image references and install

Edit `helm/ai-helpdesk/values.yaml` with your ECR repositories and image tag, then run:

```bash
helm lint helm/ai-helpdesk
helm template ai-helpdesk helm/ai-helpdesk -n ai-helpdesk

helm upgrade --install ai-helpdesk helm/ai-helpdesk \
  --namespace ai-helpdesk --create-namespace

kubectl get deployments,services,pods -n ai-helpdesk
kubectl port-forward -n ai-helpdesk svc/frontend 8080:80
```

Open http://localhost:8080. The chart includes backend readiness/liveness probes, resource requests and limits, a backend HPA, and optional Ingress / Prometheus Operator ServiceMonitor resources. HPA requires metrics-server; ServiceMonitor requires the Prometheus Operator CRDs.

## 9. Jenkins CI/CD workflow

The sample `Jenkinsfile` demonstrates this flow:

```mermaid
flowchart LR
    A[GitHub push / PR] --> B[Jenkins checkout]
    B --> C[Backend unit tests]
    C --> D[Frontend build]
    D --> E[SonarQube - optional]
    E --> F[OWASP Dependency-Check]
    F --> G[Trivy filesystem scan]
    G --> H[Docker build]
    H --> I[Trivy image scan]
    I --> J[Push images to ECR]
    J --> K[Update Helm image tags in Git]
    K --> L[Argo CD detects Git change]
    L --> M[Deploy to EKS]
```

### Jenkins prerequisites

- Jenkins agent with Docker, AWS CLI, Trivy and access to the source repository.
- AWS IAM role attached to the agent (recommended) with ECR push permissions. Avoid hard-coded AWS access keys.
- SonarQube server and scanner configured as `sonarqube` if `RUN_SONAR` is enabled.
- OWASP Dependency-Check Jenkins plugin and installation named `OWASP-Dependency-Check` if `RUN_OWASP` is enabled.
- For production GitOps automation, configure a separate protected GitOps update step or Argo CD Image Updater to commit the new image tag. The sample pipeline deliberately stops at a clear GitOps hand-off rather than silently rewriting a protected branch.

The pipeline has `PUSH_TO_ECR` disabled by default. Configure the ECR account/region values in the Jenkinsfile before enabling it. The `GitOps hand-off` stage prints the image tag; update the two image tags in Helm values and commit the change. Argo CD then reconciles the cluster to Git.

## 10. Argo CD GitOps deployment

1. Install Argo CD into the cluster and expose its UI/API securely.
2. Replace `YOUR_GITHUB_USERNAME` in `argocd/application.yaml` with your GitHub repository owner.
3. Ensure the repo is accessible to Argo CD. Configure a repository credential for private repositories.
4. Create the namespace and `helpdesk-secrets` as described above.
5. Apply the application:

```bash
kubectl apply -f argocd/application.yaml
kubectl get applications -n argocd
```

Argo CD watches `helm/ai-helpdesk`. With automated sync enabled, a committed Helm values change is reconciled into the `ai-helpdesk` namespace. `prune` and `selfHeal` are enabled in this sample; review those behaviours before using them in a production cluster.

## 11. Monitoring and operational checks

The API exposes Prometheus metrics at `/metrics`, including:

- `helpdesk_http_requests_total` — request count by method, path and status.
- `helpdesk_http_request_duration_seconds` — request duration histogram.
- `helpdesk_ai_analysis_total` — AI analysis attempts by provider and result.

The Helm chart adds Prometheus scrape annotations and an optional `ServiceMonitor`. Set `serviceMonitor.enabled=true` only if the Prometheus Operator is installed and configure the `release` label to match your Prometheus instance.

Useful Kubernetes commands:

```bash
kubectl get pods -n ai-helpdesk
kubectl describe pod -n ai-helpdesk <pod-name>
kubectl logs -n ai-helpdesk deployment/backend
kubectl logs -n ai-helpdesk deployment/frontend
kubectl get hpa -n ai-helpdesk
kubectl rollout status deployment/backend -n ai-helpdesk
kubectl rollout history deployment/backend -n ai-helpdesk
```

For logs, configure Fluent Bit as a DaemonSet and route container logs to CloudWatch Logs or Loki. Do not ship API keys, database credentials or sensitive ticket content into dashboards or logs.

## 12. Strong interview explanation

> “I built a three-tier IT helpdesk application using React, FastAPI and PostgreSQL. Employees create tickets through the frontend. The FastAPI backend validates and stores ticket data in PostgreSQL. I integrated the OpenAI Responses API to analyse ticket descriptions and return a structured summary, category, suggested priority and troubleshooting steps. AI output is stored separately from the operational ticket fields so the support engineer remains responsible for final decisions. I containerised the frontend and backend, used Docker Compose for local development, and created Helm charts for Kubernetes deployment. Jenkins runs tests and security scans, publishes versioned images to ECR, and Argo CD deploys the Git-tracked Helm configuration to EKS. Prometheus metrics expose request latency, request counts and AI-analysis outcomes.”

### Questions you should be ready for

1. Why did you choose three-tier architecture instead of a monolithic application?
2. Why does the browser call Nginx rather than directly calling the backend pod?
3. How do you keep OpenAI and database credentials out of Git and container images?
4. What happens when the AI provider times out or returns malformed output?
5. Why does AI analysis not automatically change the ticket priority or status?
6. How would you scale the frontend and backend independently?
7. How does Kubernetes readiness differ from liveness?
8. How does Argo CD detect and apply a Helm values change?
9. What would you monitor to detect slow AI responses or increased API errors?
10. How would you roll back a faulty release?

## 13. Known demo limitations and next improvements

This repository is a portfolio-ready starter, not a production-certified helpdesk. Authentication/SSO, role-based access control, ticket comments and attachments, database migrations, rate limiting, audit retention, integration tests, retry/timeout policies and a formal secrets-management workflow are natural next improvements. Add these before exposing the service to real employees or sensitive company data.

## 14. Reference

- OpenAI API quickstart and Responses API: https://platform.openai.com/docs/overview
- FastAPI documentation: https://fastapi.tiangolo.com/
- Helm documentation: https://helm.sh/docs/
- Argo CD documentation: https://argo-cd.readthedocs.io/
