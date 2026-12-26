"""NEUROSTRIKE game logic. Fixed-step puck physics and a local learning agent."""
from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
import json, math, os, random
from pygame import Vector2 as V

W, H = 1280, 800
L, R, T, B = 398, 882, 112, 744
CX, CY = (L+R)/2, (T+B)/2
GOAL = 182
P, M = 12, 25
STEP = 1/240
WIN_SCORE = 7
LANES = ("LEFT", "CENTER", "RIGHT")
STRATEGIES = ("DIRECT LEFT", "DIRECT RIGHT", "BANK LEFT", "BANK RIGHT", "CENTER")
MAX_PUCK = 1350
PLAYER_SPEED = 1250

def clamp(x, lo, hi): return max(lo, min(hi, x))
def normalized(v): return v.normalize() if v.length_squared() > 1e-8 else V()
def limited(v, max_length): return normalized(v)*max_length if v.length_squared() > max_length**2 else v
def reflect_x(x, lo=L+P, hi=R-P):
    """Fold an unfolded ray into the rink, including repeated wall rebounds."""
    span = hi-lo
    return lo + span - abs((x-lo) % (2*span)-span)

def project(p, v, y):
    if abs(v.y)<1e-8: return p.x, float("inf")
    t = (y-p.y)/v.y
    return (reflect_x(p.x+v.x*t), t) if t>=0 else (p.x, float("inf"))

def lane(x): return int(clamp((x-L)/(R-L)*3, 0, 2))

def profile_file():
    base = Path(os.getenv("LOCALAPPDATA") or os.getenv("XDG_DATA_HOME") or (Path.home()/".local"/"share"))
    return base/"NeuroStrike"/"agent.json"

@dataclass
class Memory:
    matches: int = 0
    player_wins: int = 0
    ai_wins: int = 0
    shots: int = 0
    shot_lanes: list = field(default_factory=lambda:[1.,1.,1.])
    speed_avg: float = 440.
    counts: list = field(default_factory=lambda:[0]*5)
    rewards: list = field(default_factory=lambda:[0.]*5)
    intercept_trials: int = 0
    intercepts: int = 0
    @classmethod
    def load(cls, path):
        try:
            data=json.loads(Path(path).read_text(encoding="utf8"))
            if not isinstance(data,dict): return cls()
            m=cls()
            for k in ("matches","player_wins","ai_wins","shots","intercept_trials","intercepts"):
                setattr(m,k,max(0,int(data.get(k,0))))
            for k,n,d in (("shot_lanes",3,1.),("counts",5,0),("rewards",5,0.)):
                a=data.get(k,[])
                if isinstance(a,list) and len(a)==n:
                    vals=[float(x) for x in a]
                    if all(math.isfinite(x) for x in vals):
                        setattr(m,k,[max(0,int(x)) for x in vals] if k=="counts" else [max(0., x) for x in vals])
            m.rewards=[min(x,n) for x,n in zip(m.rewards,m.counts)]
            speed=float(data.get("speed_avg",440))
            m.speed_avg=clamp(speed,0,MAX_PUCK) if math.isfinite(speed) else 440
            m.intercepts=min(m.intercepts,m.intercept_trials)
            return m
        except (OSError, ValueError, TypeError, OverflowError): return cls()
    def save(self,path):
        path=Path(path)
        try:
            path.parent.mkdir(parents=True,exist_ok=True)
            tmp=path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.__dict__,indent=2),encoding="utf8")
            tmp.replace(path)
            return True
        except OSError: return False
    def observe(self,p,v):
        # Learn where the shot is heading, not just where it was struck.
        x,t=project(p,v,T+50)
        self.shots+=1
        self.shot_lanes[lane(x if math.isfinite(t) else p.x)] += 1
        self.speed_avg += .12*(v.length()-self.speed_avg)
    def pick(self,rng):
        # UCB1 exploration/exploitation: sample each arm before reusing evidence.
        untried=[i for i,n in enumerate(self.counts) if n==0]
        if untried: return rng.choice(untried)
        total=sum(self.counts)
        return max(range(5),key=lambda i:self.rewards[i]/self.counts[i]+.7*math.sqrt(math.log(total)/self.counts[i]))
    def reward(self,i,value):
        self.counts[i]+=1
        self.rewards[i]+=clamp(value,0,1)
    @property
    def favored(self):
        return max(range(3),key=lambda i:self.shot_lanes[i])
    @property
    def power(self):
        # Experience plus a limited performance correction; bounded for fair play.
        correction=clamp((self.player_wins-self.ai_wins)*.045,-.16,.22)
        return clamp(.24+.55*(1-math.exp(-self.shots/65))+correction,.18,.96)

@dataclass
class Body:
    pos: V
    vel: V=field(default_factory=V)
    def drive(self,target,speed,dt,side):
        target=V(clamp(target.x,L+M,R-M),clamp(target.y,T+M,CY-M-3) if side=="ai" else clamp(target.y,CY+M+3,B-M))
        old=self.pos.copy()
        self.pos+=limited(target-self.pos,speed*dt)
        self.vel=(self.pos-old)/dt

