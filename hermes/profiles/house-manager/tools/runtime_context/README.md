# Minimal plugin-command frozen-policy context fix

**Local implementation and regression artifact only; not installed or enabled.**
Parent integration now includes the narrow downstream public launch-source API
and a reproducible five-module init overlay; the initial two-module findings
below have been extended. See `../CHAT-APPROVALS.md` for enrollment and cutover.
No live Deployment, ConfigMap, image, profile credentials, model settings, auth
gate or core runtime files were changed. Local deployment manifests now contain
the reviewed overlay declaration. Public installed source was read with
`kubectl -n hermes exec deploy/hermes -c hermes -- python -c ...`.

## Reviewed base and mechanism

The public `/opt/hermes/install-stamp.json` identifies Hermes **0.23.2**, commit
`ae2a81ccc00e9b7c06301523e5bb09608397149c` (Docker, external updates).
These exact original bytes, not a mutable tag or a version string, are required:

| Runtime module | Original SHA256 |
| --- | --- |
| `gateway/session_policy.py` | `22b42f98d6ae57c23a0963530f5aa50852f55fc623dc0c7a77940d7647ab6e09` |
| `gateway/session_commands.py` | `04d0887612721c979ba254d9492a24632ae934b5afb369182e162543091db628` |
| `hermes_cli/plugin_session.py` | `4311b653262e9bed2b73cebd23824b83d943c5df99e1aa0ee88d711f8d7efe74` |
| `hermes_cli/plugins_context.py` | `2984a4def458cb1ac4b6f6406861f4dd905a00e4bb11000f3383ffca9136c25f` |
| `gateway/plugin_command_choice.py` | `f3a04b3fac8da831201b7b668652a5dca58befd87b97d3c4f16f9a6262555b77` |

`render.py:render(dict[str, bytes])` verifies all five hashes before transformation,
compiles all results, and returns only those five patched modules. Drift, partial
inputs, double application, or ambiguous anchors fail closed. CLI input/output
roots must be disjoint. The renderer uses only the standard library and never
imports/executes the source tree or modifies it in place.

The change adds `active_policy_scope(policy)` to `gateway/session_policy.py`:
set the existing `_ACTIVE_POLICY` ContextVar and reset its token in `finally`.
`_session_workspace` wraps its yield in that scope, including explicitly clearing
a nested active policy when `policy_for_source` returns None. The existing
terminal/cwd scope remains intact. Nothing calls `policy_scope`, `config`,
`effective`, `read_profile`, or credential recovery: commands must not acquire
agent-turn/model/secret side effects just to expose provenance.

The rest of `session_commands.py`, including `execute_command` and its actor,
profile, capability, admission and local-source checks, is byte-identical.
`policy_for_source` still requires the authorized `LocalSessionAdapter` route.

Rendered output SHA256:

- `gateway/session_policy.py`: `c131b910413c16108baa95a7e325d9b804345a83640480fb814cd2bf2f3acaec`
- `gateway/session_commands.py`: `7c5a59fcf459a0e530a4d8211a5fa96a2c31aed2f1d99dee5333d93a915fa32f`
- `hermes_cli/plugin_session.py`: `0cdbb86cf3a796ef57e1a7dc42b6600f38f92c6f019612b1a00eae6e7d9822d4`
- `hermes_cli/plugins_context.py`: `8e6c966cae30f614368d436ac65ab7b2492d02fa54a67abb07a348374aa8a8cf`
- `gateway/plugin_command_choice.py`: `b469fe89e4b81d4eaa097d48bdf399ab3106d6899b9d7cd7b9d358860ec4b303`

## Launch provenance and the remaining plugin seam

`ctx.session_surface()` uses `hermes_cli/plugin_session.py:context_surface` /
`session_surface`, which reads `active_policy().platform`. Before this fix a
unified-gateway command sees session-env platform **local**. After it, the
presentation surfaces are **cli**, **tui**, **desktop**.

**Never authorize on presentation surface alone.** `SURFACES` maps both `tool`
and `oneshot` to `cli`. The frozen `LocalSessionPolicy.source` retains the launch
label. `build_policy` records the same label in `request_json['source']`, defaults
it explicitly to `cli`, and uses `SURFACES[source]` for `platform`.
`provenance.py:trusted_launch_source(policy)` is a separate, fail-closed predicate
for later adapter integration. It accepts only coherent frozen evidence:

