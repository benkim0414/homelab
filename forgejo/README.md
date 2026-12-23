# Forgejo

Private, single-replica Forgejo for Git hosting over HTTPS. ArgoCD remains on
manual sync; publishing this directory does not itself deploy the application.

## Desired state

- URL: `https://forgejo.tailbd291c.ts.net` (Tailscale ingress only)
- Helm chart: `forgejo` `17.3.5` from `code.forgejo.org/forgejo-helm`
- Forgejo: `15.0.14` LTS, rootless image pinned by multi-platform digest
- One replica using SQLite, with repositories, database, configuration and
  generated application secrets on the `forgejo-data` 10 GiB Longhorn claim
- `forgejo-retain` StorageClass: two Longhorn replicas, ext4, reclaim `Retain`
- HTTPS Git only. SSH is disabled and no SSH Service is exposed outside the cluster.
- Registration is disabled, sign-in is required for repository views, and new
  repositories default to private.

The chart's `forgejo-admin` Secret supplies the initial `forgejo-admin`
administrator. Its random password is preserved across ArgoCD renders by the
Application's narrow `/data/password` ignore rule; `initialOnlyRequireReset`
prevents later pod restarts from resetting a password changed in Forgejo.

To retrieve the initial username and password on an operator terminal:

```bash
kubectl -n forgejo get secret forgejo-admin \
  -o jsonpath='{.data.username}' | base64 -d; echo
kubectl -n forgejo get secret forgejo-admin \
  -o jsonpath='{.data.password}' | base64 -d; echo
```

Sign in at the URL above and choose a new password when prompted. The Secret
contains the initial password only after that change; do not use it as a
password-reset mechanism. Create additional users from the Forgejo admin UI.

## Access and verification

Clone over HTTPS from a tailnet client:

```bash
git clone https://forgejo.tailbd291c.ts.net/OWNER/REPOSITORY.git
```

Use a Forgejo username and password or personal access token as Git credentials.
Do not place credentials in the remote URL.

After deployment, verify:

1. The `forgejo` Application is Synced/Healthy at the reviewed revision and the
   Deployment is Ready with zero unexpected restarts.
2. The PVC is Bound to a PV using `forgejo-retain`, and its Longhorn volume is
   healthy with two replicas.
3. `https://forgejo.tailbd291c.ts.net/api/healthz` returns a successful response
   from an approved tailnet client.
4. The initial admin can sign in, must change the generated password, and can
   create a private repository. Perform an approved clone/push/pull test.
5. The `forgejo-http` Service remains ClusterIP and no SSH exposure was added.

Local rendering and schema checks do not prove Tailscale DNS/ACL access, admin
login, Git operations, storage failover, or backup recoverability.

## Data protection and upgrades

Longhorn replication and `Retain` are not backups. No backup schedule is enabled.
Before storing valuable repositories, establish an approved backup/restore
procedure covering the complete `/data` volume, including SQLite and generated
application secrets, and test a restore to separate storage. Preserve the PVC/PV
identity during rollback and never delete the claim as routine cleanup.

For upgrades, review the chart's upgrade notes and Forgejo release notes, verify
the exact chart package and multi-platform image digest, render and inspect the
complete diff, and check capacity and recovery prerequisites. Chart 17 removed
the bundled PostgreSQL/Valkey dependencies; this installation deliberately uses
the chart-supported single-pod SQLite configuration. Sync without prune, force
or replace, then verify the exact revision, rollout, endpoint and Git operations.
A Git revert does not roll back a database migration.