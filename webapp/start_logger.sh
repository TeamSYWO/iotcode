#!/bin/bash
# Starter loggeren (ESP32 over USB -> PostgreSQL).  Kør:  ./start_logger.sh
set -e

cd "$HOME/Desktop/iotcode/webapp"
source venv/bin/activate

export DATABASE_URL="postgresql://logger:iomtprojekt2026@localhost/plejecenter"
exec python serial_to_db.py
