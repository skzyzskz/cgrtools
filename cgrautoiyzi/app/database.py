"""SQLite database for storing iyzico APIs (site + token combos with 3DS OFF)."""
import sqlite3, os, threading
from datetime import datetime, timedelta

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cgr_apis.db')
_lock = threading.Lock()

# Import mongo logger (optional, won't fail if not available)
try:
    from app import mongo_logger as mlog
except:
    mlog = None

def _conn():
    return sqlite3.connect(DB_PATH, check_same_thread=False)

_COLS = 'id, site, token, price, three_ds, platform, status, status_reason, created_at, gateway, profile_id, integration_type'

def _row_to_dict(r):
    if not r: return None
    return {
        'id': r[0], 'site': r[1], 'token': r[2], 'price': r[3], 'three_ds': r[4],
        'platform': r[5], 'status': r[6] or 'active', 'status_reason': r[7], 'created_at': r[8],
        'gateway': r[9] if len(r) > 9 else 'iyzico',
        'profile_id': r[10] if len(r) > 10 else None,
        'integration_type': r[11] if len(r) > 11 else 'unknown',
    }

def init_db():
    with _lock:
        c = _conn()
        c.execute('''CREATE TABLE IF NOT EXISTS apis (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            site TEXT NOT NULL,
            token TEXT NOT NULL,
            price TEXT,
            three_ds TEXT,
            platform TEXT,
            status TEXT DEFAULT 'active',
            status_reason TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            gateway TEXT DEFAULT 'iyzico',
            profile_id TEXT,
            integration_type TEXT DEFAULT 'unknown'
        )''')
        for col, typedef in [('status', 'TEXT DEFAULT "active"'), ('status_reason', 'TEXT'),
                             ('gateway', 'TEXT DEFAULT "iyzico"'), ('profile_id', 'TEXT'),
                             ('integration_type', 'TEXT DEFAULT "unknown"')]:
            try: c.execute(f'ALTER TABLE apis ADD COLUMN {col} {typedef}')
            except: pass
        c.commit(); c.close()

def add_api(site, token, price='', three_ds='', platform='', gateway='iyzico', profile_id=None, integration_type='unknown'):
    site_clean = site.lower().strip()
    if site_clean.startswith('www.'):
        site_clean = site_clean[4:]

    with _lock:
        c = _conn()
        existing = c.execute(
            'SELECT id FROM apis WHERE LOWER(REPLACE(site, "www.", "")) = ? AND gateway = ?',
            (site_clean, gateway)
        ).fetchone()

        if existing:
            c.close()
            return None

        cur = c.execute(
            'INSERT INTO apis (site, token, price, three_ds, platform, gateway, profile_id, integration_type) VALUES (?,?,?,?,?,?,?,?)',
            (site, token, str(price or ''), three_ds, platform, gateway, profile_id, integration_type))
        row_id = cur.lastrowid
        c.commit(); c.close()

    if mlog:
        try:
            is_3ds = three_ds != 'NON-3DS' and three_ds != ''
            price_float = float(price) if price else 0
            mlog.log_api_created(site, token, price_float, is_3ds, platform, status="active")
        except: pass

    return row_id

def get_apis(status_filter=None, gateway_filter=None):
    with _lock:
        c = _conn()
        q = f'SELECT {_COLS} FROM apis'
        conds, params = [], []
        if status_filter: conds.append('status=?'); params.append(status_filter)
        if gateway_filter: conds.append('gateway=?'); params.append(gateway_filter)
        if conds: q += ' WHERE ' + ' AND '.join(conds)
        q += ' ORDER BY id DESC'
        rows = c.execute(q, params).fetchall()
        c.close()
        return [_row_to_dict(r) for r in rows]


def get_apis_by_gateway(gateway):
    return get_apis(gateway_filter=gateway)


def get_active_apis():
    """Get only active APIs"""
    return get_apis(status_filter='active')


def get_passive_apis():
    """Get only passive APIs"""
    return get_apis(status_filter='passive')


def get_api_by_id(api_id):
    with _lock:
        c = _conn()
        r = c.execute(f'SELECT {_COLS} FROM apis WHERE id=?', (api_id,)).fetchone()
        c.close()
        return _row_to_dict(r)


def set_api_status(api_id, status, reason=None):
    """Set API status ('active' or 'passive') with optional reason"""
    api_info = get_api_by_id(api_id)
    old_status = api_info['status'] if api_info else 'unknown'
    
    with _lock:
        c = _conn()
        c.execute('UPDATE apis SET status=?, status_reason=? WHERE id=?', (status, reason, api_id))
        c.commit(); c.close()
    
    # MongoDB: Log status change
    if mlog and api_info:
        try:
            mlog.log_api_status_change(api_info['site'], old_status, status, reason)
        except:
            pass


def disable_api(api_id, reason="3DS detected"):
    """Disable an API (set to passive)"""
    set_api_status(api_id, 'passive', reason)


def enable_api(api_id):
    """Enable an API (set to active)"""
    set_api_status(api_id, 'active', 'manually enabled')

def delete_api(api_id):
    # Get API info before deleting for logging
    api_info = get_api_by_id(api_id)
    
    with _lock:
        c = _conn()
        c.execute('DELETE FROM apis WHERE id=?', (api_id,))
        c.commit(); c.close()
    
    # MongoDB: Log API deletion
    if mlog and api_info:
        try:
            mlog.log_api_status_change(api_info['site'], "active", "deleted", "manually deleted")
        except:
            pass

def clear_old_apis(hours=24):
    with _lock:
        c = _conn()
        cutoff = (datetime.now() - timedelta(hours=hours)).isoformat()
        c.execute('DELETE FROM apis WHERE created_at < ?', (cutoff,))
        c.commit(); c.close()

def delete_apis(api_ids):
    """Delete multiple APIs by ID list."""
    with _lock:
        c = _conn()
        for aid in api_ids:
            c.execute('DELETE FROM apis WHERE id=?', (aid,))
        c.commit(); c.close()

def delete_all_apis():
    with _lock:
        c = _conn()
        c.execute('DELETE FROM apis')
        c.commit(); c.close()

def count_apis():
    with _lock:
        c = _conn()
        n = c.execute('SELECT COUNT(*) FROM apis').fetchone()[0]
        c.close()
        return n

init_db()
