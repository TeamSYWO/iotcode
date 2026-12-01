#!/bin/bash
# Giver myndigheder adgang i 2 timer (just-in-time). Køres med sudo.
chage -E -1 myndigheder   # -1 = kontoen udløber aldrig, så den er åben
logger -t JIT "Adgang for myndigheder åben af $SUDO_USER"
# Lukker kontoen igen automatisk om 2 timer
systemd-run --on-active=2h chage -E 0 myndigheder
echo "Adgang til myndigheder aktiveret! Timer startet: 2:00:00 timer."
