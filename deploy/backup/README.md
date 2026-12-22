# Database backups

The database is the only copy of the problems, submissions and accounts.

| When (UTC) | Where | What |
| --- | --- | --- |
| 03:45 | judge server | `omogenjudge-backup` dumps to `/var/backups/omogenjudge`, reads the dump back, keeps 3 days |
| 04:30 | backup server | `pull-judge-backup` copies new dumps to `~/omogenjudge-backup`, keeps 7 daily, 4 weekly and 6 monthly |

The backup server pulls, so the judge server has no access to the old copies. Its key can only run
`omogenjudge-backup-serve`, a read-only rsync of the dump directory, as the user `pobackup`, which owns nothing else.
<https://status.progolymp.se> warns when either half is more than 26 hours old (`judge.backup`, `judge.offsite`).

Logs: `journalctl -t omogenjudge-backup` on the judge server, `~/omogenjudge-backup/pull.log` on the backup server.

## Restore

```sh
# from the backup server, if the judge server has lost its own: relay the files through your machine
psql -U postgres -f omogenjudge-DATE.globals.sql          # only on a new server: the roles
createdb -U postgres omogenjudge_restored
pg_restore -U postgres -j 2 -d omogenjudge_restored omogenjudge-DATE.dump
```

Stop `omogenjudge-web` and `omogenjudge-queue` before you rename the databases to swap it in.

## Setup

Judge server: the two `omogenjudge-backup*` scripts in `/usr/local/bin`, and

```
# /etc/cron.d/omogenjudge-backup
45 3 * * * postgres /usr/local/bin/omogenjudge-backup 2>&1 | logger -t omogenjudge-backup

useradd --system --home-dir /var/lib/pobackup --shell /bin/sh pobackup
install -d -o pobackup -g pobackup -m 755 /var/lib/pobackup
install -d -o root -g pobackup -m 750 /var/lib/pobackup/.ssh
install -d -o postgres -g pobackup -m 2750 /var/backups/omogenjudge

# /var/lib/pobackup/.ssh/authorized_keys (root:pobackup, 640)
from="BACKUP_SERVER_IP",restrict,command="/usr/local/bin/omogenjudge-backup-serve" ssh-ed25519 ...
```

Backup server: `pull-judge-backup` in `~/bin`, an ssh alias `po-judge-backup` with its own key, and in the crontab

```
30 4 * * * $HOME/bin/pull-judge-backup >> $HOME/omogenjudge-backup/pull.log 2>&1
```
