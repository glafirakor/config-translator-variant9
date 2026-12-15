#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
case "${1:-}" in
  setup) python3 -m pip install -r requirements.txt ;;
  test) python3 -m unittest discover -s tests -v ;;
  *) python3 -m src.main "$@" ;;
esac
