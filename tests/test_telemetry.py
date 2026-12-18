"""Run with python3 -B work/test_telemetry.py (synthetic records only)."""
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


if __name__ == '__main__':
    unittest.main()
