# Forgejo runner

Runs the Forgejo Actions jobs of [Forgejo](../forgejo/README.md) in the cluster.
ArgoCD remains on manual sync; publishing this directory does not itself deploy
the application.

## Desired state

- Two pods, `forgejo-runner-0` and `forgejo-runner-1`, only on the CI node
  `k3s-06`. They tolerate its taint `homelab/ci=true:NoSchedule`.
- Runner `13.3.0`, copied as a static binary into the pod by an init container.
- `jq` `1.7.1`, downloaded from its GitHub release at pod start and checked
  against a pinned SHA-256. For another version, change the URL and the checksum.
- Jobs run directly in the pod (`ubuntu-24.04:host`), in the official
  `node:26.12.0-trixie` image, so a workflow with `runs-on: ubuntu-24.04` needs no
  change. The pods have no Docker, no root, no privileges and no Kubernetes
  API token.
- Each pod runs one job at a time. Jobs of one pod share the home folder, and
  two copies of `pnpm/action-setup` that ran at once deleted each other's files.
  For more parallel jobs, add a pod and a registration, not `runner.capacity`.
- The processor of `k3s-06` (Xeon E5-1650 v2) has no AVX2 and no BMI2. A tool built
  for newer processors stops with `Illegal instruction` (exit 132), such as oxlint
  1.95 to 1.98 and oxfmt 0.80 to 0.83.
- All storage is temporary. A new pod starts with an empty cache.

## App runners

Two more pods, `forgejo-runner-app-0` and `forgejo-runner-app-1`, run only the
contract, e2e and recovery suites of local-projects (`weston-15.0.1:host`), in
the [image below](#image-of-the-app-suites). They differ from the pods above:

- [`loop.sh`](app-configmap.yaml) starts the runner anew for each job. Before
  that it kills every process and deletes the temporary files that an earlier job
  left, since the suites start daemons.
- A pod that must stop lets its job end first, for at most 45 minutes. A sync
  that changes the pods can take that long.
- They request 1 GiB of memory each, and may use 3 GiB. `k3s-06` has 8 GiB for
  all four pods.

## Limits of the isolation

The [network policy](network-policy.yaml) lets the pods reach only Forgejo, the
cluster DNS, and ports 80 and 443 of the public internet. Other workloads, the
Kubernetes API, the nodes, the NAS, the LAN and the tailnet are blocked.

A job runs as the same user as the runner, so it can read the registration token
of its pod and what an earlier job left behind. Run only trusted repositories
here, and accept no pull requests from people outside.

## Register the runners

Each pod reads its own registration from the Secret `forgejo-runner-registration`,
under the keys `<pod>.uuid` and `<pod>.token`. The Secret must exist before the
pods can start.

1. In Forgejo, create two runners named `forgejo-runner-0` and `forgejo-runner-1`
   under **Site administration > Actions > Runners**. Forgejo shows each UUID and
   token once.
2. On an operator terminal, save the four values to files in a new private
   folder, then seal them:

   ```bash
   umask 077
   dir=$(mktemp -d)
   for pod in forgejo-runner-0 forgejo-runner-1; do
     read -rp "$pod uuid: " value && printf %s "$value" > "$dir/$pod.uuid"
     read -rsp "$pod token: " value && printf %s "$value" > "$dir/$pod.token"; echo
   done
   kubectl -n forgejo-runner create secret generic forgejo-runner-registration \
     --from-file="$dir" --dry-run=client -o yaml |
     kubeseal --controller-name sealed-secrets-controller \
       --controller-namespace kube-system --format yaml \
       > forgejo-runner/registration-sealed-secret.yaml
   rm -r "$dir"
   ```

3. Commit only `registration-sealed-secret.yaml`. The Application already
   includes that file name.

## Image of the app suites

[`app-image/`](app-image/) is the image for the contract, e2e and recovery
suites of local-projects. It holds what they need from the system: Weston
15.0.1, a software Vulkan driver, git, ssh, jq and Node. The jobs download the
other tools themselves.

- The [workflow](../.github/workflows/app-suites-image.yml) builds and tests the
  image on a pull request. On `main` it also publishes it to
  `ghcr.io/benkim0414/app-suites` and prints the digest in its summary.
- The packages come from one pinned day of the Arch archive, because newer days
  have another Weston. Change the day in `setup.sh` only together with the
  Weston version that local-projects tests against.
- The package must be public, since the pods have no pull secret. GitHub offers
  this under **Package settings > Change visibility**.

## Register the app runners

The runners for the app suites, `forgejo-runner-app-0` and
`forgejo-runner-app-1`, have their own Secret `forgejo-runner-app-registration`.
Do not use the commands above for them: those overwrite the registrations of the
two other runners.

1. In Forgejo, open the repository that the runners serve, and create the two
   runners under **Settings > Actions > Runners** of that repository, not under
   Site administration. Forgejo shows each UUID and token once.
2. On an operator terminal, in the root of this repository:

   ```bash
   umask 077
   dir=$(mktemp -d)
   for pod in forgejo-runner-app-0 forgejo-runner-app-1; do
     read -rp "$pod uuid: " value && printf %s "$value" > "$dir/$pod.uuid"
     read -rsp "$pod token: " value && printf %s "$value" > "$dir/$pod.token"; echo
   done
   kubectl -n forgejo-runner create secret generic forgejo-runner-app-registration \
     --from-file="$dir" --dry-run=client -o yaml |
     kubeseal --controller-name sealed-secrets-controller \
       --controller-namespace kube-system --format yaml \
       > forgejo-runner/app-registration-sealed-secret.yaml
   rm -r "$dir"
   ```

3. Set `homelab/registration` in `app-statefulset.yaml` to the name of that
   repository, so that the pods restart with the new registration.
4. Commit the two files. After the sync, Forgejo shows both runners as idle.

## Verification

After a sync without prune, force or replace:

1. All four pods are Ready on `k3s-06`, and Forgejo shows their runners as idle.
2. A test workflow passes.
3. From a runner pod, a request to another workload fails, for example:

   ```bash
   kubectl -n forgejo-runner exec forgejo-runner-0 -c runner -- \
     curl -sS --max-time 5 http://vaultwarden.vaultwarden.svc.cluster.local
   ```
