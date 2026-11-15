"""Isolated JSONL provenance and transaction regressions; no live DB or network."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from app import server


class JsonlStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='signaldesk-store-test-')
        self.root = Path(self.temp.name)
        self.path = self.root / 'reviews.jsonl'
        self.db_patch = patch.object(server, 'DB_PATH', self.root / 'test.sqlite3')
        self.jobs_patch = patch.object(server, 'JOBS', {})
        self.db_patch.start()
        self.jobs_patch.start()
        server.initialize()

    def tearDown(self):
        self.jobs_patch.stop()
        self.db_patch.stop()
        self.temp.cleanup()

    def write_rows(self, count=2001):
        rows = [{'id': f'review-{i}', 'text': f'The battery failed during case {i}.',
                 'product_id': 'REAL-ASIN-REFERENCE'} for i in range(count)]
        self.path.write_text(''.join(json.dumps(r) + '\n' for r in rows), encoding='utf-8')
        return rows

    def metadata(self, count):
        return {'retained_rows': count, 'files': {self.path.name: {
            'sha256': hashlib.sha256(self.path.read_bytes()).hexdigest()}}}

    def assert_rolled_back(self):
        with server.connect() as db:
            for table in ('datasets', 'feedback', 'audit', 'analysis_jobs'):
                self.assertEqual(db.execute(f'SELECT count(*) FROM {table}').fetchone()[0], 0, table)

    def test_atomic_path_replacement_hashes_the_opened_source_not_new_path(self):
        self.write_rows(2001)
        metadata = self.metadata(2001)
        original_hash = metadata['files'][self.path.name]['sha256']
        replacement = self.root / 'replacement.jsonl'
        replacement.write_text(json.dumps({'id': 'replacement', 'text': 'A different source file.'}) + '\n')
        replacement_hash = hashlib.sha256(replacement.read_bytes()).hexdigest()
        original_validate = server.validate_records
        replacements = []

        def replace_path_after_first_batch(records):
            validated = original_validate(records)
            if replacement.exists():
                # Acquisition writes a new inode then replaces the pathname.
                # The importer must finish and hash its already-open old inode.
                replacement.replace(self.path)
                replacements.append(True)
            return validated

        with patch.object(server, 'validate_records', replace_path_after_first_batch):
            did = server.store_jsonl(self.path, 'Atomic source snapshot', metadata=metadata)
        self.assertEqual(len(replacements), 1)
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(), replacement_hash)
        with server.connect() as db:
            ids = {r[0] for r in db.execute('SELECT id FROM feedback WHERE dataset_id=?', (did,))}
            audit = json.loads(db.execute('SELECT payload FROM audit WHERE dataset_id=?', (did,)).fetchone()[0])
            count = db.execute('SELECT row_count FROM datasets WHERE id=?', (did,)).fetchone()[0]
        self.assertEqual(count, 2001)
        self.assertEqual(ids, {f'review-{i}' for i in range(2001)})
        self.assertEqual(audit['input_sha256'], original_hash)
        self.assertNotEqual(audit['input_sha256'], replacement_hash)

    def test_wrong_provenance_checksum_rolls_back_flushed_batches(self):
        self.write_rows()
        metadata = self.metadata(2001)
        metadata['files'][self.path.name]['sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'checksum'):
            server.store_jsonl(self.path, 'Wrong checksum', metadata=metadata)
        self.assert_rolled_back()

    def test_wrong_provenance_row_count_rolls_back_flushed_batches(self):
        self.write_rows()
        metadata = self.metadata(9999)
        with self.assertRaisesRegex(ValueError, 'row count'):
            server.store_jsonl(self.path, 'Wrong row count', metadata=metadata)
        self.assert_rolled_back()

    def test_invalid_json_after_first_batch_rolls_back_prior_inserts(self):
        self.write_rows(2000)
        with self.path.open('a') as handle:
            handle.write('{invalid json}\n')
        with self.assertRaises(json.JSONDecodeError):
            server.store_jsonl(self.path, 'Malformed later row')
        self.assert_rolled_back()

    def test_duplicate_id_across_batches_rolls_back_every_row(self):
        self.write_rows(2000)
        with self.path.open('a') as handle:
            handle.write(json.dumps({'id': 'review-0', 'text': 'A different duplicate-ID review.'}) + '\n')
        with self.assertRaises(sqlite3.IntegrityError):
            server.store_jsonl(self.path, 'Duplicate across batches')
        self.assert_rolled_back()

    def test_checksum_includes_blank_lines_and_original_utf8_bytes(self):
        content = (' \n' + json.dumps({'id': 'a', 'text': 'The café speaker sounds good.'}, ensure_ascii=False)
                   + '\r\n\n' + json.dumps({'id': 'b', 'text': 'The screen failed.'}) + '\n')
        self.path.write_bytes(content.encode('utf-8'))
        metadata = self.metadata(2)
        did = server.store_jsonl(self.path, 'UTF-8 and blank lines', metadata=metadata)
        with server.connect() as db:
            audit = json.loads(db.execute('SELECT payload FROM audit WHERE dataset_id=?', (did,)).fetchone()[0])
            texts = [r[0] for r in db.execute('SELECT text FROM feedback WHERE dataset_id=? ORDER BY id', (did,))]
        self.assertEqual(audit['rows'], 2)
        self.assertEqual(audit['input_sha256'], hashlib.sha256(content.encode('utf-8')).hexdigest())
        self.assertEqual(texts[0], 'The café speaker sounds good.')

    def test_empty_source_leaves_no_dataset_or_audit(self):
        self.path.write_text('\n \n')
        with self.assertRaisesRegex(ValueError, 'no reviews'):
            server.store_jsonl(self.path, 'Empty')
        self.assert_rolled_back()


if __name__ == '__main__':
    unittest.main()
