#!/bin/bash
# Lukker myndighedernes adgang med det samme. Køres med sudo.
chage -E 0 myndigheder   # 0 = kontoen er udløbet
# Smider dem ud hvis de er logget ind lige nu
pkill -u myndigheder
logger -t JIT "Myndighedernes adgang lukket af $SUDO_USER"
echo "Adgang for myndigheder er lukket."