class Agent:
    def __init__(self,memory,rng):
        self.memory=memory; self.rng=rng
        self.target=V(CX,T+75); self.timer=0.; self.mode="GUARD"
        self.strategy=2; self.prediction=None; self.pending=None
        self.incoming=False; self.aim_noise=0
        self.learning=True
    @property
    def power(self): return self.memory.power if self.learning else .45
    def reset(self):
        self.timer=0; self.mode="GUARD"; self.prediction=None
        self.pending=None; self.incoming=False
    def choose_strategy(self):
        self.strategy=self.memory.pick(self.rng) if self.learning else self.rng.randrange(5)
        self.aim_noise=self.rng.uniform(-1,1)*(1-self.power)*95
    def resolve(self,reward):
        if self.pending is not None:
            if self.learning: self.memory.reward(self.pending,reward)
            self.pending=None
    def shot_target(self):
        # Aim at a virtual mirrored goal for a bank shot.
        x=[CX-GOAL*.32,CX+GOAL*.32,2*(L+P)-(CX+GOAL*.18),2*(R-P)-(CX-GOAL*.18),CX][self.strategy]
        return V(x+self.aim_noise,B+P)
    def update(self,g,dt):
        self.timer-=dt
        power=self.power
        if self.timer<=0:
            self.timer=.225-.165*power
            p,v=g.puck.pos,g.puck.vel
            self.prediction=None
            if g.serve>0:
                self.mode="READY"; self.target=V(CX,T+94)
            elif v.y < -90 and (p.y < CY+170 or abs(v.y)>380):
                self.mode="INTERCEPT"
                # Learned pace changes defensive depth; faster shots warrant more reaction time.
                pace=self.memory.speed_avg if self.learning else 440
                line=T+132-clamp((pace-300)*.075,0,50)
                if p.y<line+20: line=clamp(p.y-20,T+P+1,CY-M-3)
                x,t=project(p,v,line)
                if math.isfinite(t):
                    contact=V(x,line)
                    self.prediction=contact
                    incoming=normalized(V(v.x,v.y))
                    # Select the impact normal that redirects the incoming puck toward
                    # the desired aim. Bank aims are reflected in a virtual wall.
                    desired=normalized(self.shot_target()-contact)
                    n=normalized(desired-incoming)
                    if n.y<.3:n=normalized(V(n.x,.55))
                    self.target=contact-n*(P+M-1)+V(self.aim_noise*.24,0)
                else:
                    self.target=V(p.x,T+M)
                # On an imminent intercept, advance a little to add impulse.
                if math.isfinite(t) and t<.10 and v.length()<700:
                    self.target.y+=8
            elif p.y<CY-5 and v.length()<550 and p.y>T+P+4:
                if self.mode!="ATTACK": self.choose_strategy()
                self.mode="ATTACK"
                direction=normalized(self.shot_target()-p)
                behind=p-direction*(P+M+10)
                delta=g.ai.pos-p
                if delta.dot(direction)>-7 and (g.ai.pos-behind).length()>29:
                    # Circle around the puck before accelerating into the shot.
                    sign=1 if g.ai.pos.x>=p.x else -1
                    self.target=V(p.x+sign*(M+P+27),behind.y)
                    if not L+M<=self.target.x<=R-M: self.target.x=p.x-sign*(M+P+27)
                elif (g.ai.pos-behind).length()<32 or delta.dot(direction)<-20:
                    self.target=p+direction*66
                else: self.target=behind
            else:
                self.mode="GUARD"
                prior=0
                if self.learning and self.memory.shots:
                    probs=self.memory.shot_lanes
                    prior=(sum(i*n for i,n in enumerate(probs))/sum(probs)-1)*62
                self.target=V(CX+clamp((p.x-CX)*.35+prior,-115,115),T+80)
        g.ai.drive(self.target,425+power*595,dt,"ai")

