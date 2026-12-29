# API Reference: Managed Kubernetes Clusters (/v2/clusters)

## Constraints
Requires x-idempotency-key and clusters:write scope. Supports K8s 1.30-1.32, mandatory HA control plane for prod, max 12 node pools (100 nodes/pool).

## Lifecycle
Transitions PENDING -> PROVISIONING_CONTROL_PLANE -> JOINING_WORKERS -> READY (median 4m 20s).
