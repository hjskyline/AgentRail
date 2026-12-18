"""Run with python3 -B tests/test_telemetry.py (synthetic records only)."""
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent.parent / "core"))
import telemetry


class TestSnapshot(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.logs = self.home / 'sessions'
        self.logs.mkdir()
        for p in (patch.dict(os.environ, CODEX_HOME=tmp.name), patch.object(telemetry.time,'time',return_value=200)):
            p.start()
            self.addCleanup(p.stop)
        self.db = sqlite3.connect(self.home / 'state_5.sqlite')
        self.addCleanup(self.db.close)
        self.db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE threads(id TEXT PRIMARY KEY, title, preview, name, archived DEFAULT 0,
              source DEFAULT 'vscode', attached_thread_parent_id, created_at_ms DEFAULT 100000,
              updated_at_ms DEFAULT 150000, recency_at_ms DEFAULT 100000, agent_path, agent_role,
              agent_nickname, tokens_used DEFAULT 0, rollout_path);
            CREATE TABLE thread_spawn_edges(parent_thread_id,child_thread_id,status DEFAULT 'open');
            INSERT INTO threads(id,title,name,tokens_used) VALUES ('A','original','Project',9999);
            INSERT INTO threads(id,title,archived) VALUES ('X','Archived',1);
            INSERT INTO threads(id,title,source) VALUES ('Y','Guard','guardian');
            INSERT INTO threads(id,agent_path,agent_nickname,tokens_used,source)
              VALUES ('B','/root/inspect','AgentOne',2000,'subagent'),
                     ('C','/root/inspect/report','AgentTwo',333,'subagent');
            INSERT INTO thread_spawn_edges(parent_thread_id,child_thread_id)
              VALUES ('A','B'),('B','C'),('C','A');
        """)
        self.log = self.logs / 'rollout-B.jsonl'
        self.db.execute("UPDATE threads SET rollout_path=? WHERE id='B'", (str(self.log),))
        self.db.commit()

    def history(self):
        db = sqlite3.connect(self.home / 'thread_history_1.sqlite')
        self.addCleanup(db.close)
        db.executescript("""
            CREATE TABLE thread_turns(thread_id,turn_id,status,started_at,completed_at,duration_ms,rollout_ordinal);
            CREATE TABLE thread_items(thread_id, turn_id, item_type, created_at_ms,completed_at_ms, rollout_ordinal);
            INSERT INTO thread_turns VALUES
              ('B','p','completed',100,110,10500,0),('B','q','inProgress',190,NULL,NULL,1),
              ('C','r','completed',115,139,24444,2);
            INSERT INTO thread_items VALUES ('B','q','webSearch',195000,NULL,3);
        """)
        return db

    def test_nested_projection_no_double_count_or_idle_gap(self):
        history = self.history()
        self.assertEqual(telemetry.recent_threads(), [{'id':'A','title':'Project','updated':150}])
        data = telemetry.snapshot()
        self.assertEqual([x['id'] for x in data['agents']], ['B','C'])
        a, b = data['agents']
        self.assertEqual((a['name'],a['task'],a['activity'],a['status'],a['elapsed'],a['updated']),
                         ('AgentOne','inspect','搜索网页','running',20.5,195))
        self.assertEqual((b['status'],b['elapsed'],b['depth'],b['parent_id']),('done',24.444,2,'B'))
        self.assertEqual([a['tokens'],b['tokens']], [2000,333])
        history.execute("UPDATE thread_turns SET status='interrupted',completed_at=199 WHERE turn_id='q'")
        history.commit()
        self.db.execute("UPDATE threads SET tokens_used=2020 WHERE id='B'")
        self.db.commit()
        a = telemetry.snapshot('A')['agents'][0]
        self.assertEqual((a['status'],a['tokens'],a['elapsed']),('stopped',2020,19.5))
        self.assertFalse(telemetry.snapshot('missing')['agents'])

    def test_legacy_rollout_incremental_and_truncation(self):
        def record(kind, data, secs):
            return json.dumps(dict(type=kind, payload=data, timestamp='1970-01-01T00:02:%02d.000Z'%secs))+'\n'
        events = [
            record('session_meta', {'subagent_history_start_ordinal':3}, 0),
            record('token_usage_record',dict(thread_id='A',thread_token_usage={'total_tokens':88888}),0),
            record('event_msg',dict(type='turn_aborted'),0),
            record('event_msg',dict(type='task_started'),5),
            record('token_usage_record',dict(thread_id='B',thread_token_usage={'total_tokens':2200}),10),
            record('token_usage_record',dict(thread_id='A',thread_token_usage={'total_tokens':88888}),12),
            record('event_msg',dict(type='task_complete'),23),
        ]
        self.log.write_text(''.join(events[:-1])+events[-1][:20])
        a = telemetry.snapshot()['agents'][0]
        self.assertEqual((a['status'],a['tokens'],a['elapsed']),('running',2200,75))
        with self.log.open('a') as f:
            f.write(events[-1][20:])
        for _ in range(2):
            a = telemetry.snapshot()['agents'][0]
            self.assertEqual((a['status'],a['elapsed']),('done',18))
        self.log.write_text('bad record\n'+events[3]+record('event_msg',dict(type='task_failed'),9))
        a = telemetry.snapshot()['agents'][0]
        self.assertEqual((a['status'],a['elapsed'],a['tokens']),('failed',4,2000))
        self.assertFalse((self.home / 'thread_history_1.sqlite').exists())

    def test_fallback_fails_closed_when_logs_missing(self):
        self.db.execute("UPDATE thread_spawn_edges SET status='closed' WHERE child_thread_id='B'")
        self.db.commit()
        a,b = telemetry.snapshot()['agents']
        self.assertEqual((a['status'],b['status']),('stopped','unknown'))

    def test_contexts_are_per_thread_with_projection_and_inherited_prefix(self):
        self.history()
        self.save_rollout('A', [sample(720, 1000)])
        self.save_rollout('B', [
            {'type': 'session_meta', 'payload': {'subagent_history_start_ordinal': 2}},
            sample(720, 1000)])
        self.save_rollout('C', [sample(130, 400)])
        root = telemetry.snapshot('A')
        self.assertEqual(root['context'], {'used': 720, 'limit': 1000})
        self.assertIsNone(root['agents'][0]['context'])
        self.assertEqual(root['agents'][1]['context'], {'used': 130, 'limit': 400})
        other = sample(40, 500)
        other['payload']['thread_id'] = 'A'
        self.append(self.log, sample(28, 250), other)
        new = telemetry.snapshot('A')['agents'][0]
        self.assertEqual(new['context'], {'used': 28, 'limit': 250})
        self.assertEqual((new['tokens'], new['status']), (2000, 'running'))

    def test_context_without_children_and_compaction(self):
        self.db.execute("DELETE FROM thread_spawn_edges")
        self.db.commit()
        path = self.save_rollout('A', [sample(990, 1000)])
        self.assertEqual(telemetry.snapshot()['agents'], [])
        self.append(path, {'type': 'event_msg', 'payload': {
            'type': 'token_count', 'info': None, 'rate_limits': {'plan_type': 'test'}}})
        self.assertEqual(telemetry.snapshot()['context']['used'], 990)
        self.append(path, {'type': 'compacted', 'payload': {}})
        self.assertIsNone(telemetry.snapshot()['context'])
        self.append(path, sample(55, 2000))
        self.assertEqual(telemetry.snapshot()['context'], {'used': 55, 'limit': 2000})
        self.append(path, {'type': 'event_msg', 'payload': {'type': 'context_compacted'}})
        self.assertIsNone(telemetry.snapshot()['context'])

    def test_context_missing_limit_malformed_and_partial_lines(self):
        path = self.save_rollout('A', [sample(400, 0), sample(18, None)])
        self.assertIsNone(telemetry.snapshot()['context'])
        for used, limit in [(-4, 30), (True, 120), (10, '200'), (1, 1 << 64), (None, 30)]:
            self.assertIsNone(telemetry._context(sample(used, limit)['payload']['info']))
        self.append(path, sample(0, 500))
        with path.open('ab') as stream:
            stream.write(b'broken\n'+json.dumps(sample(47, 500)).encode())
        self.assertEqual(telemetry.snapshot()['context'], {'used': 0, 'limit': 500})
        with path.open('ab') as stream:
            stream.write(b'\n')
        self.assertEqual(telemetry.snapshot()['context'], {'used': 47, 'limit': 500})
        self.append(path, {'type': 'response_item', 'payload': {'text': 'x' * 600000}})
        self.assertEqual(telemetry.snapshot()['context']['used'], 47)
        self.append(path, sample(48, 500))
        self.assertEqual(telemetry.snapshot()['context']['used'], 48)
        path.write_bytes(b'')
        self.assertIsNone(telemetry.snapshot()['context'])

    def test_reject_outside_rollout_and_mismatched_name(self):
        for path in [self.home / 'outside-A.jsonl', self.logs / 'rollout-Q.jsonl']:
            self.append(path, sample(1, 8))
            self.db.execute("UPDATE threads SET rollout_path=? WHERE id='A'", (str(path),))
            self.db.commit()
            self.assertIsNone(telemetry.snapshot()['context'])

    def save_rollout(self, key, events):
        path = self.logs / ('rollout-' + key + '.jsonl')
        self.append(path, *events)
        self.db.execute("UPDATE threads SET rollout_path=? WHERE id=?", (str(path), key))
        self.db.commit()
        return path

    @staticmethod
    def append(path, *events):
        with path.open('a', encoding='utf-8') as stream:
            for record in events:
                stream.write(json.dumps(record)+'\n')


def sample(used, limit):
    return {'type': 'event_msg', 'payload': {'type': 'token_count', 'info': {
        'last_token_usage': {'total_tokens': used, 'cached_input_tokens': 20},
        'total_token_usage': {'total_tokens': 999999},
        'model_context_window': limit}}}


if __name__ == '__main__':
    unittest.main()
