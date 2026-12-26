"""Dummy-driver UI smoke tests (does not require a real window)."""
import os
os.environ["SDL_VIDEODRIVER"]="dummy"
os.environ["SDL_AUDIODRIVER"]="dummy"
import tempfile, unittest
from pathlib import Path
from main import App, pg
from engine import WIN_SCORE

class UITest(unittest.TestCase):
    def test_screens_and_input(self):
        with tempfile.TemporaryDirectory() as d:
            a=App(Path(d)/"agent.json",headless=True)
            try:
                a.viewport();a.render()
                self.assertEqual(a.state,"MENU")
                a.event(pg.event.Event(pg.KEYDOWN,key=pg.K_RETURN))
                self.assertEqual(a.state,"PLAY")
                a.update(.05);a.render()
                a.event(pg.event.Event(pg.KEYDOWN,key=pg.K_ESCAPE))
                self.assertEqual(a.state,"PAUSE");a.render()
                a.event(pg.event.Event(pg.KEYDOWN,key=pg.K_ESCAPE))
                self.assertEqual(a.state,"PLAY")
                for _ in range(WIN_SCORE):a.g.point(0)
                a.update(.02);a.render()
                self.assertEqual(a.state,"RESULT")
                a.set_state("DATA");a.render()
                a.open_menu();a.render()
                a.set_state("RESET");a.render();a.reset_memory();a.render()
                self.assertEqual(a.memory.matches,0)
                self.assertTrue(a.path.is_file())
            finally:pg.quit()
if __name__=="__main__":unittest.main()
