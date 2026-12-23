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

Longhorn replication and `Retain` are not backups. Preserve the PVC/PV identity
during rollback and never delete the claim as routine cleanup.

### NAS backups

`forgejo-backup` runs daily at 03:15 in `Australia/Melbourne`, before the NAS
snapshot at 03:45, and keeps seven archives. Forgejo keeps running. The job runs
on Forgejo's node, because the data volume is ReadWriteOnce, and mounts it
read-only. An archive holds the complete `/data` volume, with three differences:

- The database is a snapshot of SQLite's online backup API, so it includes the
  write-ahead log.
- `sessions`, `indexers`, `queues`, `repo-archive` and `tmp` are left out.
  Forgejo builds them again, but users sign in again and queued background tasks
  are lost.
- The objects of a push that is still running are left out.

Before the job publishes an archive, it unpacks it and checks the SQLite
integrity, `app.ini`, the number of repositories and each repository with
`git fsck`. A failed check publishes nothing and keeps the older archives. The
unpacked copy must fit in the job's 12 GiB of temporary space.

Archives live at `/storage/k3s/forgejo/backups` on the NAS, through the NFSv4
export `/k3s-storage/forgejo/backups`. They are **not encrypted** and hold the
application secrets and signing keys, so the folder has mode `0700` and each file
`0600`. The 50 GiB of the PV is a Kubernetes declaration, not an NFS quota. The
snapshots are on the same NAS, so neither copy survives the loss of its pool.

Before the first sync, create the folder on the NAS. The job runs as user `1000`:

```bash
sudo install -d -m 0755 /storage/k3s/forgejo
sudo install -d -o 1000 -g 1000 -m 0700 /storage/k3s/forgejo/backups
```

Run the job by hand and read its result:

```bash
kubectl -n forgejo create job --from=cronjob/forgejo-backup forgejo-backup-check-<date>
kubectl -n forgejo logs -f job/forgejo-backup-check-<date>
```

### Restore

Test a restore in a separate namespace with its own empty volume and no
Tailscale ingress, never over the live claim:

1. With no Forgejo running on the new volume, unpack the newest archive into it
   as user `1000`: `tar -xzf forgejo-<stamp>.tar.gz -C /data`.
2. Start the image version that wrote the archive.
3. Sign in, compare the issues and pull requests, clone a repository and run
   `git fsck` in it.

For a real recovery, first keep the damaged claim, then do the same on a new
claim. Store valuable repositories only after one such test has passed.

### Upgrades

For upgrades, review the chart's upgrade notes and Forgejo release notes, verify
the exact chart package and multi-platform image digest, render and inspect the
complete diff, and check capacity and recovery prerequisites. Chart 17 removed
the bundled PostgreSQL/Valkey dependencies; this installation deliberately uses
the chart-supported single-pod SQLite configuration. Sync without prune, force
or replace, then verify the exact revision, rollout, endpoint and Git operations.
A Git revert does not roll back a database migration.
