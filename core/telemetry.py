"""Read-only local Codex Desktop subagent statistics. Standard library, Python 3.9+."""
import datetime
import json
import os
from pathlib import Path
import sqlite3
import time
from contextlib import closing, contextmanager
from functools import lru_cache


def _home():
    return Path(os.getenv('CODEX_HOME') or '~/.codex').expanduser().resolve()


def _open(filename):
    # mode=ro still sees the live WAL. immutable=1 would silently lose new rows.
    con = sqlite3.connect((_home() / filename).as_uri() + '?mode=ro', uri=True, timeout=0.25)
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA query_only=ON')
    return con


@contextmanager
def _history():
    try:
        con = _open('thread_history_1.sqlite')
    except sqlite3.OperationalError:
        yield None
    else:
        with closing(con):
            yield con


def _text(s):
    return ' '.join((s or '').split())[:160]


def _title(row):
    return _text(row['label']) or '未命名对话'


_LABEL = "substr(coalesce(nullif(name,''),nullif(title,''),preview),1,160) as label"
_ROOTS = """ archived = 0 AND source IN ('vscode','cli','{"custom":"chatgpt"}','{"custom":"atlas"}')
            AND attached_thread_parent_id IS NULL AND (preview<>'' OR title<>'' OR name<>'') """


def _recent(db, limit):
    rows = db.execute(f"""SELECT id, {_LABEL}, updated_at_ms FROM threads
                           WHERE {_ROOTS} ORDER BY recency_at_ms DESC, updated_at_ms DESC LIMIT ?""",
                      (max(1, int(limit)),))
    return [dict(id=r['id'], title=_title(r), updated=r['updated_at_ms']/1000) for r in rows]


def recent_threads(limit=30):
    """Visible local conversations, most recent user interaction first."""
    with closing(_open('state_5.sqlite')) as db:
        return _recent(db, limit)


_STATUS = {'completed': 'done', 'failed': 'failed', 'interrupted': 'stopped',
           'cancelled': 'stopped', 'inProgress': 'running', 'waiting': 'waiting'}
_ACTIVITY = {'commandExecution': '终端命令', 'fileChange': '编辑文件', 'webSearch': '搜索网页',
             'mcpToolCall': '调用工具', 'imageView': '查看图片', 'subAgentActivity': '协作通信',
             'agentMessage': '输出消息', 'contextCompaction': '压缩上下文', 'sleep': '等待',
             'reasoning': '分析中'}
_FINAL = {'done': '已完成', 'failed': '执行失败', 'stopped': '已停止', 'waiting': '等待中',
          'unknown': '暂无状态'}


def _turn_info(history, thread_id, now):
    """Query indexed lifecycle and item-type columns only, never item_json."""
    turns = history.execute("""SELECT turn_id, status, started_at, completed_at, duration_ms
        FROM thread_turns WHERE thread_id=? ORDER BY rollout_ordinal""", (thread_id,)).fetchall()
    if not turns:
        return None
    turn = turns[-1]
    status = _STATUS.get(turn['status'], 'unknown')
    last = history.execute("""SELECT item_type, created_at_ms, completed_at_ms FROM thread_items
        WHERE thread_id=? AND turn_id=? ORDER BY rollout_ordinal DESC LIMIT 1""",
                           (thread_id, turn['turn_id'])).fetchone()
    activity, updated = '', 0
    if last:
        activity = _ACTIVITY.get(last['item_type'], '')
        updated = (last['completed_at_ms'] or last['created_at_ms'] or 0)/1000
        if status == 'running' and last['item_type'] == 'sleep' and not last['completed_at_ms']:
            status = 'waiting'
    elapsed = 0
    for t in turns:
        if t['duration_ms'] is not None:
            elapsed += max(0, t['duration_ms']/1000)
        elif t['started_at']:
            end = t['completed_at'] or (now if t is turn and status in ('running', 'waiting') else 0)
            elapsed += max(0, end - t['started_at'])
    return dict(status=status, ended=turn['completed_at'], updated=updated,
                elapsed=elapsed, activity=activity)


