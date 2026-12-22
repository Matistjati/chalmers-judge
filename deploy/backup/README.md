# Backups

Nightly backups of the judge and of the other apps on the same server, copied to a separate backup server.

| When (UTC) | Where | What |
| --- | --- | --- |
| 03:15 | app server | skolbesok and checklist write to `/var/backups/<app>` with scripts of their own, and keep 30 days |
| 03:45 | app server | `omogenjudge-backup` dumps to `/var/backups/omogenjudge`, reads the dump back, keeps 3 days |
| 04:30 | backup server | `pull-po-backups` copies the new files to `~/po-backups/<app>` and thins out the old ones |

The backup server keeps 7 daily, 4 weekly and 6 monthly copies of the judge, and 35 daily and 6 monthly of the others.

The backup server pulls, so the app server has no access to the old copies. Its key can only run `po-backup-serve`, a
read-only rsync of `/var/backups`, as the user `pobackup`. <https://status.progolymp.se> warns when a backup or the
copying of it is more than 26 hours old (`*.backup`, `*.offsite`).

Logs: `journalctl -t omogenjudge-backup` on the app server, `~/po-backups/pull.log` on the backup server.

## Restore

If the app server has lost its own copies, relay the files from the backup server through your machine.

```sh
# judge
psql -U postgres -f omogenjudge-DATE.globals.sql          # only on a new server: the roles
createdb -U postgres omogenjudge_restored
pg_restore -U postgres -j 2 -d omogenjudge_restored omogenjudge-DATE.dump

# skolbesok, in its directory, into an empty database
gunzip -c db-DATE.sql.gz | docker compose exec -T db sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" DATABASE'
docker compose exec -T web tar -C /data -xzf - < media-DATE.tar.gz

# checklist: stop the app, put the file in place of checklist.db, and remove checklist.db-wal and checklist.db-shm
```

Stop `omogenjudge-web` and `omogenjudge-queue` before you rename the databases to swap the judge's in.

## Add an app

Write its backups to `/var/backups/<app>`, readable by the group `pobackup`, with the date in the names
(`-2026-12-22.` or `-20261222-`). Give a file its final name only once it is complete. Then add the app to `APPS` in
`pull-po-backups`, and an `offsite` check to it in progolympstatus.

## Setup

App server: `omogenjudge-backup` and `po-backup-serve` in `/usr/local/bin`, and

```
# /etc/cron.d/omogenjudge-backup
45 3 * * * postgres /usr/local/bin/omogenjudge-backup 2>&1 | logger -t omogenjudge-backup

useradd --system --home-dir /var/lib/pobackup --shell /bin/sh pobackup
install -d -o pobackup -g pobackup -m 755 /var/lib/pobackup
install -d -o root -g pobackup -m 750 /var/lib/pobackup/.ssh
install -d -o postgres -g pobackup -m 2750 /var/backups/omogenjudge
install -d -o webmaster -g pobackup -m 2750 /var/backups/skolbesok

# /var/lib/pobackup/.ssh/authorized_keys (root:pobackup, 640)
from="BACKUP_SERVER_IP",restrict,command="/usr/local/bin/po-backup-serve" ssh-ed25519 ...
```

Backup server: `pull-po-backups` in `~/bin`, an ssh alias `po-backups` with its own key, and in the crontab

```
30 4 * * * $HOME/bin/pull-po-backups >> $HOME/po-backups/pull.log 2>&1
```