| Frozen source | Required platform | Predicate |
| --- | --- | --- |
| `cli` | `cli` | allow label |
| `tui` | `tui` | allow label |
| `gui` | `desktop` | allow label |
| `acp`, `tool`, `oneshot`, `bot_room`, `a2a` | any | deny |
| missing/unknown/`local`/`desktop`, malformed or inconsistent request | any | deny |

Installed Desktop source confirms canonical Bot Chat does **not** imply
`source='bot_room'`: `apps/desktop/src/plugins/hermes-bots/canonical-chat.ts`
lines 538–555 issues `session.create`; `apps/desktop/src/api/canonical-protocol.ts`
line 556 supplies `source: 'gui'`. Owner-created fallback Bot Chats can use
`cli` (`gateway/session_bot.py` lines 369–371). Title, `follow_profile_config`,
client name, and route labels are not authorization evidence.

**Resolved local API seam:** upstream's installed public API does not expose the
whole active policy to plugins. The reviewed downstream patch instead adds only
`PluginContext.session_launch_source()`, backed by `context_launch_source()` and
`session_launch_source()` in `hermes_cli/plugin_session.py`. It returns cli/tui/gui
or None after the same coherent frozen-source checks; it never returns policy,
configuration, model or credential objects. The plugin calls that public method,
not a private core import, and refuses a missing accessor or inconsistent surface.
Classic interactive CLI uses the owner's attached CLI reference; credentials
still require an established scoped secret context. This downstream API is not
claimed to exist in unmodified upstream Hermes. The predicate never accepts
model/client-supplied policy objects.

This is runtime provenance, **not independent human attestation**. Keep the
adapter's existing profile + verified actor gate, separately enrolled approval
principal, exact stored proposal/hash checks, server-bound choice interaction,
freshness, replay and effect-boundary readback checks. A client that already has
control/choice authority, or model code with equivalent credential authority,
is outside the protection this ContextVar fix can provide.

## Reproduce locally

From the worktree root (all fixture writes are ignored local public source):

```sh
python3 hermes/profiles/house-manager/tools/runtime_context/capture_public_sources.py
python3 hermes/profiles/house-manager/tools/runtime_context/capture_public_sources.py --upstream
python3 hermes/profiles/house-manager/tools/test_runtime_context.py
python3 hermes/profiles/house-manager/tools/runtime_context/render.py \
  --source-root hermes/profiles/house-manager/tools/runtime_context/.test-state/installed \
  --output-root hermes/profiles/house-manager/tools/runtime_context/.test-state/rendered
git diff --check
```

The collector reads a fixed allowlist below `/opt/hermes`; it never reads a
profile, session store, transcript, configuration or auth file. It pins all
fixture hashes, including an AST-extracted executor body from public
`gateway/run.py`. No upstream repository is vendored. Fresh capture refuses drift;
review and repin intentionally for another build, never weaken the hash gate.
The optional `--upstream` path captures the identical public files from immutable
commit `ae2a81ccc00e9b7c06301523e5bb09608397149c` and requires the same hashes.
It was exercised successfully and needs no cluster authentication. Use that mode
for fresh local/CI reproduction or after production has the overlay; capturing
from an already-overlaid pod must fail the pristine-source gate.

The stdlib unittest harness compiles actual installed definitions in isolation:
`LocalSessionPolicy`, `policy_for_source`, `_session_workspace`,
`_hm_run_plugin_handler`, `invoke_plugin_command`, plugin surface accessors,
and `_run_in_executor_with_context`. Unrelated dependencies are explicit stubs;
this is not a full gateway integration/UI acceptance test. It reproduces original
`local`, exercises sync/async commands across all three surfaces, denies the
noninteractive labels, verifies nested/None/error/cancel resets, concurrent tasks,
actual executor `copy_context` propagation, source-authorization refusal and
original execute-command actor/profile refusals. Input and output modules compile.

Initial local result: 11 tests passed under a clean `env -i` with
`PATH=/usr/bin:/bin TZ=UTC`. The extended 12-test suite additionally exercises the
real plugin handler using the patched accessor on all launch labels, including
full-preview cancellation without POST. Three packaging tests cover deterministic
bundle generation, mount/image/credential invariants, init idempotence and drift/
symlink refusal. This is local regression verification, not UI acceptance.

Cancellation does not erase copied provenance, so the downstream patch now also
binds a shared command-dispatch lease. Teardown closes it, and the final one-shot
claim is decided on the owning event loop, checking its task's pending cancel
count even before `finally` runs. A synchronous worker whose picker later returns
`approve_exact` cannot POST after cancellation won admission. Native viewer
pickers receive the lease cancellation predicate so the existing request loop
retires their cards. Missing leases deny this approval plugin, while unrelated
legacy picker callers keep their old behavior.