def _context(info):
    """The latest model call measures occupancy. Never add cached or lifetime tokens."""
    if not isinstance(info, dict):
        return None
    usage = info.get('last_token_usage')
    limit = info.get('model_context_window')
    used = usage.get('total_tokens') if isinstance(usage, dict) else None
    # Keep values safe for native integer decoding. Missing data is not an empty window.
    if (type(used) is int and 0 <= used < 2**53 and
            type(limit) is int and 0 < limit < 2**53):
        return dict(used=used, limit=limit)
    return None


class _Tail:
    """Per-file counters and latest context only. No log lines or account data cached."""
    def __init__(self):
        self.identity = self.context = self.mtime = None
        self.offset = self.ordinal = self.skip = 0
        self.status = 'unknown'
        self.started = self.ended = self.tokens = None
        self.elapsed = self.updated = 0
        self.activity = ''

    def feed(self, line, thread_id):
        ordinal = self.ordinal
        self.ordinal += 1
        if ordinal < self.skip:
            return
        # Exclude all response items: they can include prompts, arguments and tool output.
        prefix = line[:256]
        if not any(kind in prefix for kind in (b'session_meta', b'event_msg', b'token_usage_record', b'compacted')):
            return
        try:
            record = json.loads(line)
            p = record['payload']
            if ordinal == 0:
                self.skip = int(p.get('subagent_history_start_ordinal') or 0)
            if p.get('thread_id', thread_id) != thread_id:
                return
            if record['type'] == 'compacted':
                self.context = None
                return
            if record['type'] == 'token_usage_record' and p.get('thread_id') == thread_id:
                self.tokens = int(p['thread_token_usage']['total_tokens'])
            if record['type'] != 'event_msg':
                return
            kind = p.get('type')
            if kind == 'token_count':
                # Some events update only the account rate limits.
                if p.get('info') is not None:
                    self.context = _context(p['info'])
                return
            if kind == 'context_compacted':
                self.context = None
                return
            t = datetime.datetime.fromisoformat(record['timestamp'].replace('Z', '+00:00')).timestamp()
            if kind == 'task_started':
                self.started = t
                self.status, self.ended, self.activity = 'running', None, ''
            elif kind in ('task_complete', 'turn_aborted', 'task_failed') and self.started:
                self.status = {'task_complete': 'done', 'turn_aborted': 'stopped',
                               'task_failed': 'failed'}[kind]
                self.elapsed += max(0, t - self.started)
                self.ended, self.started = t, None
            elif kind in ('item_started', 'item_completed'):
                item = p['item']['type']
                self.activity = _ACTIVITY.get(item[:1].lower() + item[1:], '')
            self.updated = t
        except (AttributeError, KeyError, ValueError, TypeError, OverflowError, RecursionError):
            pass  # malformed, unrelated or newer schema

    def read(self, path, thread_id, now):
        with path.open('rb') as f:
            stat = os.fstat(f.fileno())
            identity = (stat.st_dev, stat.st_ino)
            if (identity != self.identity or stat.st_size < self.offset or
                    (stat.st_size == self.offset and self.mtime != stat.st_mtime_ns)):
                self.__init__()
                self.identity = identity
            self.mtime = stat.st_mtime_ns
            f.seek(self.offset)
            while f.tell() < stat.st_size:
                # Tool output and attachments can be very large. Keep one bounded
                # chunk in memory, and count every skipped record for fork offsets.
                line = f.readline(256 * 1024)
                metadata = b'"session_meta"' in line[:256]
                oversized = False
                while not line.endswith(b'\n') and f.tell() < stat.st_size:
                    oversized = True
                    line = f.readline(256 * 1024)
                if not line.endswith(b'\n'):
                    break  # writer has not finished this record
                if oversized:
                    self.ordinal += 1
                    if metadata and self.ordinal == 1:
                        # Cannot safely attribute inherited events without metadata.
                        self.skip = 2**63
                else:
                    self.feed(line, thread_id)
                self.offset = f.tell()
        return dict(status=self.status, ended=self.ended, updated=self.updated,
                    elapsed=self.elapsed + (max(0, now-self.started) if self.started else 0),
                    activity=self.activity, tokens=self.tokens, context=self.context)


