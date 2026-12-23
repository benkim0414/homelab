"""Exercise the Forgejo backup against a small data volume."""
from contextlib import closing
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tarfile
import tempfile
import types
import unittest
from unittest.mock import patch

import yaml


ROOT = Path(__file__).resolve().parents[2]
MODULE = types.ModuleType('forgejo_backup')
SOURCE = yaml.safe_load((ROOT / 'forgejo/backup-configmap.yaml').read_text())['data']['backup.py']
exec(compile(SOURCE, 'forgejo/backup-configmap.yaml:backup.py', 'exec'), MODULE.__dict__)
CRONJOB = yaml.safe_load((ROOT / 'forgejo/backup-cronjob.yaml').read_text())
CONTAINER = CRONJOB['spec']['jobTemplate']['spec']['template']['spec']['containers'][0]
REPOSITORIES = 'git/gitea-repositories'


def git(*arguments):
    subprocess.run(['git', *arguments], check=True, capture_output=True)


class ForgejoBackupTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.data, self.backups = self.root / 'data', self.root / 'backups'
        self.backups.mkdir()
        (self.data / 'gitea/conf').mkdir(parents=True)
        (self.data / 'gitea/conf/app.ini').write_text('fixture')
        (self.data / 'queues').mkdir()
        (self.data / 'queues/item').write_text('fixture')
        # An open WAL writer, as in the running server.
        self.live = sqlite3.connect(self.data / 'forgejo.db')
        self.addCleanup(self.live.close)
        self.live.execute('PRAGMA journal_mode=WAL')
        self.live.execute('CREATE TABLE repository (id INTEGER, is_empty INTEGER)')
        self.live.commit()

    def add_repository(self, name):
        work = self.root / 'work'
        git('init', '-q', '-b', 'main', str(work))
        git('-C', str(work), '-c', 'user.name=t', '-c', 'user.email=t@example.test',
            '-c', 'commit.gpgsign=false', 'commit', '-q', '--allow-empty', '-m', 'one')
        bare = self.data / REPOSITORIES / 'ben' / name
        git('clone', '-q', '--bare', str(work), str(bare))
        self.live.execute('INSERT INTO repository VALUES (1, 0)')
        self.live.commit()
        return bare

    def run_backup(self):
        environment = {item['name']: item['value'] for item in CONTAINER['env']}
        environment |= {'BACKUP_SOURCE': str(self.data), 'BACKUP_TARGET': str(self.backups)}
        old = os.umask(0o022)
        try:
            with patch.dict(os.environ, environment), patch('builtins.print'):
                MODULE.main()
        finally:
            os.umask(old)

    def archives(self):
        return sorted(path.name for path in self.backups.iterdir())

    def test_archive_holds_wal_data_config_and_repositories(self):
        running = self.add_repository('r.git') / 'objects/tmp_objdir-incoming-1'
        running.mkdir()
        self.run_backup()
        (name,) = self.archives()
        self.assertEqual((self.backups / name).stat().st_mode & 0o777, 0o600)
        with tarfile.open(self.backups / name) as archive:
            self.assertFalse({'forgejo.db-wal', 'forgejo.db-shm'} & set(archive.getnames()))
            archive.extractall(self.root / 'restored', filter='data')
        restored = self.root / 'restored'
        with closing(sqlite3.connect(restored / 'forgejo.db')) as database:
            self.assertEqual(database.execute('SELECT count(*) FROM repository').fetchone(), (1,))
        self.assertTrue((restored / 'gitea/conf/app.ini').is_file())
        self.assertTrue((restored / REPOSITORIES / 'ben/r.git/HEAD').is_file())
        self.assertFalse((restored / 'queues').exists())
        self.assertEqual(list(restored.rglob('tmp_objdir-*')), [])

    def test_server_without_repositories(self):
        self.run_backup()
        self.assertEqual(len(self.archives()), 1)

    def test_refs_are_archived_before_objects(self):
        names = [path.name for path in MODULE.repository_order(self.add_repository('r.git'))]
        self.assertEqual(names[-1], 'objects')
        self.assertIn('refs', names)

    def test_damaged_repository_publishes_nothing(self):
        bare = self.add_repository('r.git')
        for item in (bare / 'objects').rglob('*'):
            if item.is_file():
                item.unlink()
        with self.assertRaises(subprocess.CalledProcessError):
            self.run_backup()
        self.assertEqual(self.archives(), [])

    def test_repository_without_its_refs_publishes_nothing(self):
        bare = self.add_repository('r.git')
        (bare / 'packed-refs').unlink(missing_ok=True)
        for item in (bare / 'refs').rglob('*'):
            if item.is_file():
                item.unlink()
        with self.assertRaisesRegex(RuntimeError, '0 with refs'):
            self.run_backup()
        self.assertEqual(self.archives(), [])

    def test_missing_repository_or_config_publishes_nothing(self):
        shutil.rmtree(self.add_repository('r.git'))
        with self.assertRaisesRegex(RuntimeError, 'holds 0 Git repositories'):
            self.run_backup()
        self.live.execute('DELETE FROM repository')
        self.live.commit()
        (self.data / 'gitea/conf/app.ini').unlink()
        with self.assertRaisesRegex(RuntimeError, 'app.ini'):
            self.run_backup()
        self.assertEqual(self.archives(), [])

    def test_retention_keeps_seven_and_ignores_other_files(self):
        for day in range(1, 9):
            (self.backups / f'forgejo-2026010{day}T000000000000Z.tar.gz').touch()
        (self.backups / 'forgejo-20260101T000000000000Z.tar.gz.partial').touch()
        (self.backups / 'manual.tar.gz').touch()
        self.run_backup()
        names = self.archives()
        self.assertEqual(len(names), 8)
        self.assertIn('manual.tar.gz', names)
        self.assertNotIn('forgejo-20260102T000000000000Z.tar.gz', names)
        self.assertIn('forgejo-20260103T000000000000Z.tar.gz', names)


if __name__ == '__main__':
    unittest.main()
