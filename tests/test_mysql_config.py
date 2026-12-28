import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from backend.infra import auth_repository as repo
from backend.tools.migrate_sqlite_accounts import legacy_users
from backend.services.auth import AuthError, validate_password


class MysqlConfigTests(unittest.TestCase):
    def test_requires_mysql_settings(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(repo.DatabaseConfigError):
                repo.connection_options()

    def test_connection_parameters_and_optional_verified_tls(self):
        config = {'MYSQL_HOST':'db.internal','MYSQL_DATABASE':'river','MYSQL_USER':'river_app',
                  'MYSQL_PASSWORD':'example','MYSQL_PORT':'3307','MYSQL_SSL_CA':'/tmp/test-ca.pem'}
        with patch.dict(os.environ, config, clear=True):
            options = repo.connection_options()
        self.assertEqual(options['port'], 3307)
        self.assertEqual(options['charset'], 'utf8mb4')
        self.assertFalse(options['autocommit'])
        self.assertTrue(options['ssl_verify_cert'])
        self.assertTrue(options['ssl_verify_identity'])

    def test_invalid_port_rejected(self):
        config = {'MYSQL_HOST':'db','MYSQL_DATABASE':'river','MYSQL_USER':'river','MYSQL_PASSWORD':'x','MYSQL_PORT':'bad'}
        with patch.dict(os.environ, config, clear=True), self.assertRaises(repo.DatabaseConfigError):
            repo.connection_options()

    def test_transaction_commits_and_rolls_back(self):
        connection = MagicMock()
        with patch.object(repo, 'connection_options', return_value={'host':'db','port':3306,'database':'river','user':'u'}), \
             patch.object(repo, '_ensure_schema'), patch.object(repo.pymysql, 'connect', return_value=connection):
            with repo.connect():
                pass
            connection.commit.assert_called_once()
            with self.assertRaises(ValueError):
                with repo.connect():
                    raise ValueError('test')
            connection.rollback.assert_called_once()
            self.assertEqual(connection.close.call_count, 2)

    def test_password_minimum_is_four(self):
        with self.assertRaises(AuthError):
            validate_password('123')
        validate_password('1234')

    def test_missing_legacy_database_does_not_create_it(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'missing.sqlite3'
            with self.assertRaises(ValueError):
                legacy_users(path)
            self.assertFalse(path.exists())

    def test_legacy_reader_keeps_ids_and_hashes_without_modifying_source(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'legacy.sqlite3'
            with sqlite3.connect(path) as db:
                db.execute('CREATE TABLE users (id TEXT, email TEXT, nickname TEXT, password_hash TEXT, verified INTEGER)')
                db.execute('INSERT INTO users VALUES (?,?,?,?,?)', ('id1','test@example.test','name','hash',1))
            self.assertEqual(legacy_users(path), [('id1','test@example.test','name','hash',1)])
            with sqlite3.connect(path) as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM users').fetchone()[0], 1)

if __name__ == '__main__': unittest.main()
