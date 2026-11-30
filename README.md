# URL Shortener — End-to-End CI/CD Platform

A deliberately small web service used to demonstrate a complete DevOps pipeline:
a developer pushes code, and it is tested, containerised, and deployed to
Kubernetes with **zero manual steps**.

The application is ~150 lines. The pipeline around it is the project.

---

## What it does

| Method | Path       | Purpose                                             |
| ------ | ---------- | --------------------------------------------------- |
| `GET`  | `/`        | Minimal HTML page — gives the demo something visual |
| `POST` | `/shorten` | `{"url": "..."}` → `{"code", "short_url"}`          |
| `GET`  | `/{code}`  | `302` redirect to the original URL                  |
| `GET`  | `/health`  | Liveness/readiness probe, reports running version   |
| `GET`  | `/metrics` | Prometheus scrape target                            |

---

## How the 8 demonstration steps are covered

| # | Requirement | Where it lives |
| - | ----------- | -------------- |
| 1 | Web API with 5+ unit tests | `app/`, `tests/test_api.py` — **14 tests, 96% coverage** |
| 2 | Dockerfile, runs identically in a container | `Dockerfile` — multi-stage, non-root, healthcheck |
| 3 | GitHub Actions: test → build → push | `.github/workflows/ci-cd.yml` |
| 4 | Kubernetes cluster | k3s / Minikube — see [Setup](#4-kubernetes) |
| 5 | Helm chart for Deployment + Service | `helm/url-shortener/` |
| 6 | ArgoCD auto-deploy from Git | `argocd/application.yaml` |
| 7 | Prometheus scraping + Grafana dashboard | `app/metrics.py`, `grafana/` |
| 8 | Live demo: bad commit fails, fix auto-deploys | [Demo script](#the-demo-script) below |

---

## Architecture

```
  developer                GitHub Actions                 GHCR
  git push  ──────────▶  test → build → push  ──────────▶  image:a1b2c3d
   (app repo)                     │
                                  │ writes new image.tag
                                  ▼
                         url-shortener-config  ◀── ArgoCD watches this
                            (Helm values.yaml)          │
                                                        │ syncs
                                                        ▼
                                               Kubernetes cluster
                                                  │          │
                                             Deployment   Service
                                                  │
                                            Prometheus scrapes /metrics
                                                  │
                                            Grafana dashboard
```

### Why two repositories

- **`url-shortener`** (this repo) — application code, tests, Dockerfile, CI
- **`url-shortener-config`** — the Helm chart; the desired state of the cluster

CI never talks to Kubernetes. Its final act is a **Git commit** to the config
repo. ArgoCD watches that repo and reconciles the cluster to match.

This matters, and you will likely be asked about it:

- The cluster needs no inbound credentials in CI — nothing to leak
- Git history *is* the deployment history — `git log` shows every release
- A rollback is `git revert`, not a frantic `kubectl` session
- Drift is corrected automatically — change something by hand and ArgoCD undoes it

---

## Quick start (no Kubernetes needed)

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
pytest
uvicorn app.main:app --reload
```

Open http://localhost:8000

### Full local stack with monitoring

```
docker compose up --build
```

| Service    | URL                   | Credentials     |
| ---------- | --------------------- | --------------- |
| App        | http://localhost:8000 | —               |
| Prometheus | http://localhost:9090 | —               |
| Grafana    | http://localhost:3000 | `admin`/`admin` |

The dashboard is provisioned automatically. Generate traffic with
`.\scripts\loadgen.ps1`.

---

## Full setup

### 1. Create the two repositories

```
git init
git add -A
git commit -m "feat: url shortener with CI/CD pipeline"
gh repo create url-shortener --private --source=. --push
```

Then the config repo:

```
mkdir ../url-shortener-config
cp -r helm ../url-shortener-config/
cd ../url-shortener-config
git init
git add -A
git commit -m "chore: initial helm chart"
gh repo create url-shortener-config --private --source=. --push
```

Edit `helm/url-shortener/values.yaml` in the **config** repo and set
`image.repository` to `ghcr.io/codesughosh/url_shortner_cloud_computing`.

### 2. Wire up the pipeline

In the **app** repo's Settings:

| Type     | Name                | Value                                  |
| -------- | ------------------- | -------------------------------------- |
| Variable | `CONFIG_REPO`       | `codesughosh/URL_Shortner_Cloud_Computing-config` |
| Secret   | `CONFIG_REPO_TOKEN` | Fine-grained PAT, **Contents: write** on the config repo only |

> **This is the step most people get stuck on.** The token must be a
> *fine-grained* PAT scoped to the config repo, with Repository permissions →
> Contents → Read and write. The default `GITHUB_TOKEN` cannot push to another
> repository. Budget an hour for this.

Enable branch protection on `main`: require the `Test` check to pass before merge.

### 3. Verify the container

```
docker build -t url-shortener:local .
docker run --rm -p 8000:8000 url-shortener:local
curl http://localhost:8000/health
```

### 4. Kubernetes

k3s (Linux/WSL, lighter than Minikube):

```
curl -sfL https://get.k3s.io | sh -
```

Or Minikube (cross-platform):

```
minikube start --cpus=2 --memory=4096
```

### 5. Monitoring stack

```
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm install prometheus prometheus-community/kube-prometheus-stack --namespace monitoring --create-namespace -f scripts/monitoring-values.yaml
```

The `-f scripts/monitoring-values.yaml` matters. The chart's defaults assume a
real multi-node cluster and will not fit alongside the app and ArgoCD in a 4GB
Minikube. That file disables Alertmanager, caps retention at 2h, sets modest
resource requests, and turns off the control-plane scrape targets that do not
resolve on Minikube (they otherwise sit permanently red in Status → Targets).

Then set `serviceMonitor.enabled: true` in the config repo's `values.yaml`.

Import the dashboard: Grafana → Dashboards → New → Import → upload
`grafana/url-shortener-dashboard.json`.

```
kubectl port-forward -n monitoring svc/prometheus-grafana 3000:80
```

Login is `admin` / `prom-operator`.

### 6. ArgoCD

See `argocd/README.md` for the full walkthrough.

---

## The demo script

Roughly four minutes. Rehearse it at least twice.

### Before you start

Open four windows, arranged so all are visible:

1. **Browser** — the app, Grafana dashboard, GitHub Actions tab
2. **Terminal A** — `./scripts/loadgen.sh http://localhost:8080 10`
3. **Terminal B** — `kubectl get pods -n url-shortener -w`
4. **Terminal C** — free, for typing commands

```
kubectl port-forward -n url-shortener svc/url-shortener 8080:80
```

### Act 1 — "It works" (30s)

Shorten a URL in the browser. Follow the short link. Point at Grafana: request
rate is live, latency is a few milliseconds, errors at zero.

### Act 2 — "Bad code cannot reach production" (60s)

Break a test deliberately — in `app/main.py`, change the 404 to a 500:

```
raise HTTPException(status_code=500, detail="unknown short code")
```

```
git commit -am "bug: return 500 instead of 404"
git push
```

Switch to the Actions tab. **Test** goes red. **Build never runs.** Point at
Terminal B — no new pods. Point at the browser — the app is still serving.

> *"The pipeline refused to ship a broken build. Nothing reached the cluster."*

### Act 3 — "The fix deploys itself" (90s)

```
git revert --no-edit HEAD
git push
```

Narrate the chain as it happens:

1. Tests pass (green)
2. Image builds, pushed to GHCR tagged with the commit SHA
3. The deploy job commits a new `image.tag` to the config repo — **show that commit**
4. ArgoCD goes `OutOfSync` → `Progressing` → `Synced`
5. Terminal B: new pods `Running`, old pods `Terminating`

If ArgoCD is slow, force it with `argocd app sync url-shortener`.

### Act 4 — "Zero downtime" (30s)

Point at Terminal A, which has been hammering the service throughout.
**Failed: 0.** The rollout happened under live traffic and not one request
was dropped.

Confirm the new version is live:

```
curl -s http://localhost:8080/health
```

The `version` field is the Git SHA — proof of exactly which commit is running.

### Act 5 — "It heals itself" (30s)

```
kubectl delete pod -n url-shortener -l app.kubernetes.io/name=url-shortener
```

Pods come straight back. Then try to cheat:

```
kubectl scale deployment -n url-shortener url-shortener --replicas=5
```

ArgoCD reverts it within seconds, because Git says 2.

> *"The cluster cannot drift from what Git says. That is the whole point."*

### Act 6 — "Observability" (30s)

```
for i in $(seq 1 50); do curl -s -o /dev/null http://localhost:8080/bad$i; done
```

Watch the 404 line spike on the Grafana dashboard in real time, and the error
rate panel turn orange.

---

## Rollback

```
cd ../url-shortener-config
git revert <the-deploy-commit>
git push
```

ArgoCD deploys the previous image within seconds. No cluster access needed.

---

## Things worth saying in your viva

- **Immutable tags, not `latest`** — every deploy is traceable to one commit,
  and the running version is visible at `/health`
- **Coverage gate at 80%** — the pipeline enforces quality, it does not just
  report it
- **`maxUnavailable: 0` plus readiness probes** — this is *why* the zero-downtime
  demo works; without the readiness probe, traffic would hit pods that are still
  booting
- **ConfigMap checksum annotation** — a config-only change rolls the pods;
  without it the old value would keep running silently
- **Non-root, read-only root filesystem, dropped capabilities** — the container
  follows least privilege
- **Low-cardinality metric labels** — the endpoint label uses the route template
  (`/{code}`), not the raw path, or a million short codes would become a million
  Prometheus time series

---

## Troubleshooting

| Symptom | Cause | Fix |
| ------- | ----- | --- |
| `deploy` job: 403 on push | PAT lacks Contents: write | Re-issue the fine-grained PAT |
| ArgoCD install: CRD "Too long" error | Client-side apply hits the 256KB annotation limit | Use `kubectl apply --server-side --force-conflicts` |
| Grafana panels empty despite ServiceMonitor | Prometheus only watches ServiceMonitors with its own release label | Set `serviceMonitorSelectorNilUsesHelmValues: false` (see `scripts/monitoring-values.yaml`) |
| Shell scripts fail in CI with `bad interpreter: ...^M` | Git checked them out with CRLF | `.gitattributes` forces LF (already included) |
| GHCR push fails: `invalid reference format` | Repo name has uppercase; image names must be lowercase | Workflow lowercases it via `${REPO,,}` |
| C: fills up over weeks of cluster rebuilds | WSL's vhdx grows and never shrinks | Move the disk (Docker Desktop → Settings → Resources → Advanced) |
| ArgoCD stuck `OutOfSync` | Cannot read a private repo | Register repo credentials (see `argocd/README.md`) |
| Pods `ImagePullBackOff` | GHCR package is private | Make the package public, or add an `imagePullSecret` |
| Grafana panels empty | Prometheus is not scraping | Check Status → Targets; confirm `serviceMonitor.enabled: true` |
| Load generator shows failures | `maxUnavailable` > 0, or no readiness probe | Check the Helm values |
| `CrashLoopBackOff` | Read-only root filesystem | Confirm `PYTHONDONTWRITEBYTECODE=1` is set |

---

## Project layout

```
.
├── app/                      # FastAPI application
│   ├── main.py               #   routes + metrics middleware
│   ├── store.py              #   in-memory URL store
│   └── metrics.py            #   Prometheus metric definitions
├── tests/test_api.py         # 14 unit tests
├── helm/url-shortener/       # Helm chart -> copy to the CONFIG repo
├── argocd/                   # ArgoCD Application + setup guide
├── grafana/                  # Dashboard JSON
├── scripts/                  # Load generator, zero-downtime checker, local monitoring config
├── .github/workflows/        # CI/CD pipeline
├── Dockerfile                # Multi-stage, non-root
└── docker-compose.yml        # Local app + Prometheus + Grafana
```

---

## Six-week plan

| Week | Deliverable |
| ---- | ----------- |
| 1 | API + tests passing, Dockerfile builds |
| 2 | GitHub Actions green, image in GHCR |
| 3 | Local cluster, `helm install` works by hand |
| 4 | Config repo split, ArgoCD syncing automatically |
| 5 | Prometheus + Grafana, dashboard built |
| 6 | Rehearse the demo, write the report, **record a backup video** |

Record the backup video. Live demos fail in exam halls.
