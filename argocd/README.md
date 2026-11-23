# ArgoCD setup

## 1. Install ArgoCD

```bash
kubectl create namespace argocd
kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
kubectl wait --for=condition=available --timeout=300s -n argocd deployment/argocd-server
```

## 2. Get the admin password

```bash
kubectl -n argocd get secret argocd-initial-admin-secret \
  -o jsonpath="{.data.password}" | base64 -d
```

Username is `admin`.

## 3. Open the UI

```bash
kubectl port-forward -n argocd svc/argocd-server 8080:443
```

Then visit <https://localhost:8080> (accept the self-signed certificate warning).

## 4. Register the application

The repo URL is already set to `codesughosh/URL_Shortner_Cloud_Computing-config`. Apply it with:

```bash
kubectl apply -n argocd -f argocd/application.yaml
```

## 5. Watch it sync

```bash
kubectl get application -n argocd url-shortener -w
```

> **Private config repo?** Register the credentials first:
>
> ```bash
> kubectl -n argocd create secret generic config-repo \
>   --from-literal=type=git \
>   --from-literal=url=https://github.com/codesughosh/URL_Shortner_Cloud_Computing-config.git \
>   --from-literal=username=codesughosh \
>   --from-literal=password=<your-PAT>
> kubectl -n argocd label secret config-repo \
>   argocd.argoproj.io/secret-type=repository
> ```
