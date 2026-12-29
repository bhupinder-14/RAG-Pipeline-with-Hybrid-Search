# Runbook: Safe Kubernetes Worker Node Drain

## Procedure
Cordon node, run `kubectl drain <node> --ignore-daemonsets --delete-emptydir-data --grace-period=45 --timeout=300s`, reboot, uncordon, and check `cilium status`.

## Stateful Rule
Never force-delete local-NVMe Kafka or Postgres pods; wait for graceful operator handoff.
