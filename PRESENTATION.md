# Presentation Script

Mapped one-to-one to the eight demonstration steps. Each section has what to
**show**, what to **say**, and the **commands** to run.

**Total: ~12 minutes.** Steps 1–7 are a tour of what exists (~7 min). Step 8 is
the live demo (~5 min) and is the part that earns the marks.

Setup is in [DEMO.md](DEMO.md) — do that first, 10 minutes before you present.

---

## Opening (20 seconds)

> "I built a URL shortener. The application itself is deliberately simple,
> because the project is not about the application — it is about everything
> around it. A commit I push from this laptop reaches a running Kubernetes
> cluster without me touching the cluster once. I will show you each stage of
> that, and then break it on purpose."

---

## Step 1 — Python web API with at least 5 unit tests

**Show:** `app/main.py` in your editor, then `tests/test_api.py`.

> "The API is FastAPI. Five endpoints: shorten a URL, follow a short code,
> health, metrics, and a small front page."

| Endpoint | Purpose |
| --- | --- |
| `POST /shorten` | Returns a 7-character code, `201 Created` |
| `GET /{code}` | `302` redirect to the original URL |
| `GET /health` | Liveness and readiness probe target |
| `GET /metrics` | Prometheus scrape target |
| `GET /` | Browser demo page |

> "There are fourteen tests, not five. They cover the happy path, idempotency,
> four kinds of malformed input, and the 404 for an unknown code. Coverage is
> ninety-six percent and the pipeline fails below eighty."

**Command:**
```powershell
python -m pytest -q
```

**Point out one design decision** — examiners reward this:

> "Codes are derived from a SHA-256 of the URL, not a random counter. Shortening
> the same URL twice returns the same code, which makes the API idempotent and
> the tests deterministic."

---

## Step 2 — Dockerfile, running identically in the container

**Show:** `Dockerfile`.

> "Multi-stage build. The first stage installs dependencies into a virtual
> environment, the second copies only that environment into a slim image. Build
> tools never ship to production."

Three things to point at:

1. `USER 1001` — **does not run as root**
2. `readOnlyRootFilesystem: true` in the Helm chart, made possible by
   `PYTHONDONTWRITEBYTECODE=1` here — without it Python tries to write `.pyc`
   files and the container crashes
3. `HEALTHCHECK` — Docker itself knows whether the app is alive

**Command (proves identical behaviour):**
```powershell
docker build -t url-shortener:local . ; docker run --rm -d -p 9000:8000 --name us-demo url-shortener:local ; Start-Sleep 3 ; curl.exe -s http://localhost:9000/health
```

Clean up afterwards:
```powershell
docker rm -f us-demo
```

> "Same health response as the local run and the same as the pod in the cluster.
> One artefact, three environments."

---

## Step 3 — GitHub Actions: push → test → build → push to registry

**Show:** `.github/workflows/ci-cd.yml`, then the Actions tab.

> "Three jobs, and they are chained with `needs`, so each one only runs if the
> previous one passed."

| Job | Does | Runs if |
| --- | --- | --- |
| `test` | pytest with an 80% coverage gate | always |
| `build` | Builds the image, pushes to GHCR | tests passed |
| `deploy` | Commits the new tag to the config repo | build passed |

Two decisions worth defending:

> "Images are tagged with the seven-character commit SHA, never `latest`. Two
> reasons: ArgoCD cannot detect a change if the tag never changes, and `/health`
> can report exactly which commit is running."

> "The repository name has capital letters, which container registries reject.
> The workflow lowercases it with a bash parameter expansion before tagging."

**Command:**
```powershell
gh run list --limit 5
```

---

## Step 4 — Kubernetes cluster

**Show:** the terminal.

**Command:**
```powershell
kubectl get nodes ; kubectl get pods -A
```

> "This is Minikube, a single-node cluster running inside Docker on this laptop.
> Four namespaces: `kube-system` is Kubernetes itself, `argocd` is the GitOps
> controller, `monitoring` is Prometheus and Grafana, and `url-shortener` is my
> application running two replicas."

If asked why two replicas:

