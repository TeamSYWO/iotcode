#!/bin/bash
chage -E -1 myndigheder
logger -t JIT "Adgang for myndigheder åben af $SUDO_USER"
systemd-run --on-active=2h chage -E 0 myndigheder
echo "Adgang til myndigheder aktiveret! Timer startet: 2:00:00 timer."
