"""Automatic decompression helper for bundled SQLite archive (riskradar.db.gz)."""
from pathlib import Path
import gzip
import os
import shutil
import tempfile

SQLITE_HEADER = b'SQLite format 3\x00'


def _is_valid_sqlite(path: Path) -> bool:
    if not path.is_file() or path.stat().st_size < 100:
        return False
    with open(path, 'rb') as f:
        return f.read(16) == SQLITE_HEADER


def ensure_db(db_path):
    """Ensure SQLite database exists on disk; extract from .gz archive atomically if needed."""
    p = Path(db_path)
    if _is_valid_sqlite(p):
        return p
    gz = Path(f'{p}.gz')
    if not gz.is_file():
        return p
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f'{p.name}.', suffix='.tmp', dir=str(p.parent))
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        with gzip.open(gz, 'rb') as src, open(tmp_path, 'wb') as dst:
            shutil.copyfileobj(src, dst, length=1024 * 1024)
        os.replace(tmp_path, p)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
    return p
