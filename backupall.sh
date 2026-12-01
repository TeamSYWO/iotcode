#!/bin/bash
# Tager backup af hjemmemappen til backupserveren med rsync.
# Filer der bliver ændret eller slettet gemmes i en mappe med dagens dato.
SERVER="backupuser@192.168.30.2"
DEST="/srv/backup/projektteam"
DATO=$(date +%F)

rsync -avz --delete \
  --exclude='.cache/' \
  --exclude='Downloads/' \
  --exclude='.local/share/Trash/' \
  -b --backup-dir="$DEST/gamle/$DATO" \
  ~/ "$SERVER:$DEST/nyeste/"

echo "Backup færdig: $(date)"