@lru_cache(maxsize=1024)
def _tail(path, thread_id):
    return _Tail()


def _rollout(row, now):
    try:
        path = Path(row['rollout_path']).resolve()
        home = _home()
        if (path.name.endswith(row['id'] + '.jsonl') and
                any(home / d in path.parents for d in ('sessions', 'archived_sessions'))):
            return _tail(path, row['id']).read(path, row['id'], now)
    except (OSError, TypeError, ValueError, RuntimeError):
        pass
    return dict(status='unknown', ended=None, updated=0, elapsed=0, activity='', context=None)


def _agent(row, history, parent, depth, now):
    thread_id = row['id']
    info = None
    if history is not None:
        try:
            info = _turn_info(history, thread_id, now)
        except sqlite3.OperationalError:
            pass
    rollout = _rollout(row, now)
    if not info:
        info = rollout
    # A spawn edge can remain 'open' for a completed agent awaiting another assignment.
    # The last turn, not the lifetime of that edge, defines the displayed status.
    start = row['created_at_ms']/1000
    updated = max(row['updated_at_ms']/1000, info['updated'], info['ended'] or 0)
    status = info['status']
    end = info['ended']
    elapsed = info['elapsed']
    if status in ('running', 'waiting', 'unknown'):
        if row['edge_status'] in ('closed', 'stopped', 'interrupted'):
            status, end = 'stopped', updated
        elif now - updated > 1800 and status == 'running':
            status = 'unknown'  # stale in-progress record after an app crash
            elapsed = max(0, elapsed - (now - updated))
    path = _text(row['agent_path'])
    task = path.rsplit('/', 1)[-1] or _text(row['agent_role']) or '未命名任务'
    name = _text(row['agent_nickname']) or task
    return dict(id=thread_id, name=name, task=task, path=path, parent_id=parent,
                context=rollout['context'], depth=depth, status=status, started=start, ended=end, updated=updated,
                elapsed=round(elapsed, 3), tokens=info.get('tokens') or row['tokens_used'] or None,
                activity=_FINAL.get(status) or info['activity'] or '执行中')


def snapshot(thread_id=None):
    """Return all descendants in tree order. Times are Unix seconds, elapsed excludes idle gaps."""
    with closing(_open('state_5.sqlite')) as db, _history() as history:
        if not thread_id:
            recent = _recent(db, 1)
            thread_id = recent[0]['id'] if recent else None
        root = db.execute(f'SELECT id,rollout_path,{_LABEL} FROM threads WHERE id=?', (thread_id,)).fetchone()
        if not root:
            return dict(id='', title='暂无本地对话', agents=[], context=None)
        agents, seen = [], {thread_id}
        now = time.time()
        stack = [(thread_id, 0, None)]
        while stack:
            parent, depth, row = stack.pop()
            if row is not None:
                if row['id'] in seen:
                    continue
                seen.add(row['id'])
                agents.append(_agent(row, history, parent, depth, now))
                parent = row['id']
            children = db.execute("""SELECT t.id,t.agent_path,t.agent_nickname,t.agent_role,
                         t.updated_at_ms,t.created_at_ms,t.tokens_used,t.rollout_path,e.status AS edge_status
                     FROM thread_spawn_edges e JOIN threads t ON t.id=e.child_thread_id
                     WHERE e.parent_thread_id=? ORDER BY t.created_at_ms DESC,t.id DESC""", (parent,))
            stack.extend((parent, depth+1, child) for child in children)
        return dict(id=root['id'], title=_title(root), agents=agents, context=_rollout(root, now)['context'])
