#!/bin/bash
# Starter dashboardet på port 5000.  Kør:  ./start_web.sh
set -e

cd "$HOME/Desktop/iotcode/webapp"
source venv/bin/activate

export DATABASE_URL="postgresql://dashboard:iomtprojekt2026@localhost/plejecenter"
exec gunicorn -w 2 -b 0.0.0.0:5000 app:app
