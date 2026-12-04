#!/usr/bin/env bash
set -euo pipefail

issue_date="${1:?Expected MYT issue date}"
case "${issue_date}" in
  [0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]) ;;
  *) exit 1 ;;
esac
git fetch --no-tags origin refs/heads/main
existing="$(git ls-tree --name-only FETCH_HEAD -- \
  "news/malaysia/${issue_date}.md" "news/malaysia/${issue_date}.html")"
if [ -n "${existing}" ]; then
  echo "::notice::Malaysia issue ${issue_date} already exists on main; refusing to publish again."
  exit 1
fi
