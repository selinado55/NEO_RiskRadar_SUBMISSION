from contextlib import closing
import gzip
import sqlite3
from src.db_loader import ensure_db


def _make_sample_gz(tmp_path):
    src_db = tmp_path / 'sample_src.db'
    with closing(sqlite3.connect(src_db)) as conn:
        conn.execute('CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT)')
        conn.execute("INSERT INTO items VALUES (1, 'ACB')")
        conn.commit()
    gz_path = tmp_path / 'riskradar.db.gz'
    with open(src_db, 'rb') as f_in, gzip.open(gz_path, 'wb') as f_out:
        f_out.write(f_in.read())
    src_db.unlink()
    return tmp_path / 'riskradar.db', gz_path


def test_ensure_db_extracts_when_missing(tmp_path):
    db_path, _ = _make_sample_gz(tmp_path)
    assert not db_path.exists()
    out = ensure_db(db_path)
    assert out == db_path
    assert db_path.exists()
    with closing(sqlite3.connect(db_path)) as conn:
        rows = conn.execute('SELECT id, name FROM items').fetchall()
    assert rows == [(1, 'ACB')]


def test_ensure_db_repairs_non_sqlite_placeholder(tmp_path):
    db_path, _ = _make_sample_gz(tmp_path)
    db_path.write_text('version https://git-lfs.github.com/spec/v1\n', encoding='utf-8')
    ensure_db(db_path)
    with closing(sqlite3.connect(db_path)) as conn:
        assert conn.execute('SELECT COUNT(*) FROM items').fetchone()[0] == 1


def test_ensure_db_noop_when_valid_sqlite_exists(tmp_path):
    db_path = tmp_path / 'existing.db'
    with closing(sqlite3.connect(db_path)) as conn:
        conn.execute('CREATE TABLE t (x INT)')
        conn.execute('INSERT INTO t VALUES (42)')
        conn.commit()
    mtime_before = db_path.stat().st_mtime_ns
    ensure_db(db_path)
    assert db_path.stat().st_mtime_ns == mtime_before
