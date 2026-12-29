"""MySQL persistence for accounts, sessions and one-time email tokens."""
import os
import threading
import time
from contextlib import contextmanager

import pymysql
from pymysql.cursors import DictCursor


class DatabaseConfigError(Exception):
    """MySQL connection settings are missing or invalid."""


_schema_lock = threading.Lock()
_schema_key = None

SCHEMA = (
    '''CREATE TABLE IF NOT EXISTS river_auth_users (
        id CHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL PRIMARY KEY,
        email VARCHAR(254) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL UNIQUE,
        nickname VARCHAR(18) NOT NULL,
        password_hash VARCHAR(255) NOT NULL,
        verified BOOLEAN NOT NULL DEFAULT FALSE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci''',
    '''CREATE TABLE IF NOT EXISTS river_auth_sessions (
        token_hash CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL PRIMARY KEY,
        user_id CHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        expires DOUBLE NOT NULL,
        INDEX river_session_user (user_id),
        CONSTRAINT river_session_user_fk FOREIGN KEY (user_id) REFERENCES river_auth_users(id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4''',
    '''CREATE TABLE IF NOT EXISTS river_auth_email_tokens (
        token_hash CHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL PRIMARY KEY,
        user_id CHAR(32) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        purpose VARCHAR(16) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
        expires DOUBLE NOT NULL,
        UNIQUE KEY river_token_user_purpose (user_id, purpose),
        CONSTRAINT river_token_user_fk FOREIGN KEY (user_id) REFERENCES river_auth_users(id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4''',
)


def connection_options():
    values = {key: os.environ.get(key, '').strip() for key in ('MYSQL_HOST', 'MYSQL_DATABASE', 'MYSQL_USER')}
    if not all(values.values()) or 'MYSQL_PASSWORD' not in os.environ:
        raise DatabaseConfigError('MySQL 연결 설정이 필요합니다.')
    try:
        port = int(os.environ.get('MYSQL_PORT', '3306'))
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError as error:
        raise DatabaseConfigError('MySQL 포트 설정이 올바르지 않습니다.') from error
    options = dict(host=values['MYSQL_HOST'], port=port, database=values['MYSQL_DATABASE'],
                   user=values['MYSQL_USER'], password=os.environ['MYSQL_PASSWORD'],
                   charset='utf8mb4', cursorclass=DictCursor, autocommit=False,
                   connect_timeout=5, read_timeout=10, write_timeout=10)
    ca = os.environ.get('MYSQL_SSL_CA', '').strip()
    if ca:
        options.update(ssl_ca=ca, ssl_verify_cert=True, ssl_verify_identity=True)
    return options


def _ensure_schema(db, options):
    global _schema_key
    key = (options['host'], options['port'], options['database'], options['user'])
    if _schema_key == key:
        return
    with _schema_lock:
        if _schema_key == key:
            return
        with db.cursor() as cursor:
            for statement in SCHEMA:
                cursor.execute(statement)
        db.commit()
        _schema_key = key


@contextmanager
def connect():
    options = connection_options()
    db = pymysql.connect(**options)
    try:
        _ensure_schema(db, options)
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
    finally:
        db.close()


def get_user(email):
    with connect() as db, db.cursor() as cursor:
        cursor.execute('SELECT * FROM river_auth_users WHERE email = %s', (email,))
        return cursor.fetchone()


def create_user(user_id, email, nickname, password_hash):
    with connect() as db, db.cursor() as cursor:
        # The unique email constraint also handles concurrent registrations.
        cursor.execute('''INSERT INTO river_auth_users (id,email,nickname,password_hash)
                          VALUES (%s,%s,%s,%s) ON DUPLICATE KEY UPDATE email=email''',
                       (user_id, email, nickname, password_hash))
        cursor.execute('SELECT id FROM river_auth_users WHERE email=%s', (email,))
        existing = cursor.fetchone()
        if not existing:
            raise RuntimeError('사용자 계정을 저장하지 못했습니다.')
        return existing['id'] == user_id



