# Prometheus capacity remediation and Renovate probe — 2026-12-13

## Scope and outcome

The operator explicitly approved a fresh one-off NAS backup, expansion of the
existing Prometheus volume from 20Gi to 40Gi, scoped orphan-only controller
reconciliation, and the matching validated/published GitOps change. A separate
credential-free registry lookup Job was approved for Renovate; running Renovate
update processing or changing its policy/schedule was not approved.

Live Prometheus capacity and controller reconciliation were verified. The source
change is only `prometheus.prometheusSpec.storageSpec.volumeClaimTemplate.spec.resources.requests.storage`
in `monitoring/kube-prometheus-stack-values.yaml`. Retention remains 15d, with no
new size cap, deletion, claim replacement or replica-count change. The child
Application retains manual sync. No other merged application upgrade was deployed.

## Evidence before expansion

- The existing Bound PVC requested20Gi, with about1.6Gi available in its filesystem.
  Most space was retained blocks (about17.33Gi), not runaway WAL (about0.4Gi).
  TSDB compaction-failure and WAL-corruption counters were0.
- Actual retention flags were15d and `storage.tsdb.retention.size=0B`. A six-hour
  linear growth extrapolation was a warning, not a prediction that accounts for
  later block retention/compaction.
- Longhorn1.13's V1 block-device engine was attached/healthy, unencrypted, with
  two running replicas on k3s-01 and k3s-04. The Longhorn StorageClass allows
  expansion. Both replica disks passed physical free-space/minimum-reserve and
  configured100% scheduling-budget checks for the extra20Gi per replica.
- The original StatefulSet retained claims both on deletion and scale-down.
  Its Prometheus Pod was Ready, with zero container restarts.

## Backup and guarded live procedure

Fresh backup/snapshot: `prom-expand-20261213-113000-63721f`.

- Longhorn Backup UID: `b8b032e6-eecb-4b72-a3a8-0149b77bfabd`.
- Backup target: existing `default` NFS destination `192.168.0.40:/longhorn-backups`.
- Snapshot creation: `2026-12-13T11:30:07Z`.
- Backup creation: `2026-12-13T11:33:36Z`.
- Exact backup readback: Completed, progress100, correct volume/snapshot/target,
  original volume size21474836480bytes. The backup and local snapshot were retained;
  no pruning or retention job was invoked.

This was an **online Longhorn point-in-time snapshot** while Prometheus continued
running, not a cold application backup or a restored-data acceptance test.
Longhorn admitted a documented `longhorn.io/volume-access-mode=rwo` backup label;
that benign extra label was inspected before recording backup completion.

The approved live sequence used JSON Patch tests on full original specs and UIDs:

1. Recheck the backup, healthy volume, both replicas, capacity and resource identities.
2. Set only the existing Prometheus resource's `spec.paused=true` and claim-template
   request40Gi; verify that all other specification fields are unchanged.
3. Change only the existing PVC request20Gi->40Gi. Await PVC capacity40Gi,
   Longhorn block size42949672960bytes and `expansionRequired=false`, preserving
   Pod/PVC identities throughout. No restart was needed for filesystem expansion.
4. Perform an orphan-only StatefulSet DELETE server dry-run. Read back the unchanged
   live controller, Pod and PVC before executing the same exact controller URI
   with UID/resourceVersion preconditions and `propagationPolicy=Orphan`.
5. Verify the controller is absent, its old owner reference is removed from the
   still-running Pod and the claim remains Bound. Resume only the same Prometheus
   resource's reconciliation with full-spec/UID guards.
6. Verify recreation with a40Gi template, unchanged Pod template and Retain/Retain
   policy, and adoption of the original Ready Pod. No Pod, PVC, PV or metric data
   was deleted. No force, pruning, backup restore or retention reduction was used.

This is a completed operation record, not a generic rerunnable script. If a future
resize stops midway, inspect exact state before retrying; never shrink or replace
the claim, and do not blindly unpause against an old template.

