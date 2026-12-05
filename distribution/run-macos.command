#!/bin/sh
script_dir=$(dirname "$0")
exec python3 "$script_dir/vanix-importer.pyz" "$@"