def issue_token(token_hash, user_id, purpose, expires):
    with connect() as db, db.cursor() as cursor:
        human_only = " AND model_provider IS NULL" if os.environ.get('RIVER_HISTORY_ENABLED', '').strip().lower() in ('1', 'true') else ''
        cursor.execute('SELECT id FROM river_auth_users WHERE id=%s' + human_only + ' FOR UPDATE', (user_id,))
        if not cursor.fetchone():
            raise ValueError('사람 계정을 확인할 수 없습니다.')
        cursor.execute('DELETE FROM river_auth_email_tokens WHERE user_id=%s AND purpose=%s', (user_id, purpose))
        cursor.execute('INSERT INTO river_auth_email_tokens (token_hash,user_id,purpose,expires) VALUES (%s,%s,%s,%s)', (token_hash,user_id,purpose,expires))


def consume_token(token_hash, purpose, password_hash=None, user_id=None):
    with connect() as db, db.cursor() as cursor:
        cursor.execute('SELECT user_id FROM river_auth_email_tokens WHERE token_hash=%s AND purpose=%s', (token_hash,purpose))
        initial = cursor.fetchone()
        if not initial or (user_id is not None and initial['user_id'] != user_id):
            return False
        human_only = " AND model_provider IS NULL" if os.environ.get('RIVER_HISTORY_ENABLED', '').strip().lower() in ('1', 'true') else ''
        cursor.execute('SELECT id FROM river_auth_users WHERE id=%s' + human_only + ' FOR UPDATE', (initial['user_id'],))
        if not cursor.fetchone():
            return False
        cursor.execute('SELECT user_id FROM river_auth_email_tokens WHERE token_hash=%s AND purpose=%s AND expires>%s FOR UPDATE', (token_hash,purpose,time.time()))
        row = cursor.fetchone()
        if not row:
            return False
        if purpose == 'verify':
            cursor.execute('UPDATE river_auth_users SET verified=1 WHERE id=%s', (row['user_id'],))
        else:
            cursor.execute('UPDATE river_auth_users SET password_hash=%s WHERE id=%s', (password_hash,row['user_id']))
            cursor.execute('DELETE FROM river_auth_sessions WHERE user_id=%s', (row['user_id'],))
        cursor.execute('DELETE FROM river_auth_email_tokens WHERE user_id=%s AND purpose=%s', (row['user_id'],purpose))
        return True


def create_session(token_hash, user_id, expires):
    with connect() as db, db.cursor() as cursor:
        cursor.execute('DELETE FROM river_auth_sessions WHERE expires <= %s', (time.time(),))
        if os.environ.get('RIVER_HISTORY_ENABLED', '').strip().lower() in ('1', 'true'):
            cursor.execute('''INSERT INTO river_auth_sessions (token_hash,user_id,expires)
                              SELECT %s,id,%s FROM river_auth_users WHERE id=%s AND model_provider IS NULL''',
                           (token_hash, expires, user_id))
            if cursor.rowcount != 1:
                raise ValueError('사람 계정에만 로그인 세션을 발급할 수 있습니다.')
        else:
            cursor.execute('INSERT INTO river_auth_sessions (token_hash,user_id,expires) VALUES (%s,%s,%s)', (token_hash,user_id,expires))


def session_user(token_hash):
    with connect() as db, db.cursor() as cursor:
        human_only = " AND u.model_provider IS NULL" if os.environ.get('RIVER_HISTORY_ENABLED', '').strip().lower() in ('1', 'true') else ''
        cursor.execute('''SELECT u.id, u.nickname FROM river_auth_sessions s
                          JOIN river_auth_users u ON u.id=s.user_id
                          WHERE s.token_hash=%s AND s.expires>%s''' + human_only, (token_hash,time.time()))
        return cursor.fetchone()


def delete_session(token_hash):
    with connect() as db, db.cursor() as cursor:
        cursor.execute('DELETE FROM river_auth_sessions WHERE token_hash=%s', (token_hash,))