## Verified readback

- Prometheus: `kube-prometheus-stack-prometheus`; paused=false, retention15d,
  storage template40Gi, one Ready instance.
- Pod UID unchanged: `1865b5d7-97e3-4f6c-b3cf-07d9a124c451`; both containers Ready,
  restart counts0,0.
- PVC UID unchanged: `74b2467c-85d8-4704-bbe8-78a50bf6cd6e`; request/capacity40Gi.
- Bound PV remains `pvc-74b2467c-85d8-4704-bbe8-78a50bf6cd6e`; reclaim policy
  remains Delete. Expansion is not protection from subsequent PVC/namespace deletion.
- Old controller UID: `488c7265-a662-40fb-8260-02f63eb3cb93`.
- New controller UID: `450d3472-ddd7-4561-8680-9552392f419f`.
- Both original Longhorn replicas remain running/healthy, without a failure marker.
- Filesystem metrics after expansion: capacity39.20Gi, available21.23Gi /54.16%.
  Filesystem overhead means capacity differs from the40Gi block/PVC request.
- `KubePersistentVolumeFillingUp` no longer appeared for this Prometheus claim.
  Compaction-failure and WAL-corruption counters remained0; the lowest TSDB data
  timestamp remained1795802400 and retained block bytes remained18612693699.

The live operation preceded publication; temporary OutOfSync against the old20Gi
Git value was expected. Confirm Git/live reconciliation after merging, without
bulk-syncing the monitoring chart or unrelated drift.

## Renovate diagnostic result

The last three retained Renovate runs ended with `external-host-error` and native
repository exit7, involving public Immich server/chart packages on GHCR. No
specific underlying HTTP failure was exposed by those info-level records; do not
invent authentication failure or claim a proven permanent network root cause.

Approved diagnostic Job: `renovate/registry-probe-20261213-113007-242c`.
Job UID: `86d88778-2541-4343-b28c-64fee5521d6d`.

The probe used the last failed runner's exact immutable image:
`ghcr.io/renovatebot/renovate@sha256:183a671d000c8f20f9dac8c3b1100677c1edb79a0b46bcf8798f1490c785d27c`.
It ran in the Renovate namespace on the same AMD64 scheduling class, as UID12021
with Nodev24.22.3, a180-second deadline, zero retries, read-only root and dropped
capabilities. The actual Pod had no volumes, explicit environment/envFrom injection,
credential mounts or service-account token. Its command ran only bounded public
HTTPS requests, never the Renovate update executable.

Verified results: Job succeeded, process exit0; both Immich chart0.13.4 and server
v3.4.1 manifests returned200 with digests matching the workstation probes.
`https://index.docker.io/v2/` returned its expected unauthenticated401 challenge.
These anonymous short-request successes do not establish a complete registry
lookup, authenticated GitHub processing or permanent resolution of intermittent
host errors. Keep `exitCodeForErrors=true`, preserve the original failed Jobs/logs,
and inspect the next normal scheduled run before declaring Renovate recovered.

The CronJob UID and resourceVersion were unchanged after the probe. Schedule,
credentials, failed-job history and Herdr automerge behavior were not modified.
The completed diagnostic Job was retained for evidence.

## Local validation and references

Full local verifier: passed,23 Applications /559 resources. `git diff --check`
passed. Local checks are separate from the live backup/resize/probe evidence above.
The publication workflow must pass exact-head GitHub CI before merge.

- [Prometheus Operator resizing procedure](https://prometheus-operator.dev/docs/platform/storage/#resizing-volumes)
- [Longhorn1.13 volume expansion](https://longhorn.io/docs/1.13.0/nodes-and-volumes/volumes/expansion/)
- [Monitoring instructions](../monitoring/AGENTS.md)
- [Renovate failure reporting](../renovate/README.md#failure-reporting)