> "One replica cannot roll without downtime. With two, Kubernetes can start a
> replacement and wait for it to pass readiness before removing the old one."

---

## Step 5 — Helm chart templates for deployment and service

**Show:** `helm/url-shortener/templates/`.

| Template | What it does |
| --- | --- |
| `deployment.yaml` | Rolling update, probes, security context |
| `service.yaml` | Stable ClusterIP in front of the pods |
| `configmap.yaml` | App config, with a checksum annotation |
| `servicemonitor.yaml` | Tells Prometheus to scrape this service |
| `hpa.yaml` | Autoscaling on CPU |
| `ingress.yaml` | Optional external access |
| `_helpers.tpl` | Shared name and label logic |

**Command:**
```powershell
helm template demo helm/url-shortener | Select-String -Pattern "kind:|image:|replicas:"
```

> "Helm renders templates and values into plain Kubernetes YAML. Nothing is
> applied here — this is just showing what would be sent."

**The two details to point out:**

> "`maxUnavailable: 0` with a readiness probe is what gives zero-downtime
> deploys. Kubernetes must add a healthy pod before it removes an old one."

> "The deployment carries a checksum of the ConfigMap as an annotation. If I
> change a config value the checksum changes, the pod template changes, and
> Kubernetes rolls the pods. Without it, a config change would sit unused until
> the next restart."

---

## Step 6 — ArgoCD watching the repo and auto-deploying

**Show:** the ArgoCD UI, resource tree view.

> "This is the part that makes it GitOps rather than just CI/CD."

Draw the two-repo split on the whiteboard or point at the tabs:

```
app repo  ──push──>  GitHub Actions  ──commits a tag──>  config repo
                                                              │
                                                       ArgoCD watches
                                                              ▼
                                                          cluster
```

> "There are two repositories. The application repository holds code. The config
> repository holds the Helm chart and is the desired state of the cluster. CI's
> final action is not a deployment — it is a git commit to the config repo.
> ArgoCD pulls from there."

**The argument for it, in three lines:**

1. CI holds no cluster credentials, so there is nothing to leak
2. `git log` on the config repo **is** the deployment history
3. A rollback is `git revert`, not a live `kubectl` session

**Command:**
```powershell
kubectl get application -n argocd url-shortener
```

> "Self-heal is enabled, so ArgoCD reverts anything changed by hand in the
> cluster. It polls Git every thirty seconds. In production I would use a
> webhook for instant syncs, but GitHub cannot reach a cluster on my laptop."

**Prove self-heal, live:**
```powershell
kubectl scale deployment -n url-shortener url-shortener --replicas=5
```

Wait about thirty seconds, then:
```powershell
kubectl get deploy -n url-shortener url-shortener
```

> "Back to two. Git says two, so the cluster is two. It cannot drift."

---

## Step 7 — Prometheus scraping and a Grafana dashboard

**Show:** the Grafana dashboard.

> "The application exposes Prometheus metrics at `/metrics`. I did not configure
> Prometheus by hand — the Helm chart creates a ServiceMonitor, the Prometheus
> Operator sees it and rewrites the scrape config. Adding a service to
> monitoring is a chart change, not an ops task."

Point at the panels:

| Panel | Shows |
| --- | --- |
| Request rate | Requests per second, live |
| Error rate | Percentage of 4xx and 5xx |
| Request rate by endpoint | Which routes are busy |
| Responses by status code | 200, 201, 302, 404 separately |
| Latency percentiles | p50, p95, p99 |

> "This is the RED method — Rate, Errors, Duration — the standard three signals
> for a request-driven service."

**Be honest about the error rate before they ask:**

> "The error rate is not zero because my load generator deliberately requests
> invalid codes, so the 404 panel has something to show."

**Make a spike happen, live:**
```powershell
1..50 | ForEach-Object { curl.exe -s -o NUL "http://localhost:8080/bad$_" }
```

> "Visible within ten seconds, because that is the scrape interval."

**One design decision worth mentioning:**

> "Metrics are labelled with the route template, not the raw path. If I labelled
> by raw path, every short code would create a new time series and Prometheus
> would run out of memory. That is called a cardinality explosion."

---

