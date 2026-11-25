#!/bin/bash
SERVER="backupuser@192.168.30.2"
DEST="/srv/backup/projektteam"
DATO=$(date +%F)

# Liste over installerede programmer (bruges ved geninstallation)
dpkg --get-selections > ~/.pakkeliste.txt

rsync -avz --delete \
  --exclude='.cache/' \
  --exclude='Downloads/' \
  --exclude='.local/share/Trash/' \
  -b --backup-dir="$DEST/gamle/$DATO" \
  ~/ "$SERVER:$DEST/nyeste/"

echo "Backup færdig: $(date)"
