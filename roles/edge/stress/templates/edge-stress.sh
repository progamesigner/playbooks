#!/bin/sh
load=$(shuf -i {{ stress_load_min }}-{{ stress_load_max }} -n 1)
minutes=$(shuf -i {{ stress_minutes_min }}-{{ stress_minutes_max }} -n 1)
echo "load=${load}% minutes=${minutes}"
exec stress-ng --cpu 0 --cpu-load "$load" --timeout "${minutes}m" --temp-path /tmp --quiet
