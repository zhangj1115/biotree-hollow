#!/bin/sh
set -eu
TASK_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
for TASK_PYTHON in python3 python; do
  if command -v "$TASK_PYTHON" >/dev/null 2>&1 && "$TASK_PYTHON" -c 'import sys,sqlite3; assert sys.version_info >= (3,9); sqlite3.connect(":memory:").execute("CREATE VIRTUAL TABLE t USING fts5(x)")' 2>/dev/null; then
    exec "$TASK_PYTHON" -X utf8 "$TASK_DIR/install.py" "$@"
  fi
done
printf '%s\n' '需要 Python 3.9+（SQLite FTS5）；请按 docs/INSTALL.md 配置环境后重试。' >&2
exit 2
