# Demo Runbook

Everything needed to present this project. Follow top to bottom.

**Total demo time: ~5 minutes.** Setup: 10 minutes before you present.

---

## 0. Before you walk in

- [ ] Laptop charged, charger in bag
- [ ] Phone hotspot ready (Act 3 needs internet)
- [ ] Backup video on the laptop **and** on a USB stick
- [ ] Close Teams, Slack, anything that pops notifications
- [ ] Browser zoom at 125% so the back row can read

---

## 1. Start the cluster (10 min before)

```powershell
minikube status
```

If it says `Stopped`:

```powershell
minikube start
```

Images are cached, so this takes 1–2 minutes, not the original 15.

Verify everything is healthy:

```powershell
kubectl get pods -A
```

Expect: 2 pods in `url-shortener`, 5 in `monitoring`, 7 in `argocd`, 9 in `kube-system`.

```powershell
kubectl get application -n argocd url-shortener
```

Must say **Synced / Healthy**. If not, run `kubectl annotate application -n argocd url-shortener argocd.argoproj.io/refresh=hard --overwrite` and wait 30 seconds.

---

## 2. Open your windows

Four terminals, each running one command. Leave them all open.

**Terminal A — the app**
```powershell
kubectl port-forward -n url-shortener svc/url-shortener 8080:80
```

**Terminal B — Grafana**
```powershell
kubectl port-forward -n monitoring svc/prometheus-grafana 3000:80
```

**Terminal C — ArgoCD**
```powershell
kubectl port-forward -n argocd svc/argocd-server 8081:443
```

**Terminal D — pod watcher**
```powershell
kubectl get pods -n url-shortener -w
```

**Terminal E — load generator** (start this last)
```powershell
.\scripts\loadgen.ps1 -BaseUrl http://localhost:8080
```

### Browser tabs, left to right

1. http://localhost:8080 — the app
2. http://localhost:3000 — Grafana → URL Shortener — RED Metrics
3. https://localhost:8081 — ArgoCD (accept the certificate warning)
4. https://github.com/codesughosh/URL_Shortner_Cloud_Computing/actions
5. https://github.com/codesughosh/URL_Shortner_Cloud_Computing-config/commits/main

### Logins

| Service | User | Password |
| --- | --- | --- |
| Grafana | `admin` | `admin` |
| ArgoCD | `admin` | see below |

```powershell
kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" | base64 -d
```

**Log into both before the demo starts.** Do not type passwords in front of your examiner.

---

## 3. Open a terminal in the project

```powershell
cd X:\Code\URL_Shortner
```

Confirm you are clean and up to date:

```powershell
git status
```

Should say `nothing to commit, working tree clean`.

---

# The demo

## Act 1 — "It works" (30 seconds)

Show tab 1. Paste a long URL, click Shorten, click the result — it redirects.

Switch to Grafana (tab 2). Point at the panels:

> "Request rate is live, latency is around two milliseconds, error rate is zero.
> This is real traffic from a load generator hitting the service right now."

---

## Act 2 — "Bad code cannot reach production" (60 seconds)

Open `app/main.py`, find the last function, and change the 404 to a 500:

```python
raise HTTPException(status_code=500, detail="unknown short code")
```

```powershell
git commit -am "bug: return 500 instead of 404"
```

```powershell
git push
```

Switch to the Actions tab (tab 4). Refresh. Watch **Test** go red.

Say, while it runs:

> "The pipeline runs the test suite first. There are fourteen tests and a
> coverage gate at eighty percent. One of those tests asserts that an unknown
> short code returns 404, so this commit fails it."

When it goes red, point at three things in order:

1. **Actions tab** — Test failed, and **Build never ran**
2. **Terminal D** — no new pods, nothing moved
3. **Tab 1** — the app is still serving normally

> "A broken build never became an image, so it never reached the cluster.
> Production is untouched."

---

## Act 3 — "The fix deploys itself" (90 seconds)

```powershell
git revert --no-edit HEAD
```

```powershell
git push
```

Now narrate the chain as each piece lights up:

1. **Actions** — Test passes
2. **Actions** — Build pushes the image to GHCR, tagged with the commit SHA
3. **Config repo tab (5)** — refresh, show the new commit by `github-actions[bot]`:
   `deploy: url-shortener <sha>`
