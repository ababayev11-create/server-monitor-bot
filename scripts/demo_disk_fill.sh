#!/usr/bin/env bash
set -euo pipefail

target=${1:-85}
file=/var/tmp/demo_fill.bin
read -r total used < <(df --output=size,used -B1 / | tail -1)
need=$(( total * target / 100 - used ))

if [ "$need" -le 0 ]; then
  echo "Disk artıq ${target}%-dən doludur."
  exit 0
fi

fallocate -l "$need" "$file"
df -h /
echo "Təmizləmək üçün: rm -f $file"
