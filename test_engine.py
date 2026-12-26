"""Deterministic checks: python -m unittest -v test_engine"""
import json, tempfile, unittest
from pathlib import Path
from engine import *

class EngineTests(unittest.TestCase):
    def test_reflection(self):
        self.assertEqual(reflect_x(11,0,10),9)
        self.assertEqual(reflect_x(26,0,10),6)
        self.assertEqual(reflect_x(-3,0,10),3)
        x,t=project(V(500,500),V(200,-100),300)
        self.assertAlmostEqual(x,reflect_x(900))
        self.assertEqual(t,2)
    def test_rail_bounce(self):
        g=Game(seed=1);g.serve=0
        g.puck=Body(V(L+P+1,CY),V(-1000,0))
        g.step()
        self.assertGreater(g.puck.vel.x,0)
        self.assertGreaterEqual(g.puck.pos.x,L+P)
    def test_goal_mouth_and_rail(self):
        g=Game(seed=1);g.serve=0
        g.puck=Body(V(CX,T+2),V(0,-1000))
        for _ in range(10):g.step()
        self.assertEqual(g.score,[1,0])
        g.serve=0;g.puck=Body(V(L+60,T+P+1),V(0,-1000));g.step()
        self.assertEqual(g.score,[1,0]);self.assertGreater(g.puck.vel.y,0)
        g.puck=Body(V(CX,B-2),V(0,1000))
        for _ in range(10):g.step()
        self.assertEqual(g.score,[1,1])
    def test_striker_constraints(self):
        b=Body(V(CX,B-90))
        for _ in range(1000):b.drive(V(R+100,T-100),1500,STEP,"player")
        self.assertLessEqual(b.pos.x,R-M)
        self.assertGreaterEqual(b.pos.y,CY+M+3)
        b=Body(V(CX,T+90))
        for _ in range(1000):b.drive(V(L-100,B+100),1500,STEP,"ai")
        self.assertGreaterEqual(b.pos.x,L+M)
        self.assertLessEqual(b.pos.y,CY-M-3)
    def test_impulse(self):
        g=Game(seed=1)
        g.puck=Body(V(CX,B-120),V(0,250))
        g.player=Body(V(CX,B-84),V(0,-300))
        g._hit(g.player,"player")
        self.assertLess(g.puck.vel.y,0)
        self.assertEqual(g.match_shots,1); self.assertEqual(g.memory.shots,1)
        self.assertGreater(g.puck.vel.length(),250)
    def test_bounded_speed(self):
        g=Game(seed=42);g.serve=0
        g.puck=Body(V(CX,CY),V(4000,9000))
        g.step()
        self.assertLessEqual(g.puck.vel.length(),MAX_PUCK+1e-6)
    def test_memory_and_bad_data(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"agent.json"
            m=Memory();m.observe(V(CX,500),V(0,-700));m.reward(2,1)
            self.assertTrue(m.save(path))
            self.assertEqual(Memory.load(path).__dict__,m.__dict__)
            path.write_text("{ invalid",encoding="utf8")
            self.assertEqual(Memory.load(path).shots,0)
    def test_bandit_explores_then_prefers(self):
        m=Memory(); rng=random.Random(4);choices=[]
        for _ in range(5):
            i=m.pick(rng);choices.append(i);m.reward(i,i==3)
        self.assertEqual(set(choices),set(range(5)))
        for _ in range(100):
            i=m.pick(rng);m.reward(i,i==3)
        self.assertEqual(max(range(5),key=lambda i:m.counts[i]),3)
        self.assertGreater(m.counts[3],sum(m.counts)-m.counts[3])
    def test_learning_disabled(self):
        m=Memory();g=Game(m,seed=4);g.agent.learning=False
        before=json.dumps(m.__dict__,sort_keys=True)
        g.puck=Body(V(CX,B-120),V(0,250));g.player=Body(V(CX,B-84),V(0,-300))
        g._hit(g.player,"player");g.agent.pending=2
        for _ in range(WIN_SCORE):g.point(1)
        self.assertEqual(json.dumps(m.__dict__,sort_keys=True),before)
    def test_match_finish(self):
        g=Game(seed=1)
        for _ in range(WIN_SCORE):g.point(0)
        self.assertEqual(g.winner,0);self.assertEqual(g.memory.matches,1)
        self.assertEqual(g.memory.player_wins,1)
    def test_adaptive_simulated_match(self):
        m=Memory();g=Game(m,seed=3)
        for _ in range(240*240):
            g.target=V(CX,B-80);g.step();g.events.clear()
            if g.winner is not None:break
        self.assertIsNotNone(g.winner)
        self.assertTrue(m.shots>0 and sum(m.counts)>0)
        self.assertGreaterEqual(m.intercept_trials,m.intercepts)
        self.assertEqual(m.matches,1)
if __name__=="__main__":unittest.main()