The claim is the external-I/O admission point: a cancellation that wins before it
denies submission. Cancellation AFTER an admitted request cannot unsend or undo
remote I/O. Check the ledger/readback and never automatically retry an uncertain
outcome. Provenance alone, finite preview expiry alone, or rechecking surface
labels does not provide this cancellation boundary. The regression suite includes
immediate cancel-then-release of the real synchronous picker worker.

## Packaging for parent review (not applied here)

Prefer a **reviewed derived image**, pinned to the base image digest:
verify the five original files, run the renderer into a separate build directory,
copy only the five generated modules into the derived layer, run the regression
suite, and publish under a new immutable digest. Preserve the base provenance and
record this downstream patch; do not label it an unmodified upstream build.

If a ConfigMap overlay is necessary:

1. The prepared `build_bundle.py` generates an immutable content-addressed
   ConfigMap containing only renderer/init code plus reviewed output digests,
   not vendored upstream modules. The init generates the five output files into
   disposable emptyDir; no persistent or running-image code is patched in place.
2. Use an init container with the **same exact base image digest** as the main
   container. Its `/opt/hermes` must remain unoverlaid. Verify original hashes,
   render locally in disposable scratch, and compare all generated modules
   against the reviewed output hashes. A mismatch must
   prevent startup. Do not merely verify the already-overlaid main files.
3. Mount only the five declared Python files into the main container's existing
   `gateway/` and `hermes_cli/` packages using separate **read-only subPath file
   mounts**. Do not shadow package directories or delete sibling modules.
   The init check must cover exactly the ConfigMap revision mounted by main.
4. Roll out through reviewed GitOps with a practical rollback: restore the prior
   image/overlay declaration. No shell patching, mutable entrypoint rewriting,
   `kubectl cp`, or ad hoc edits in a running container.

Before approval enablement: deploy the reviewed public provenance accessor,
exercise real CLI/TUI/Desktop Bot Chat choice rendering and verified actor/profile
isolation, test disallowed ACP/tool/oneshot/room/peer command paths end-to-end,
and verify the enrolled approval-principal boundary. Nothing here claims those
live checks or deployment have occurred.

