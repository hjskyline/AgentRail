"""JSON line protocol over private stdio. Does not open a network socket."""
import json
from pathlib import Path
import re
import sys
import time
from contextlib import closing

sys.path.insert(0, str(Path(__file__).resolve().parent))
import telemetry

if sys.platform == 'win32':
    from windows_logs import log_roots
    LOGS = log_roots()
else:
    LOGS = [Path.home() / 'Library/Logs/com.openai.codex']
ROUTE = re.compile(rb'ownerRoutePath=([^\s]+)')
LOCAL = re.compile(r'/local/([a-f0-9-]{36})(?:[/?#].*)?$')
SYNC = b'received browser sidebar owner sync '
class Routes:
    def __init__(self, base=LOGS):
        self.base = base
        self.pid = None
        self.files = {}
        self.scan = 0
        self.last = (b'', '')
    def read(self, pid):
        if pid != self.pid:
            self.__init__(self.base)
            self.pid = pid
        if not pid:
            return ''
        now = time.monotonic()
        if now >= self.scan:
            roots = [self.base] if isinstance(self.base, Path) else self.base
            candidates = {}
            for root in roots:
                try:
                    for path in root.glob('????/??/??/codex-desktop-*-{}-t0-*.log'.format(int(pid))):
                        candidates[path] = path.stat().st_mtime
                except OSError:
                    continue
            paths = sorted(candidates, key=candidates.get, reverse=True)[:5]
            self.files = {p:self.files.get(p) for p in paths}
            self.scan = now + 4
        for p, old in list(self.files.items()):
            try:
                stat = p.stat()
                if old == (stat.st_ino,stat.st_size):
                    continue
                pos = old[1] if old and old[0]==stat.st_ino and stat.st_size>=old[1] else 0
                with p.open('rb') as f:
                    f.seek(max(pos,stat.st_size-8*1024*1024))
                    while f.tell() < stat.st_size:
                        before = f.tell()
                        line = f.readline()
                        if not line.endswith(b'\n'):
                            f.seek(before)
                            break
                        if SYNC in line:
                            m = ROUTE.search(line)
                            if m and line[:24]>=self.last[0]:
                                self.last = line[:24], m[1].decode('utf8','replace')
                    self.files[p]=stat.st_ino,f.tell()
            except OSError:
                continue
        return self.last[1]

routes=Routes()
def read(request):
    pin = request.get('pin')
    route = routes.read(request.get('pid')) if not pin else ''
    found = LOCAL.fullmatch(route)
    tid = pin or (found.group(1) if found else None)
    mode = 'pin' if pin else ('live' if route else 'recent')
    if tid:
        with closing(telemetry._open('state_5.sqlite')) as db:
            seen=set()
            while tid not in seen:
                seen.add(tid)
                parent=db.execute('SELECT parent_thread_id FROM thread_spawn_edges WHERE child_thread_id=?',(tid,)).fetchone()
                if not parent:
                    break
                tid=parent[0]
    if route and not tid:
        data=dict(id='',title='等待打开本地对话',agents=[])
    else:
        data=telemetry.snapshot(tid)
        if tid and not data['id']:
            data['title']='此对话暂无本地记录'
    data.update(mode=mode,choices=telemetry.recent_threads(80))
    return data

if __name__=='__main__':
    for line in sys.stdin:
        try:
            result = read(json.loads(line))
        except Exception as e:
            result = dict(error=type(e).__name__)
        print(json.dumps(result,ensure_ascii=True,separators=(',',':')), flush=True)
