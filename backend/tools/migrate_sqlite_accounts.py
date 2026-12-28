"""Review and optionally copy legacy SQLite accounts into MySQL without overwriting."""
import argparse
import sqlite3
from pathlib import Path
from urllib.parse import quote

import pymysql
from dotenv import load_dotenv

from backend.infra import auth_repository as repo


def legacy_users(path):
    path = Path(path).resolve()
    if not path.is_file():
        raise ValueError('기존 SQLite 계정 파일을 찾을 수 없습니다.')
    with sqlite3.connect(f'file:{quote(str(path))}?mode=ro', uri=True) as db:
        return db.execute('SELECT id,email,nickname,password_hash,verified FROM users').fetchall()


def conflicts(cursor, users):
    count = 0
    for user_id, email, *_ in users:
        cursor.execute('SELECT id FROM river_auth_users WHERE id=%s OR email=%s LIMIT 1', (user_id,email))
        if cursor.fetchone():
            count += 1
    return count


def main():
    parser = argparse.ArgumentParser(description='기존 SQLite 계정의 MySQL 이전을 확인합니다.')
    parser.add_argument('--sqlite-path', default='.local-data/auth.sqlite3')
    parser.add_argument('--apply', action='store_true', help='충돌이 없을 때만 계정을 실제로 복사합니다.')
    args = parser.parse_args()
    load_dotenv(Path(__file__).resolve().parents[2] / '.env', override=False)
    users = legacy_users(args.sqlite_path)
    if not args.apply:
        db = pymysql.connect(**repo.connection_options())
        try:
            with db.cursor() as cursor:
                cursor.execute('SELECT COUNT(*) AS count FROM information_schema.tables WHERE table_schema=DATABASE() AND table_name=%s', ('river_auth_users',))
                conflict_count = conflicts(cursor, users) if cursor.fetchone()['count'] else 0
        finally:
            db.close()
        print(f'이전 대상: {len(users)}개 계정, 충돌: {conflict_count}개. 실제 복사하려면 --apply를 사용하세요.')
        print('기존 SQLite 데이터는 유지되며 로그인 세션과 미사용 확인 코드는 이전하지 않습니다.')
        return
    with repo.connect() as db, db.cursor() as cursor:
        conflict_count = conflicts(cursor, users)
        if conflict_count:
            raise ValueError(f'{conflict_count}개 계정이 이미 존재해 이전하지 않았습니다.')
        cursor.executemany('INSERT INTO river_auth_users (id,email,nickname,password_hash,verified) VALUES (%s,%s,%s,%s,%s)', users)
    print(f'{len(users)}개 계정을 복사했습니다. 사용자는 다시 로그인해야 합니다.')


if __name__ == '__main__':
    try:
        main()
    except (repo.DatabaseConfigError, pymysql.MySQLError, sqlite3.Error, ValueError) as error:
        # Avoid printing connection details and account data.
        if isinstance(error, (pymysql.MySQLError, sqlite3.Error)):
            raise SystemExit('저장소에 연결하거나 계정을 읽지 못했습니다. 설정을 확인해 주세요.') from None
        raise SystemExit(str(error)) from None
