# Tailscale Kubernetes Operator

[Tailscale Kubernetes operator](https://tailscale.com/kb/1236/kubernetes-operator) deployed on the K3s Raspberry Pi 5 cluster. Exposes in-cluster services over the Tailscale tailnet with automatic HTTPS (LetsEncrypt).

## Architecture

```
Tailnet device (phone/laptop)
        │
        │  https://<service>.<tailnet>.ts.net
        ▼
┌─────────────────────────────────────────────┐
│  K3s Cluster                                │
│                                             │
│  tailscale-operator (ns: tailscale)         │
│       │                                     │
│       │ watches Ingress (class: tailscale)  │
│       ▼                                     │
│  ts-ingress proxy Pod ──► backend Service   │
│  (auto TLS via LE)                          │
└─────────────────────────────────────────────┘
```

The operator watches for Ingress resources with `ingressClassName: tailscale` and creates a proxy Pod (StatefulSet) for each. The proxy joins the tailnet as a device, obtains a LetsEncrypt TLS certificate, and forwards traffic to the backend service's ClusterIP.

## Prerequisites

1. **MagicDNS** and **HTTPS Certificates** enabled in the [Tailscale admin console](https://login.tailscale.com/admin/dns).

2. **ACL tags** added in the [ACL editor](https://login.tailscale.com/admin/acls/file):

   ```json
   "tagOwners": {
     "tag:k8s-operator": [],
     "tag:k8s": ["tag:k8s-operator"]
   }
   ```

3. **OAuth client** created in [Settings → OAuth clients](https://login.tailscale.com/admin/settings/oauth):
   - Scopes: **Devices Core** (write), **Auth Keys** (write), **Services** (write)
   - Tag: `tag:k8s-operator`
   - Save the Client ID and Client Secret

## Deploy

```bash
helm repo add tailscale https://pkgs.tailscale.com/helmcharts
helm repo update

helm upgrade --install tailscale-operator tailscale/tailscale-operator \
  --namespace=tailscale \
  --create-namespace \
  --set-string oauth.clientId="<CLIENT_ID>" \
  --set-string oauth.clientSecret="<CLIENT_SECRET>" \
  -f tailscale/values.yaml \
  --wait
```

OAuth credentials are passed via `--set-string` at install time and not committed to Git.

### Rebuild credentials

Follow the [current operator installation guide](https://tailscale.com/docs/kubernetes-operator/install-operator).
The console now calls the OAuth client page **Trust credentials**. Create a client
with write access to **General/Services**, **Devices/Core** and **Keys/Auth Keys**,
each scoped to `tag:k8s-operator`. Retain the `tagOwners` relationship shown above.

For the rebuild, save the credentials in your vault and a separate local file
outside Git, with permissions `0600`:

```yaml
oauth:
  clientId: "<client ID>"
  clientSecret: "<client secret>"
```

Pass the file with `-f /absolute/path/to/credentials.yaml` alongside the repository
values and the dedicated rebuild kubeconfig. This avoids placing credential
values in command arguments. Never commit the file or paste its contents in chat.

## Verify

```bash
# Operator pod running
kubectl get pods -n tailscale

# Operator appears as a device in the Tailscale admin console
# https://login.tailscale.com/admin/machines
```

## Exposing a Service

Create an Ingress with `ingressClassName: tailscale`:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: my-service-tailscale
  namespace: my-namespace
spec:
  defaultBackend:
    service:
      name: my-service
      port:
        number: 8080
  ingressClassName: tailscale
  tls:
    - hosts:
        - my-service  # becomes my-service.<tailnet>.ts.net
```

The `tls.hosts[0]` value becomes the device name on the tailnet.

### Currently Exposed Services

| Service | Tailnet URL | Namespace |
|---------|-------------|-----------|
| Immich | `https://immich.<tailnet>.ts.net` | immich |

## Upgrade

### Reviewed merge candidate for PR #133 (2026-12-13)

The candidate selects chart/operator/proxy version `1.106.5`, superseding the
PR's `1.106.4` target. The [official changelog](https://tailscale.com/changelog)
records security fixes in `1.106.5`, including the Alpine container base update.
Checksum-verified chart packages `1.106.4` and `1.106.5` differ only in
`Chart.yaml`. This candidate preserves manual sync, release name
`tailscale-operator`, namespace, resource limits and the external `operator-oauth`
Secret reference. No credentials are read, replaced or committed.

Compared with `1.104.4`, the exact render changes the operator and proxy images,
adds finalizer-update permissions and extends Connector, PeerRelay and ProxyClass
CRD schemas. It omits the shared `proxies` Role and RoleBinding. Version `1.106`
creates per-proxy ServiceAccounts/Roles scoped to each proxy's Secrets; existing
Service, Ingress, Connector and PeerRelay proxy pods restart once during upgrade.
No-prune reconciliation can leave the old shared RBAC in place: its eventual
cleanup needs a separate ownership/access review, not an automatic prune.

Read-only inspection on 2026-12-13 found 13 ready single-replica proxy
StatefulSets using `proxies` and image `1.104.4`, and no ProxyGroup, PeerRelay,
Connector or DNSConfig resources. The operator was ready on `1.104.4`; its
Application was manual, Synced/Healthy and the Kubernetes ready endpoint passed.
These observations are not target-version rollout or independent recovery proof.

Before separately approved deployment:

- Review the full root/child live diff, CRDs, RBAC, ownership and external Secret
  references without reading Secret values. The Application now has approved
  automated sync without prune/self-heal; preserve no prune/force/replace and
  review diffs before merging. Do not use the unpinned historical Helm example below as
  the routine GitOps upgrade path.
- Verify direct LAN Kubernetes access and independent node/ArgoCD recovery access
  that do not depend on an affected Tailscale proxy. Agree an interruption window:
  single-replica proxy replacement can interrupt all existing service endpoints,
  including ArgoCD, Vaultwarden, terminals and Home Assistant.
- Recheck actual ProxyGroup, API-proxy and PeerRelay usage. Existing ProxyGroup
  StatefulSets are recreated to change `podManagementPolicy`; downgrading below
  `1.106` can require an explicitly reviewed orphan/recreate procedure. A version
  revert alone is not a universal rollback plan. No such deletion is authorized
  by this candidate.
- Preserve OAuth and proxy-state Secret identities, tailnet registrations and
  current public exposure. Do not rotate credentials, delete devices or add proxy
  types to make the migration pass.
- After any approved sync, verify the operator and every proxy's exact images,
  rollout, per-proxy RBAC and existing HTTPS endpoints, plus sustained readiness.
  Operator readiness alone does not establish proxy or application availability.

Merging this candidate does not authorize a sync, restart, deletion or credential
change. Recovery/endpoint and production migration acceptance remain untested.

```bash
helm upgrade tailscale-operator tailscale/tailscale-operator \
  --namespace=tailscale \
  --set-string oauth.clientId="<CLIENT_ID>" \
  --set-string oauth.clientSecret="<CLIENT_SECRET>" \
  -f tailscale/values.yaml \
  --wait
```

## Uninstall

```bash
# Remove all Tailscale Ingress resources first
kubectl delete ingress -l tailscale.com/managed=true --all-namespaces

# Uninstall the operator
helm uninstall tailscale-operator -n tailscale
kubectl delete namespace tailscale
```
