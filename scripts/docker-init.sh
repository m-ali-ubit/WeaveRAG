#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
if [ -e deploy/.env ]; then
  echo 'deploy/.env already exists; keeping its credentials.'
  exit 0
fi
umask 077
password=$(od -An -N24 -tx1 /dev/urandom | tr -d ' \n')
# noclobber protects credentials if two setup processes run concurrently.
(set -C; printf 'POSTGRES_PASSWORD=%s\n' "$password" > deploy/.env)
echo 'Created deploy/.env with a generated database password.'