References: [official plugin guide](https://hermes-agent.nousresearch.com/docs/developer-guide/plugins/)
and [published API](https://hermes-agent.nousresearch.com/docs/developer-guide/plugins/public-api/).

## v1.0.3 port review (local preparation, no deployment)

The v0.23.2 review above remains historical and its five byte pins are retained.
`render.py:RECIPES` now accepts **only a complete exact v0.23.2 or v1.0.3 input
inventory** (v1.0.5 is byte-identical and shares the v1.0.3 recipe); mixed
versions, extra/missing inputs, drift and double application refuse. It does not dispatch by a caller-provided version string. The transforms,
lease admission/cancellation boundary and narrow public accessors are unchanged.

The target image is
`nousresearch/hermes-agent:v1.0.3@sha256:a573bcc2879965f535d2f4be4dae7165df041f162872afde5ad5d87064682761`.
Its public install stamp identifies commit
`0d1146454c1f98757ec420f14ab480c29dc8367e`, base/display version 1.0.3 and
`payload: bootstrap`. Public sources extracted from that exact image matched
independently downloaded immutable-commit sources, including the dispatch and
executor fixtures. The v1.0.3 pins are in `V1_0_3_SHA256` and
`V1_0_3_FIXTURE_SHA256`, not replacements for the old review inventory.

Reviewed target changes relevant to this seam:

- `_session_workspace` moved terminal reset to
  `terminal_backends.terminal_scope`; its active-policy omission persists.
- `policy_for_source` still requires an authorized `LocalSessionAdapter`, but
  now refuses an authorized route whose frozen policy could not be restored.
  `build_policy` still fixes source/platform/request provenance. Both functions
  remain byte-identical in the rendered output.
- `execute_command` now uses `AuthorityRefusal` and expanded command hooks and
  admission checks. Everything outside `_session_workspace`, including these
  authorization checks, remains byte-identical.
- `_hm_run_plugin_handler` now performs existing-session lookup and supplies a
  resident-agent side-question lease through `invoke_plugin_command`. Fresh
  target fixtures exercise the actual changed functions; only external services
  are harness stubs. No side-question token is requested by the approval plugin.
- `_ask_viewers` imports `approval.clarify_gateway` and can bind an `owner`.
  The patch preserves that shape and only supplies the existing
  `ask_viewer_result(cancelled=...)` argument. The real request loop still checks
  the predicate and retires pending cards.

Reproduce the v1.0.3 fixture regression without cluster access:

```sh
TOOLS=hermes/profiles/house-manager/tools
python3 "$TOOLS/runtime_context/capture_public_sources.py" --upstream \
  --version v1.0.3 --output-root "$TOOLS/runtime_context/.test-state/v1.0.3"
HERMES_PUBLIC_SOURCE_FIXTURES="$PWD/$TOOLS/runtime_context/.test-state/v1.0.3" \
  PYTHONPATH="$TOOLS" python3 -m unittest \
  test_runtime_context test_overlay_bundle test_chat_approval_plugin -v
PYTHONPATH="$TOOLS" python3 -m runtime_context.build_bundle \
  --source-root "$TOOLS/runtime_context/.test-state/v1.0.3"
```

The Deployment references the regenerated content-addressed ConfigMap and
checksum; all 50 target fixture/overlay/approval tests pass. The strict mount and
checksum assertion remains intact.
Run the v0.23.2 fixture suite separately with `capture_public_sources.py
--upstream --version v0.23.2` and its own output root; its hashes and transform
history are preserved, not claimed as target runtime acceptance.

## v1.0.5 candidate note (shared byte recipe)

The v1.0.5 image
`nousresearch/hermes-agent:v1.0.5@sha256:26b503759c276c8cfee55026e47d3153226f9c82ee6d5eec9c6be4ec4e79588a`
(source commit `e84079c39520fd83a678a41cbeaab2c01dc4c114`) has the same five
overlay inputs and executor fixture as v1.0.3. `RECIPES` therefore keeps one
shared v1.0.3 byte identity rather than pretending the versions are
distinguishable; `UPSTREAM_COMMITS` and `FIXTURE_RECIPES` include v1.0.5 for
fixture download. Verify CI downloads v1.0.5 fixtures. The disposable probe
reports the shared recipe identity; the immutable image digest is the release
discriminator. The regenerated bundle contains the updated render.py and the
same rendered output hashes.

Reproduce the v1.0.5 candidate checks:

```sh
TOOLS=hermes/profiles/house-manager/tools
python3 "$TOOLS/runtime_context/capture_public_sources.py" --upstream \
  --version v1.0.5 --output-root "$TOOLS/runtime_context/.test-state/installed"
HERMES_PUBLIC_SOURCE_FIXTURES="$PWD/$TOOLS/runtime_context/.test-state/installed" \
  PYTHONPATH="$TOOLS" python3 -m unittest \
  test_runtime_context test_overlay_bundle test_chat_approval_plugin -v
PYTHONPATH="$TOOLS" python3 -m runtime_context.build_bundle \
  --source-root "$TOOLS/runtime_context/.test-state/installed"
```

`probe_disposable_image.py` provides an offline synthetic target-image probe:
mount only public tools read-only at `/review-tools`, pass the bundle's public
`expected.json` as `HERMES_REVIEW_EXPECTED`, set a synthetic `HERMES_HOME`, use
non-root UID/GID 10000, denied network/capabilities and disposable tmpfs
`/opt/data` and `/tmp`. It performs exact-image init/readback/idempotence, fresh
image-extracted regression/adapter tests, then attempts complete rendered-module
imports against the target dependencies. Missing dependencies are reported as
**BLOCKED**, never replaced with stubs for that full-import step.

Initial subagent attempts did not establish the original-bundle baseline: one
mount lacked `expected.json`, and later attempts were blocked by that approval
channel. Parent follow-up exercised the intact original ConfigMap bundle against
the exact target image: it refused at the original SHA256 guard as required.
The candidate disposable-image probe then passed init/readback/idempotence,
44 image-extracted regression/approval tests, complete rendered-module imports
against real target dependencies and live lease/one-shot-claim assertions. No
extra Python packages were installed to make those imports pass. Early missing
`yaml` diagnostics do not constitute a current full-import blocker; the target
uses its native `hermes_yaml` interface.

These are offline synthetic checks, not complete gateway startup, production
package bootstrap, authenticated UI/actor acceptance or a restored-data rehearsal.
Those deployment gates remain open. No production configuration, permissions,
credentials, device state or workload was changed by this review.
