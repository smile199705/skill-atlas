#!/bin/sh
set -eu

base_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$base_dir"
exec python3 local_connector.py --port "${PORT:-4178}"