4. **ArgoCD tab (3)** — goes `OutOfSync` → `Progressing` → `Synced`
5. **Terminal D** — new pods `Running`, old pods `Terminating`

> "Notice CI never talked to the cluster. Its last step was a git commit to a
> separate config repository. ArgoCD watches that repo and pulls the change in.
> The cluster has no inbound credentials anywhere in this pipeline."

**If ArgoCD is slow** (it polls every 3 minutes), force it:

```powershell
kubectl annotate application -n argocd url-shortener argocd.argoproj.io/refresh=hard --overwrite
```

---

## Act 4 — "Zero downtime" (30 seconds)

Point at Terminal E, which has been hammering the service through the entire rollout.

> "Zero failed requests. The deployment happened under live traffic."

Then prove which version is live:

```powershell
curl http://localhost:8080/health
```

> "That version field is the git commit SHA. Every running pod traces back to
> exactly one commit."

Cross-check it against the Actions run — same SHA.

---

## Act 5 — "It heals itself" (30 seconds)

```powershell
kubectl delete pod -n url-shortener -l app.kubernetes.io/name=url-shortener
```

Terminal D: pods come straight back.

Now try to cheat:

```powershell
kubectl scale deployment -n url-shortener url-shortener --replicas=5
```

```powershell
kubectl get deploy -n url-shortener url-shortener
```

It is back to 2 within seconds.

> "Git says two replicas. ArgoCD has self-heal enabled, so it reverts anything
> changed by hand. The cluster cannot drift from what is in Git."

---

## Act 6 — "Observability" (30 seconds)

```powershell
1..50 | ForEach-Object { curl.exe -s -o NUL "http://localhost:8080/bad$_" }
```

Switch to Grafana. Watch the **404 line spike** on "Responses by status code" and the **Error rate** panel turn orange.

> "Every request is instrumented. The 404s are visible within ten seconds
> because Prometheus scrapes on a ten second interval."

---

# Likely questions

**"Why two repositories?"**
CI holds no cluster credentials, so there is nothing to leak. Git history is the
deployment history. Rollback is `git revert`, not a live kubectl session.

**"Why not tag images `latest`?"**
ArgoCD could not detect a change, and you could not tell which commit is running.
The SHA tag is why `/health` can report the exact version.

**"How would you roll back?"**
Revert the deploy commit in the config repo and push. ArgoCD redeploys the
previous image in seconds. No cluster access needed.

**"How does zero downtime work?"**
`maxUnavailable: 0` plus a readiness probe. Kubernetes adds a new pod, waits for
it to pass readiness, then removes an old one. Traffic never reaches a pod that
is still starting.

**"Is this production ready?"**
No, and here is what is missing: the URL store is in-memory so it is lost on
restart and not shared between pods; there is no TLS, no authentication, no rate
limiting; and a single Minikube node is not high availability.
*(Saying this unprompted reads as competence, not weakness.)*

---

# If something breaks

| Problem | Fix |
| --- | --- |
| ArgoCD not syncing | `kubectl annotate application -n argocd url-shortener argocd.argoproj.io/refresh=hard --overwrite` |
| Port-forward died | Just rerun the command; it drops on network changes |
| Pods `ImagePullBackOff` | GHCR package went private — make it public in GitHub → Packages |
| Grafana panels empty | Check Terminal E is still running, then Status → Targets in Prometheus |
| Actions queued forever | GitHub incident or no internet — switch to hotspot |
| Cluster will not start | `minikube delete; minikube start` — but this takes ~15 min, so **play the video** |

**Golden rule:** if anything takes more than 30 seconds to fix, switch to the
backup video and keep talking. Do not debug in front of an examiner.

---

# After the demo

```powershell
minikube stop
```

Frees ~4GB of RAM. Does **not** free disk — the WSL virtual disk never shrinks.

---

# Reset to a clean state

If you rehearse several times, the git history fills with bug/revert pairs.
That is fine and arguably good — it shows the pipeline catching failures
repeatedly. But to tidy up:

```powershell
git log --oneline -10
```

Leave it alone unless it genuinely bothers you. Rewriting published history is
more risk than it is worth the night before a demo.
