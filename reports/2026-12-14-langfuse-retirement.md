# Cluster Langfuse retirement — 2026-12-14

## Authorization and scope

The operator explicitly approved permanent destruction of production and isolated
recovery Langfuse cluster data, retention of NAS backups, cluster tracing removal,
and a targeted idle-window Hermes restart. Workstation profiles, keys, launchers
and installed plugins were excluded. No broad Argo sync, application upgrade,
credential access, commit, push or fetch was performed by the repository editor.

## Live evidence (tool-verified, 20:19 AEDT)

The parent agent performed and verified these operations with configured
Kubernetes CLI access after explicit operator approval. The repository editor
recorded that evidence separately; local tests did not inspect the cluster.

- Root `apps` directory exclusion changed only to
  `{honcho.yaml,flannel-ipam-cleanup.yaml,langfuse.yaml}` to prevent recreation
  before publication. Repository desired state now matches that guard.
- Default cluster profile: `plugins.enabled=[agent-importers]`; house-manager:
  `plugins.enabled=[house-manager-chat-approval]`. Both:
  `plugins.disabled=[langfuse]`, `secrets.command.enabled=false`. Readbacks passed
  after the separately authorized restart.
- A guarded full-spec UID/resourceVersion patch retained the exact live Hermes
  v0.23.2 image, removing only the seven tracing environment entries
  (`HERMES_LANGFUSE_*` and `OTEL_SERVICE_NAME`), two Langfuse mounts and two volumes.
  Rollout completed; ready/live probes exited 0 and private HTTPS returned 302.
  This did not deploy the repository's pending newer Hermes image.
- Langfuse ingress and its operator-managed proxy were removed. The child
  Application had no finalizer and was orphan-deleted; production and recovery
  namespaces were deleted. Exact absence of all eight scoped PVs and Longhorn
  volumes was verified. Proxy Pod, StatefulSet, Service, ServiceAccount, Role and
  RoleBinding absence was also verified.
- `hermes-langfuse` SealedSecret/generated Secret and
  `hermes-langfuse-key-source` ConfigMap were deleted only after all live workload
  specifications proved no references. Only the exact Langfuse egress rule was
  removed from the Hermes NetworkPolicy.
- NAS backups and workstation profiles/keys were untouched. Argo remains manual;
  unpublished retirement edits and unrelated pending image drift are not synced.

## Repository changes and local validation

The [retirement boundary](../langfuse/README.md) describes removed deployment
inputs and retained historical recovery witnesses. No active Langfuse Application,
chart source or cluster-client wiring remains. Nonsecret values/ClickHouse/object
store files use `.yaml.retired` suffixes and have no deployment source; historical
helpers remain available without generating Renovate update proposals.

Full repository verification against pre-retirement `431e02f` passed with 22
Applications and 521 resources. Five exact, one-time `storage-removal` exceptions
cover the three former standalone PVCs and two StatefulSets; remove these once
the comparison base includes retirement. General storage and manual-sync guards
are unchanged. Local checks are separate from all live results above.

After PR #140 merged as `364dfa3e70aee76331688aa82b293b93a367e18b`,
verification against that baseline correctly rejected those five exceptions as
stale. The follow-up removes only those exceptions and updates this record;
full verification then passes with no policy exceptions. The pre-retirement
comparison above documents the original transition, not a current test command.

Additional local results:

- Langfuse-focused suite: 339 tests, successful with 25 dependency/native-fixture
  skips. PostgreSQL/Valkey recovery safety tests: 12 passed. Conftest: 9 passed.
  `git diff --check`, new retirement-document links and Renovate JavaScript syntax
  passed.
- Renovate 44.255.1 strict validation and real local extraction/rule assertions
  passed (193 dependency records; no `langfuse/**` records). The native RE2 addon
  was unavailable in the isolated `--ignore-scripts` install; validation used the
  tool's documented RegExp fallback. No authenticated GitHub lookup was performed.
- Full unit discovery: 643 tests, 111 skipped, one error in the unchanged Herdr
  socket-peer test (`AF_UNIX path too long` under this session's long scratch
  path). This is not a fully passing whole-repository unit run.
- Additional historical ClickHouse fixture contracts: four passed, one failed
  because the preserved fixture still pins 26.8.36.3 while the archived final
  deployment pins 26.8.42.13. This mismatch predates retirement; no native fixture
  or recovered data was executed, and no image pin/admission check was weakened
  to hide it. A future recovery plan must reconcile historical fixture pins before
  native execution. Recovery helper source remains preserved and fail-closed.
