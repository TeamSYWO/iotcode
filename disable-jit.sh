#!/bin/bash
chage -E 0 myndigheder
pkill -u myndigheder
logger -t JIT "Myndighedernes adgang lukket af $SUDO_USER"
echo "Adgang for myndigheder er lukket."
