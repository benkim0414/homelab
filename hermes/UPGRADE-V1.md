# Hermes v1.0.5 upgrade candidate — 2026-12-21

Preparation record: locally validated v1.0.5 merge candidate; no deployment was
performed. The existing cluster remains on v0.23.2. This record does not authorize
startup migrations, backup/restore, authentication changes or rollout.

## Exact upstream target

The official [v1.0.5 release](https://github.com/NousResearch/hermes-agent/releases/tag/v1.0.5)
was published on 2026-12-16. It rolls up 358 PRs since v1.0.4; the v1.0.0 notes
document the cumulative v0.23 upgrade changes. Review v1.0.4/v1.0.5 defaults and
migrations before deployment in addition to the gates below.

Verified anonymous Docker Hub registry metadata:

- Image: `nousresearch/hermes-agent:v1.0.5`.
- Index: `sha256:26b503759c276c8cfee55026e47d3153226f9c82ee6d5eec9c6be4ec4e79588a`.
- Linux AMD64: `sha256:3d26773251aebe7e8c1be2042b824c0b7502c87312ba78512b17f71993e74539`.
- Linux ARM64: `sha256:b4dcb0ef8a98de7e87c5449c9a70e806a8c8571645da4b16fbf8503e550c6c46`.
- Image source: `e84079c39520fd83a678a41cbeaab2c01dc4c114`.
- The five overlay inputs and executor fixture are byte-identical to v1.0.3, so
  the reviewed transforms and rendered output hashes are unchanged. The bundle is
  repackaged because render.py records the shared recipe; the ConfigMap name and
  checksum advance.

## Candidate scope

All 13 image references in the eight house-manager, Learning coach and Career
advisor manifest files use the v1.0.5 index, including init, runtime, browser,
broker and backup/recovery runners. Three exact-pin test expectations advance.
No storage, schedule, retention, provider/model, credential or exposure assertion
is removed. All three Applications remain manual.

Local validation for this candidate:

- Full repository verifier: 22 Applications / 521 resources.
- Unit discovery: 643 tests, with only the pre-existing environment-specific Herdr
  socket error also present on main.
- House-manager general suite: 136 tests; targeted connector/approval/runtime
  suite: 79 tests; overlay/bundle suite: 22 tests.
- Disposable exact-image probe (network denied, non-root UID/GID 10000,
  read-only root/tools, tmpfs state): init/readback/idempotence, 44
  image-extracted regression/approval tests, full rendered-module imports and
  lease assertions passed.
- `git diff --check`: passed.
- Isolated restores of the latest house-manager, career-advisor and
  learning-coach NAS backups: all SQLite integrity checks passed, and the
  house-manager acceptance workspace hash matched the prior record. Doctor --fix
  migrated config to 59 on the copies; career/learning doctor passed, while
  house-manager reached only network-dependent auxiliary OIDC failures. Session
  schema 35 migration and full gateway boot were not exercised.

## Historical v1.0.3 candidate — 2026-12-13

Preparation record: locally validated v1.0.3 merge candidate; no deployment was
performed. The existing cluster was verified on v0.23.2. This record does not authorize
startup migrations, backup/restore, authentication changes or rollout.

## Exact upstream target

The official [latest stable release](https://github.com/NousResearch/hermes-agent/releases/tag/v1.0.3)
was published on 2026-12-12. The upstream v1.0.0 release documents the cumulative
[v0.23 upgrade changes](https://github.com/NousResearch/hermes-agent/releases/tag/v1.0.0).
The v1.0.3 notes disclose a waived Linux Desktop core E2E failure; no claim is made
that every upstream acceptance check passed.

Verified anonymous Docker Hub registry metadata:

- Image: `nousresearch/hermes-agent:v1.0.3` (the unprefixed `1.0.3` tag returned 404).
- Index: `sha256:a573bcc2879965f535d2f4be4dae7165df041f162872afde5ad5d87064682761`.
- Linux AMD64: `sha256:e9dd9c02a6545a48f0f3d2c8540dfd5f84d1b2666bb14072adafacbaeaf4149d`.
- Linux ARM64: `sha256:c1ad447c15fdab8670845a29a43f5d55b0a4316da934894e67c726612ca2e7d3`.
- `stable` resolved to the same index during review; manifests use the version and
  immutable digest, not the mutable stable tag.
- Image source: `0d1146454c1f98757ec420f14ab480c29dc8367e`.
- Actual AMD64 CLI: Hermes Agent v1.0.3, Python 3.14.9, SQLite 3.53.1, UID/GID10000.

## Candidate scope

All 13 image references in eight house-manager, Learning coach and Career advisor
manifest files use the same target index, including init, runtime, browser, broker
and backup/recovery runners. Three exact-pin test expectations advance with them;
no storage, schedule, retention, provider/model, credential or exposure assertion
is removed. All three Applications remain manual.

House-manager's five-module approval-context overlay now has complete,
version-scoped exact-source recipes for v0.23.2 and v1.0.3. Mixed/missing/extra,
drifted or already-patched source inventories refuse. The original recipe remains
historical, not overwritten. The transforms and cancellation/one-shot admission
semantics are unchanged. Source/actor/profile authorization outside the narrow
workspace context remains byte-identical. See the
[overlay review](profiles/house-manager/tools/runtime_context/README.md#v103-port-review-local-preparation-no-deployment).

The Deployment references the target content-addressed bundle and checksum.
Verify CI explicitly downloads v1.0.3 public fixtures instead of validating the
new image against the old source. No running container was patched.

## Executed local validation

- Full repository verifier: passed, 23 Applications / 559 resources.
- Actionlint for the changed Verify workflow: passed.
- Specialist CLI manifest suites: five tests each passed; specialist backup
  controller/manifest suite: 49 tests passed, using generated mocked operations.
  Test messages about backups/resumption are not live backup evidence.
- Target overlay/bundle/approval host suite: 50 tests passed.
- General house-manager policy suite: 136 tests passed.
- Connector/chat-approval/runtime integration suite: 79 tests passed.
- Exact target-image probe, denied network, nonroot, read-only root and disposable
  tmpfs: intact old bundle refused at its SHA256 guard; new bundle passed init,
  readback and idempotence, 44 image-extracted regression/approval tests, full
  rendered-module imports against real image dependencies and lease assertions.
  No packages, credentials or model requests were added for these probes.
- Ordinary repository unit discovery: 650 tests, 111 skipped, one unrelated
  AF_UNIX path-length error under this profile's long scratch directory. This
  original run is not reported as a clean full-suite pass.
  Both affected Herdr health tests passed on a focused rerun returning short
  relative fixture paths inside the approved scratch root; assertions unchanged.
- `git diff --check`: passed.

Additional generated offline fixtures verified the three actual backup scripts
import under target Python, config-only seed migration 53 to58, and a new empty
session database at schema35 with SQLite integrity_check=ok. Browser executable
and native browser-harness import/help checks passed; Chrome reports158.0.8127.88.
Public historical Langfuse2.0.0 plugin source imports and omits a generated content
sentinel in metadata mode. These are not authenticated production transactions.

## Required before separately approved deployment

1. Verify a fresh whole-volume recovery checkpoint for each affected installation
   and practical old-image plus pre-upgrade-state recovery. SQLite/config migrations
   make image-only downgrade insufficient. Do not read/export grants or copy
   another profile's credentials to rehearse. Existing successful backup Jobs are
   not, by themselves, a tested target-version restore.
2. Review automatic persisted config migration (v1.0.5 stamps `_config_version: 59`;
   the v1.0.3 candidate used 58) and session schema35 changes against scoped
   configuration. Migration57 can remove the old delegation cap250; PM
   startup refreshes dependency environments and collects unused generations.
   Preserve model/provider, quota/no-paid-fallback and lazy-install policy.
3. Explicitly review new effective defaults rather than treating unchanged YAML
   as unchanged behavior: prepared compaction, background review, pending-turn
   recovery/redelivery and goal recheck/resumption can create work or inference.
   No schedule, messaging adapter or extra model request is authorized here.
4. Review house-manager's existing named-profile ownership before multiplex
   migration, including root gateway, profile routing, secret scope and frozen
   approval provenance. Do not enable Webapp/API server, alter authentication or
   expand tools merely to make owner attachment work.
5. Exercise the original s6 entrypoint, specialist idle privilege drop, gateway,
   legacy basic-auth dashboard/readiness and native owner attachment on bounded
   empty/generated fixtures. The earlier full-boot probe was blocked before
   execution by the runtime gateway lifecycle safety hook; it was not bypassed.
   CLI version, source inspection and overlay imports do not prove full boot.
6. Verify persistent PM dependencies under Python3.14, especially the installed
   Langfuse SDK/plugin and atomic scoped destination/capture helper. Base-image
   SDK absence is not tracing acceptance. Retain metadata capture and the exact
   private endpoint; do not allow cloud fallback or auto-upgrade enrollment.
7. Test actual browser bridge/CDP, node seccomp/user namespaces, renderer sandbox
   and idle cleanup; executable version/import tests do not establish isolation.
8. Review the complete live diff and capacity, then separately authorize scoped
   no-prune/no-force/no-replace syncs at the reviewed revision. Preserve all PVC
   identities and disabled integrations. Verify actual images, sustained readiness,
   native CLI/user chat and approval boundaries after any rollout.

No real-state migration, restore, production SDK authentication/export, owner
login or full s6/gateway acceptance was performed during this preparation.
The workstation Hermes install and its selected model/authentication are untouched.

References: [official updating guide](https://hermes-agent.nousresearch.com/docs/getting-started/updating)
and [official container guide](https://hermes-agent.nousresearch.com/docs/user-guide/docker).
