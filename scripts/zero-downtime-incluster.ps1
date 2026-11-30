# Zero-downtime proof that runs INSIDE the cluster.
#
# A port-forward attaches to one pod and dies when that pod is replaced, so
# polling through it reports failures that the real Service never had. This
# pod hits the ClusterIP Service directly -- the same path real traffic takes.
#
#   .\scripts\zero-downtime-incluster.ps1
#
# Trigger a rollout in another window. Failed should stay at 0. Ctrl-C to stop.

kubectl run zdt-probe -n url-shortener --rm -it --restart=Never `
  --image=curlimages/curl:8.11.1 --image-pull-policy=IfNotPresent -- `
  sh -c 'total=0; failed=0; while true; do total=$((total+1)); curl -fsS --max-time 2 http://url-shortener/health >/dev/null 2>&1 || failed=$((failed+1)); printf "\rRequests: %-6d Failed: %-6d" $total $failed; sleep 0.1; done'
