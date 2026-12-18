from pathlib import Path
import sys, tempfile, unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).parent.parent / "core"))
import bridge

class TestRoute(unittest.TestCase):
    def test_pid_and_partial(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            sub=root/'2026/12/18'
            sub.mkdir(parents=True)
            f=sub/'codex-desktop-run-789-t0-info.log'
            line='2026-12-18T02:30:30.261Z IAB_LIFECYCLE received browser sidebar owner sync conversationId=placeholder ownerRoutePath='
            f.write_text(line+'/local/initial windowId=1\n'+line+'/local/second')
            r=bridge.Routes(root)
            self.assertFalse(r.read(888))
            self.assertEqual(r.read(789),'/local/initial')
            with f.open('a') as file: file.write(' windowId=1\n')
            self.assertEqual(r.read(789),'/local/second')
            with f.open('a') as file: file.write(line+'/ windowId=1\n')
            self.assertEqual(r.read(789),'/')
    def test_blank(self):
        with patch.object(bridge.routes,'read',return_value='/'),patch.object(bridge.telemetry,'recent_threads',return_value=[]),patch.object(bridge.telemetry,'snapshot') as snap:
            self.assertEqual(bridge.read({'pid':1})['agents'],[])
            snap.assert_not_called()
    def test_recent(self):
        with patch.object(bridge.telemetry,'recent_threads',return_value=[]),patch.object(bridge.telemetry,'snapshot',return_value={'id':'id'}) as snap:
            self.assertEqual(bridge.read({'pid':0})['mode'],'recent')
            snap.assert_called_once_with(None)
if __name__=='__main__': unittest.main()