class Game:
    def __init__(self,memory=None,seed=None):
        self.rng=random.Random(seed); self.memory=memory or Memory()
        self.agent=Agent(self.memory,self.rng)
        self.player=Body(V(CX,B-96)); self.ai=Body(V(CX,T+90)); self.puck=Body(V(CX,CY))
        self.target=V(self.player.pos)
        self.score=[0,0]; self.serve=1.6; self.serve_to=1
        self.elapsed=0.; self.rally=0.; self.longest=0
        self.last_touch=None; self.winner=None; self.events=[]
        self.match_shots=0; self.match_saves=0; self.match_trials=0; self.stall=0.; self.stall_anchor=self.puck.pos.copy(); self.stall_clock=0.
        self.agent.choose_strategy()
    def reset_point(self,conceding):
        self.player=Body(V(CX,B-96)); self.ai=Body(V(CX,T+90)); self.puck=Body(V(CX,CY))
        self.target=self.player.pos.copy(); self.serve=1.65; self.stall_anchor=self.puck.pos.copy(); self.stall_clock=0.
        self.serve_to=conceding; self.last_touch=None; self.rally=0; self.stall=0
        self.agent.reset(); self.agent.choose_strategy()
    def step(self,dt=STEP):
        if self.winner is not None: return
        self.elapsed+=dt
        self.player.drive(self.target,PLAYER_SPEED,dt,"player")
        self.agent.update(self,dt)
        if self.serve>0:
            self.serve-=dt
            if self.serve<=0:
                self.puck.vel=V(self.rng.uniform(-100,100),360 if self.serve_to==0 else -360)
                self.events.append(("serve",self.puck.pos.copy(),1))
            return
        self.rally+=dt
        self.longest=max(self.longest,self.rally)
        p=self.puck
        p.vel*=math.exp(-.20*dt)
        p.vel=limited(p.vel,MAX_PUCK)
        p.pos+=p.vel*dt
        self._walls()
        if self._score_check(): return
        self._hit(self.player,"player")
        self._hit(self.ai,"ai")
        self._walls()
        if self._score_check(): return
        # Nudge an abandoned or pinned puck back into play.
        self.stall_clock+=dt
        if (p.pos-self.stall_anchor).length()>22:
            self.stall_clock=0.; self.stall_anchor=p.pos.copy()
        if p.vel.length()<45:self.stall+=dt
        else:self.stall=0.
        if self.stall>2.5 or self.stall_clock>4:
            direction=normalized(V(CX,CY)-p.pos+V(self.rng.uniform(-40,40),0))
            p.vel=direction*235 if direction else V(90,235)
            self.stall=0.; self.stall_clock=0.; self.stall_anchor=p.pos.copy()
    def _wall_event(self,axis):
        self.events.append(("wall",self.puck.pos.copy(), min(1,abs(axis)/700)))
    def _walls(self):
        p=self.puck
        if p.pos.x<L+P:
            p.pos.x=L+P
            if p.vel.x<0: self._wall_event(p.vel.x); p.vel.x*=-.94
        elif p.pos.x>R-P:
            p.pos.x=R-P
            if p.vel.x>0: self._wall_event(p.vel.x); p.vel.x*=-.94
        # Straight rails on either side of the mouth.
        inside=abs(p.pos.x-CX)<GOAL/2
        if not inside:
            if p.pos.y<T+P:
                p.pos.y=T+P
                if p.vel.y<0: self._wall_event(p.vel.y); p.vel.y*=-.94
            elif p.pos.y>B-P:
                p.pos.y=B-P
                if p.vel.y>0: self._wall_event(p.vel.y); p.vel.y*=-.94
        # Round goal posts prevent puck clipping the mouth corners.
        for y in (T,B):
            for x in (CX-GOAL/2,CX+GOAL/2):
                delta=p.pos-V(x,y)
                if 0<delta.length_squared()<(P+3)**2:
                    n=delta.normalize(); p.pos=V(x,y)+n*(P+3+.01)
                    approach=p.vel.dot(n)
                    if approach<0: self._wall_event(approach); p.vel-=1.94*approach*n
    def _hit(self,body,who):
        p=self.puck; delta=p.pos-body.pos
        if delta.length_squared()>(P+M)**2:return
        n=normalized(delta) if delta.length_squared()>1e-8 else V(0,-1 if who=="player" else 1)
        p.pos=body.pos+n*(P+M+.05)
        rel=(p.vel-body.vel).dot(n)
        if rel>=-9:return
        p.vel-=1.78*rel*n
        p.vel=limited(p.vel,MAX_PUCK)
        if who=="player":
            self.agent.resolve(.12)
            if p.vel.y<-85 and not self.agent.incoming:
                self.match_shots+=1; self.match_trials+=1
                if self.agent.learning:
                    self.memory.observe(p.pos,p.vel); self.memory.intercept_trials+=1
                self.agent.incoming=True
                self.agent.choose_strategy()
        elif who=="ai":
            if self.agent.incoming:
                self.match_saves+=1
                if self.agent.learning:self.memory.intercepts+=1
                self.agent.incoming=False
            if p.vel.y>60 and self.agent.pending is None:
                self.agent.pending=self.agent.strategy
        self.last_touch=who
        self.events.append(("hit_"+who,p.pos.copy(),clamp(-rel/850,.2,1)))
    def _score_check(self):
        p=self.puck
        if not abs(p.pos.x-CX)<GOAL/2:return False
        if p.pos.y<T-P:
            self.point(0);return True
        if p.pos.y>B+P:
            self.point(1);return True
        return False
    def point(self,who):
        self.score[who]+=1
        self.agent.resolve(1 if who==1 else 0)
        self.events.append(("goal_player" if who==0 else "goal_ai",self.puck.pos.copy(),1))
        if self.score[who]>=WIN_SCORE:
            self.winner=who
            if self.agent.learning:
                self.memory.matches+=1
                if who==0:self.memory.player_wins+=1
                else:self.memory.ai_wins+=1
            self.puck.vel=V()
        else: self.reset_point(1-who)