## Step 8 — Live demo: bad commit fails, fix auto-deploys

This is the graded moment. Go slowly and narrate.

### 8a — Push the bad commit

Open `app/main.py`, go to **line 164**, change `404` to `500`:

```python
raise HTTPException(status_code=500, detail="unknown short code")
```

```powershell
git commit -am "bug: wrong status code for unknown short code"
```

```powershell
git push
```

> "One of my tests asserts that an unknown short code returns 404. This commit
> breaks it. Watch what the pipeline does."

**Switch to the Actions tab.** Red in about fifteen seconds.

Point at three things, in this order:

1. **Actions** — Test failed. **Build and Deploy never ran at all**
2. **Pod watcher terminal** — nothing moved
3. **The app in the browser** — still serving normally

> "The broken code never became an image, so it never reached the registry, so
> there was nothing for ArgoCD to deploy. Production was never at risk. The
> cluster does not even know this commit exists."

### 8b — Push the fix

Change **line 164** back to `404`:

```python
raise HTTPException(status_code=404, detail="unknown short code")
```

```powershell
git commit -am "fix: restore 404 for unknown short code"
```

```powershell
git push
```

Now narrate the chain as each stage lights up — this takes about ninety seconds:

| Watch | What happens |
| --- | --- |
| Actions | Test passes (~15s) |
| Actions | Build pushes image to GHCR, tagged with the SHA (~60s) |
| Config repo tab | New commit by `github-actions[bot]`: `deploy: url-shortener <sha>` |
| ArgoCD | `OutOfSync` → `Progressing` → `Synced` (~30s) |
| Pod watcher | New pods `Running`, old pods `Terminating` |

> "Notice that CI never talked to the cluster. Its last action was a git commit.
> ArgoCD pulled the change in. There are no cluster credentials anywhere in the
> pipeline."

### 8c — Prove which version is live

```powershell
curl.exe -s http://localhost:8080/health
```

> "That version field is the git commit SHA. Every running pod traces back to
> exactly one commit, and I can prove it from outside the cluster."

Cross-check against the Actions run — same SHA.

### 8d — Prove it happened without downtime

Point at the in-cluster probe, which has been running throughout:

> "This probe runs as a pod inside the cluster and hits the Service directly,
> not through a port-forward. Zero failed requests across the entire rollout."

Start it before the demo with:
```powershell
.\scripts\zero-downtime-incluster.ps1
```

---

## Closing (30 seconds)

> "To summarise the chain: I push a commit, tests run, an image is built and
> tagged with that commit, a bot commits the new tag to a separate config
> repository, and ArgoCD pulls it into the cluster. If the tests fail, the chain
> stops at step one and nothing downstream happens."

**Then volunteer the weaknesses. This reads as competence, not as a confession:**

> "It is not production ready, and I know where the gaps are. The URL store is
> in memory, so it is lost on restart and not shared between the two pods —
> that needs Redis or Postgres. There is no TLS, no authentication, and no rate
> limiting. A single Minikube node is not high availability. And the
> infrastructure itself was created by hand rather than with Terraform, so the
> cluster is not reproducible the way the application is."

---

## Quick reference — the questions you will get

| Question | Answer |
| --- | --- |
| Why two repositories? | CI holds no cluster credentials. Git history is the deployment history. Rollback is `git revert`. |
| Why not tag `latest`? | ArgoCD could not detect a change, and you could not tell which commit is running. |
| How would you roll back? | Revert the deploy commit in the config repo and push. Seconds, no cluster access. |
| How does zero downtime work? | `maxUnavailable: 0` plus a readiness probe. New pod must be ready before an old one goes. |
| Why is the error rate not zero? | The load generator deliberately requests invalid codes. |
| What if two users shorten the same URL? | They get the same code. Codes are a hash of the URL, so the operation is idempotent. |
| How does Prometheus know to scrape it? | A ServiceMonitor in the Helm chart. The Prometheus Operator watches for those and rewrites the config. |
| Why does a config change roll the pods? | The deployment carries a checksum of the ConfigMap. Change the config, the checksum changes, the pod template changes. |
| Is this production ready? | No — see the closing paragraph. Say it before they ask. |
