#!/bin/sh
# Unic on the relay's own profile. Pair with: sudo hidrelay-unic pair
export HOME=/var/lib/unic
exec /usr/local/bin/unic "$@"
