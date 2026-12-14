# Langfuse cluster retirement

Cluster Langfuse is removed from repository desired state. This is a repository
change; local validation is **not evidence of live teardown**. Separately, the
agent completed and tool-verified live removal on 2026-12-14 at 20:19 AEDT; see the
[retirement evidence](../reports/2026-12-14-langfuse-retirement.md).
The operator approved permanent deletion of production and isolated recovery
Langfuse cluster data, while retaining NAS backups. No live operation is performed
by this change. Workstation Hermes profiles, launchers and installed plugins are
outside the retirement scope and are not modified.

## Repository boundary

- Removed `argocd/apps/langfuse.yaml`: root discovery cannot register the child.
  No replacement Application or chart source is provided. Root discovery also
  explicitly excludes `{honcho.yaml,flannel-ipam-cleanup.yaml,langfuse.yaml}`,
  matching the verified live guard against pre-publication recreation.
- Removed namespace, network policies, Tailscale ingress and all six server
  SealedSecrets. Removed the Hermes client SealedSecret and key-source ConfigMap
  from disk and from its Application's raw selection.
- Removed Hermes tracing environment, projected credentials/helper mounts and
  volumes, and the private Langfuse web egress exception. Other providers,
  authentication, Hermes storage, image pins and manual sync are unchanged.
- `archive/*.yaml.retired` retains only nonsecret values, ClickHouse and object
  store declarations as offline recovery pin/test witnesses. These are **not
  deployment inputs**: no Application references them, their suffix is not
  discoverable by Argo directory sources, and Renovate ignores `langfuse/**`.
- Retained [historical runbook](HISTORY.md), reports, [backup design](BACKUP.md),
  [first recovery record](RECOVERY-FIRST.md), recovery helpers/tests, standalone
  credential IPC source and desktop launcher/plugin/setup sources. Their old
  provisioning, enrollment and restore commands are historical, not instructions
  to reactivate this service. Fresh recovery requires a separately reviewed plan.
  NAS archives, snapshots and custody material must not be deleted by retirement.

## Operational boundary and future recovery gates

Removing Git wiring does not edit writable Hermes profile configuration or stop
already loaded exporters. Disable the version-appropriate Langfuse plugin aliases
and remove only their command-secret source/allowlist settings in **every enrolled
cluster profile**, preserving model/provider/auth and unrelated sources. Confirm
actual enrollment rather than inferring it from the absent-file bootstrap seed.
The operator separately approved the targeted idle-window restart and profile
disablement; the agent performed and verified both in the retirement evidence. This repository
work performs no restart, credential access or live configuration write. Any
future restart/recovery still requires its own review and permission.

Do not broad-sync/prune the root. Registration removal, child deletion, protected
claim removal and retained-volume destruction are separate operational actions.
The old child had no cascading finalizer; removing it alone will not delete the
workloads. Review exact live identities, finalizers, reclaim/retention policies,
consumers and recovery namespaces before applying the approved destructive scope.
Remove only Langfuse production/recovery resources and its Hermes client resources;
preserve Hermes data and all NAS backups. Inventory cluster PVC/PV/Longhorn
artifacts and Tailscale proxy leftovers explicitly rather than assuming namespace
deletion proves complete cleanup. Repository validation proves none of these live
effects.

## Validation and one-time storage review

Run the [repository checks](../verification/README.md) against the pre-retirement
base `431e02f`. Exact `storage-removal` exceptions in `verification/config.json`
record the operator-approved deletion of the old ClickHouse, SeaweedFS and
Valkey PVCs and ClickHouse/PostgreSQL StatefulSets. The PostgreSQL claim is a
StatefulSet claim template; the chart's Valkey store is Deployment/PVC.
They do not authorize deleting other storage, NAS archives or credentials, and do
not weaken the general storage guard. Remove these one-time exceptions in a
follow-up once the comparison base includes retirement (stale exceptions fail).
Historical archive tests remain offline; there is no Langfuse chart rollout test
because no chart is selected. Local tests and renders must not contact the cluster.
