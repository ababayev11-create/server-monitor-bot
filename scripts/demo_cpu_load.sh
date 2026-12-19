#!/usr/bin/env bash
seconds=${1:-240}
echo "CPU ${seconds} saniyə yüklənir..."
for _ in $(seq "$(nproc)"); do
  timeout "$seconds" sh -c 'while :; do :; done' &
done
wait
echo "Bitdi."
