"""Pygame desktop UI for NEUROSTRIKE."""
from __future__ import annotations
import argparse, array, math, os, random, sys
from pathlib import Path
import pygame as pg
from engine import *

ROOT=Path(getattr(sys,"_MEIPASS",Path(__file__).resolve().parent))
BG=(7,12,24); PANEL=(13,22,37); PANEL2=(17,29,46)
LINE=(35,51,71); WHITE=(230,242,249); MUTED=(136,159,181)
CYAN=(76,235,234); PINK=(255,88,133); GOLD=(252,207,115); DARK=(9,16,30)

def mix(a,b,t):return tuple(int(x+(y-x)*t) for x,y in zip(a,b))
def rr(s,r,c,rad=12,width=0):pg.draw.rect(s,c,pg.Rect(r),width,border_radius=rad)
def pt(v):return round(v[0]),round(v[1])
def line(s,c,a,b,w=1):pg.draw.line(s,c,pt(a),pt(b),w)

class Audio:
    def __init__(self):
        self.on=True; self.sounds={}
        try:
            if not pg.mixer.get_init():pg.mixer.init(44100,-16,2,512)
            f,_,ch=pg.mixer.get_init()
            for key,hz,length,volume in (("hit",180,.075,.33),("wall",290,.045,.15),("serve",560,.13,.20),("goal_player",740,.26,.32),("goal_ai",330,.3,.28),("click",420,.06,.15)):
                data=array.array("h")
                for i in range(int(f*length)):
                    t=i/f
                    env=(1-t/length)**2 * min(1,t/.004)
                    tone=.7*math.sin(2*math.pi*(hz*t+hz*1.6*t*t))+.3*math.sin(2*math.pi*hz*2.02*t)
                    val=int(tone*env*volume*32760)
                    data.extend([val]*ch)
                self.sounds[key]=pg.mixer.Sound(buffer=data.tobytes())
        except pg.error: self.on=False
    def play(self,k):
        if self.on and k in self.sounds:self.sounds[k].play()

class App:
    def __init__(self,memory_path=None,headless=False):
        pg.mixer.pre_init(44100,-16,2,512); pg.init()
        self.window=pg.display.set_mode(self.initial_size(),pg.RESIZABLE)
        pg.display.set_caption("NEUROSTRIKE // Adaptive Air Hockey")
        icon=pg.Surface((64,64),pg.SRCALPHA); pg.draw.circle(icon,CYAN,(32,32),26,4);pg.draw.circle(icon,PINK,(32,32),12); pg.display.set_icon(icon)
        self.s=pg.Surface((W,H)); self.overlay=pg.Surface((W,H),pg.SRCALPHA)
        self.fonts={}; self.clock=pg.time.Clock(); self.audio=Audio()
        self.path=Path(memory_path) if memory_path else profile_file()
        self.memory=Memory.load(self.path)
        self.g=Game(self.memory); self.state="MENU"; self.learning=True; self.show_prediction=True
        self.fullscreen=False; self.buttons=[]; self.mouse=V(); self.scale=1; self.offset=V()
        self.trail=[]; self.particles=[]; self.acc=0.; self.flash=0.; self.banner=""; self.banner_color=CYAN
        self.bg=self.background(); self.rink=self.board()
        self.saving=True; self.running=True; self.confirm_reset=False
        self.now=0.; self.last_trail=0.; self.last_autosave=0.; self.headless=headless
    @staticmethod
    def initial_size():
        try:
            w,h=pg.display.get_desktop_sizes()[0]
            k=min(1,max(.5,(w-60)/W),max(.5,(h-90)/H))
            return round(W*k),round(H*k)
        except (pg.error,IndexError):return W,H
    def font(self,size,kind="regular"):
        k=(size,kind)
        if k not in self.fonts:self.fonts[k]=pg.font.Font(str(ROOT/"assets"/(kind+".ttf")),size)
        return self.fonts[k]
    def txt(self,val,x,y,size=16,color=WHITE,kind="regular",anchor="topleft"):
        surf=self.font(size,kind).render(str(val),True,color)
        r=surf.get_rect();setattr(r,anchor,(int(x),int(y))); self.s.blit(surf,r)
        return r
    def background(self):
        s=pg.Surface((W,H))
        for y in range(H):
            for x in range(0,W,16):
                gl=max(0,1-math.hypot((x-CX)/760,(y-CY)/660))
                pg.draw.rect(s,mix(BG,(19,34,52),gl*.62),(x,y,16,1))
        for x in range(24,W,28):
            for y in range(24,H,28):s.set_at((x,y), (26,39,55))
        return s
    def board(self):
        s=pg.Surface((R-L+60,B-T+64),pg.SRCALPHA)
        x=30;y=32;w=R-L;h=B-T
        # Layered cabinet and an internally clipped grid.
        for i in range(23,0,-1):
            rr(s,(x-i,y-i,w+2*i,h+2*i),(7,16,27,max(12,70-i*2)),22+i)
        rr(s,(x-10,y-10,w+20,h+20),(28,43,63),22)
        rr(s,(x-7,y-7,w+14,h+14),(8,15,28),20)
        rr(s,(x,y,w,h),(11,23,37),12)
        for yy in range(y+3,y+h-3):
            half=abs((yy-y-h/2)/(h/2))
            c=mix((12,27,41),(17,26,43),half)
            pg.draw.line(s,c,(x+4,yy),(x+w-4,yy))
        for xx in range(x+24,x+w,24):line(s,(21,40,54),(xx,y+4),(xx,y+h-4))
        for yy in range(y+24,y+h,24):line(s,(21,40,54),(x+4,yy),(x+w-4,yy))
        mid=y+h/2
        line(s,(59,84,99),(x+2,mid),(x+w-2,mid),2)
        pg.draw.circle(s,(51,83,96),pt((x+w/2,mid)),66,2)
        pg.draw.circle(s,(48,71,89),pt((x+w/2,mid)),8,2)
        for end,color in ((y,PINK),(y+h,CYAN)):
            # semicircular penalty arcs
            arc=pg.Rect(x+w/2-120,end-120,240,240)
            pg.draw.arc(s,mix(color,(14,27,39),.65),arc,math.pi if end==y else 0,2*math.pi if end==y else math.pi,2)
            g1=x+w/2-GOAL/2;g2=x+w/2+GOAL/2
            for a,b in ((x,g1),(g2,x+w)):line(s,mix(color,LINE,.35),(a,end),(b,end),5)
            rr(s,(g1,end-11,GOAL,22),(6,12,24),6)
            line(s,mix(color,LINE,.2),(g1+3,end-10),(g2-3,end-10),2)
            line(s,mix(color,LINE,.2),(g1+3,end+10),(g2-3,end+10),2)
            for xx in range(int(g1+12),int(g2-6),11):line(s,mix(color,DARK,.67),(xx,end-6),(xx,end+6))
            for post in (g1,g2):pg.draw.circle(s,color,pt((post,end)),4)
        for xx in (x,x+w):
            line(s,(58,86,109),(xx,y+7),(xx,y+h-7),4)
            line(s,(97,119,139),(xx,y+40),(xx,y+110),2)
            line(s,(97,119,139),(xx,y+h-110),(xx,y+h-40),2)
        return s
    def button(self,label,r,action,primary=False,disabled=False):
        r=pg.Rect(r); hover=r.collidepoint(self.mouse) and not disabled
        color=CYAN if primary else (30,48,66) if hover else PANEL2
        if primary and hover:color=(151,255,248)
        if disabled:color=LINE
        rr(self.s,r,color,9);rr(self.s,r,mix(CYAN,LINE,.55) if hover and not primary else color,9,1)
        self.txt(label,r.centerx,r.centery,15,DARK if primary else MUTED if disabled else WHITE,"bold","center")
        if not disabled:self.buttons.append((r,action))
    def panel(self,r):
        rr(self.s,r,PANEL,15);rr(self.s,r,LINE,15,1)
    def bar(self,x,y,w,ratio,color):
        rr(self.s,(x,y,w,6),LINE,3)
        if ratio>0:rr(self.s,(x,y,max(4,int(w*clamp(ratio,0,1))),6),color,3)
    def top(self):
        s=self.s
        # Branded icon + wordmark
        pg.draw.circle(s,CYAN,(52,47),16,2)
        pg.draw.circle(s,WHITE,(52,47),5)
        line(s,PINK,(39,59),(65,35),3)
        self.txt("NEUROSTRIKE",78,30,28,WHITE,"bold")
        self.txt("ADAPTIVE AIR HOCKEY",80,63,11,MUTED,"mono")
        rr(s,(492,29,296,37),(14,28,43),19);rr(s,(492,29,296,37),LINE,19,1)
        pg.draw.circle(s,CYAN if self.learning else GOLD,(510,47),4)
        self.txt("ADAPTIVE AGENT" if self.learning else "FIXED-SKILL PRACTICE",640,47,13,CYAN if self.learning else GOLD,"mono","center")
        self.button("SOUND "+("ON" if self.audio.on else "OFF"),(942,31,106,34),self.toggle_sound)
        self.button("FULLSCREEN",(1057,31,126,34),self.toggle_full)
        self.button("II" if self.state=="PLAY" else "MENU",(1193,31,52,34),self.pause if self.state=="PLAY" else self.open_menu)
        line(s,LINE,(35,86),(1245,86))
    def left_hud(self):
        self.panel((35,111,325,243))
        self.txt("MATCH SCORE",55,130,13,MUTED,"mono")
        self.txt("FIRST TO 7",340,130,12,MUTED,"mono","topright")
        # paired score blocks
        rr(self.s,(54,160,137,120),(13,41,49),10);rr(self.s,(204,160,137,120),(42,27,44),10)
        self.txt("YOU",67,172,13,CYAN,"bold");self.txt("NOVA / AI",217,172,13,PINK,"bold")
        self.txt(self.g.score[0],122,230,57,WHITE,"bold","center");self.txt(self.g.score[1],272,230,57,WHITE,"bold","center")
        for i in range(WIN_SCORE):
            rr(self.s,(56+i*19,293,14,5),CYAN if i<self.g.score[0] else LINE,2)
            rr(self.s,(206+i*19,293,14,5),PINK if i<self.g.score[1] else LINE,2)
        self.txt("TIME",55,320,12,MUTED,"mono");self.txt(f"{int(self.g.elapsed)//60:02}:{int(self.g.elapsed)%60:02}",340,320,15,WHITE,"mono","topright")
        self.panel((35,369,325,170))
        self.txt("LIVE TELEMETRY",55,388,13,MUTED,"mono")
        self.txt("Puck speed",55,421,14)
        self.txt(f"{self.g.puck.vel.length():.0f} px/s",340,419,15,CYAN,"mono","topright")
        self.bar(55,447,285,self.g.puck.vel.length()/MAX_PUCK,CYAN)
        self.txt("Current rally",55,466,14);self.txt(f"{self.g.rally:.1f}s",340,465,15,WHITE,"mono","topright")
        self.txt("Longest rally",55,499,14);self.txt(f"{self.g.longest:.1f}s",340,498,15,WHITE,"mono","topright")
        self.panel((35,554,325,190))
        self.txt("CONTROLS",55,573,13,MUTED,"mono")
        for i,(key,desc) in enumerate((("MOUSE","Move your striker"),("ESC","Pause / resume"),("TAB","Show / hide prediction"),("F11","Fullscreen"))):
            y=601+i*32
            rr(self.s,(55,y,76,23),PANEL2,5)
            self.txt(key,93,y+11,11,WHITE,"mono","center")
            self.txt(desc,144,y+3,13,MUTED)
    def right_hud(self):
        m=self.memory; a=self.g.agent
        self.panel((920,111,325,226))
        self.txt("AGENT / NOVA",940,130,13,MUTED,"mono")
        pg.draw.circle(self.s,PINK,(1224,138),4)
        self.txt(a.mode if self.state=="PLAY" else "STANDBY",940,157,29,PINK,"bold")
        self.txt("ADAPTIVE INTENSITY",940,201,12,MUTED,"mono");self.txt(f"{a.power*100:.0f}%",1225,197,20,WHITE,"bold","topright")
        self.bar(940,226,285,a.power,PINK)
        self.txt("Current shot strategy",940,251,13,MUTED)
        self.txt(STRATEGIES[a.strategy],940,274,16,WHITE,"mono")
        self.txt("Trajectory prediction • "+("ON" if self.show_prediction else "OFF"),940,307,12,MUTED)
        self.panel((920,352,325,234))
        self.txt("LEARNING PROFILE",940,371,13,MUTED,"mono")
        self.txt("Observed shots",940,401,14);self.txt(str(m.shots),1225,398,20,WHITE,"bold","topright")
        self.txt("Your shot distribution",940,436,14,MUTED)
        observed=[max(0,n-1) for n in m.shot_lanes]
        count=sum(observed) or 1
        for i,l in enumerate(LANES):
            y=466+i*30
            self.txt(l,940,y-4,11,MUTED,"mono")
            self.bar(1015,y+3,158,observed[i]/count,CYAN)
            self.txt(f"{observed[i]/count*100:.0f}%",1225,y-4,12,WHITE,"mono","topright")
        self.txt("Memory: "+("ACTIVE" if self.learning else "FROZEN"),940,562,12,CYAN if self.learning else GOLD,"mono")
        self.panel((920,601,325,143))
        self.txt("AGENT RECORD",940,620,13,MUTED,"mono")
        self.txt("Matches",940,650,13,MUTED);self.txt(m.matches,1225,648,16,WHITE,"mono","topright")
        self.txt("AI wins",940,676,13,MUTED);self.txt(m.ai_wins,1225,674,16,WHITE,"mono","topright")
        self.txt("Interception rate",940,702,13,MUTED)
        rate=f"{m.intercepts/m.intercept_trials:.0%}" if m.intercept_trials else "—"
        self.txt(rate,1225,700,16,WHITE,"mono","topright")
    def glow(self,pos,color,r,alpha=80):
        for i in range(6,0,-1):
            pg.draw.circle(self.overlay,(*color,int(alpha*(7-i)/26)),pt(pos),r+i*5)
    def mallet(self,body,color):
        p=pt(body.pos)
        pg.draw.circle(self.s,(4,10,20),(p[0]+2,p[1]+5),M+2)
        pg.draw.circle(self.s,mix(color,DARK,.53),p,M+2)
        pg.draw.circle(self.s,color,p,M,3)
        pg.draw.circle(self.s,mix(color,DARK,.72),p,M-4)
        pg.draw.circle(self.s,mix(color,WHITE,.25),p,M-8,2)
        pg.draw.circle(self.s,DARK,p,12)
        pg.draw.circle(self.s,mix(color,WHITE,.28),p,8,2)
        pg.draw.circle(self.s,color,p,3)
        for sign in (-1,1):
            line(self.s,color,(p[0]-5,p[1]+sign*(M-2)),(p[0]+5,p[1]+sign*(M-2)),2)
    def arena(self):
        self.s.blit(self.rink,(L-30,T-32))
        self.txt("NOVA",CX,T+20,10,mix(PINK,DARK,.27),"mono","center")
        self.txt("PLAYER",CX,B-20,10,mix(CYAN,DARK,.27),"mono","center")
        self.overlay.fill((0,0,0,0))
        for i,p in enumerate(self.trail):
            t=(i+1)/max(1,len(self.trail))
            pg.draw.circle(self.overlay,(*CYAN,int(78*t)),pt(p),max(2,int(P*t*.8)))
        for p,v,life,c in self.particles:
            pg.draw.circle(self.overlay,(*c,int(clamp(life/.42,0,1)*220)),pt(p),max(1,int(4*life/.42)))
        self.glow(self.g.ai.pos,PINK,M,65);self.glow(self.g.player.pos,CYAN,M,65);self.glow(self.g.puck.pos,WHITE,P,72)
        self.s.blit(self.overlay,(0,0))
        if self.show_prediction and self.state=="PLAY" and self.g.agent.prediction is not None:
            q=self.g.agent.prediction
            x,y=pt(q)
            pg.draw.circle(self.s,mix(PINK,DARK,.37),(x,y),14,1)
            line(self.s,PINK,(x-19,y),(x-9,y));line(self.s,PINK,(x+9,y),(x+19,y))
            line(self.s,PINK,(x,y-19),(x,y-9));line(self.s,PINK,(x,y+9),(x,y+19))
        self.mallet(self.g.ai,PINK);self.mallet(self.g.player,CYAN)
        p=pt(self.g.puck.pos)
        pg.draw.circle(self.s,DARK,(p[0]+2,p[1]+4),P+2)
        pg.draw.circle(self.s,(213,247,250),p,P)
        pg.draw.circle(self.s,(90,157,169),p,P-4,2)
        pg.draw.circle(self.s,WHITE,p,4)
        if self.state=="PLAY" and self.g.serve>0:
            rr(self.s,(CX-105,CY-68,210,39),(8,19,30),10)
            self.txt(self.banner or "GET READY",CX,CY-49,19,self.banner_color,"bold","center")
            rr(self.s,(CX-27,CY+23,54,34),DARK,9)
            self.txt(max(1,math.ceil(self.g.serve)),CX,CY+40,20,WHITE,"mono","center")
        if self.state=="PLAY" and self.flash>0:
            rr(self.s,(L-4,T-4,R-L+8,B-T+8),mix(self.banner_color,LINE,1-min(1,self.flash)),15,3)
    def dim(self):
        self.overlay.fill((2,6,15,203)); self.s.blit(self.overlay,(0,0))
        self.buttons=[]
    def modal(self):
        self.dim()
        if self.state=="MENU":
            self.panel((188,156,904,482))
            line(self.s,LINE,(650,187),(650,607))
            self.txt("NEURO",226,196,54,WHITE,"bold")
            self.txt("STRIKE",226,251,54,CYAN,"bold")
            self.txt("ADAPTIVE AIR HOCKEY",229,320,15,MUTED,"mono")
            self.txt("Outplay an opponent that learns",229,359,18)
            self.txt("from every match.",229,385,18)
            self.button("START ADAPTIVE MATCH",(228,438,382,51),lambda:self.start(True),True)
            self.button("FIXED-SKILL PRACTICE",(228,502,382,46),lambda:self.start(False))
            self.txt("ENTER to start   •   Mouse to play",229,575,13,MUTED,"mono")
            self.txt("YOUR AI OPPONENT",683,199,12,PINK,"mono")
            self.txt("NOVA",681,220,35,WHITE,"bold")
            self.txt("Reads trajectories. Learns your",683,273,15,MUTED)
            self.txt("shot lanes. Adapts its tactics.",683,297,15,MUTED)
            # original portrait: abstract agent target symbol
            c=(867,383)
            for r,col in ((64,LINE),(53,(72,47,69)),(39,(105,40,71)),(27,PINK)):
                pg.draw.circle(self.s,col,c,r,2)
            pg.draw.circle(self.s,PINK,c,8);pg.draw.circle(self.s,WHITE,c,3)
            for v in [(0,-1),(0,1),(-1,0),(1,0)]:line(self.s,PINK,(c[0]+v[0]*53,c[1]+v[1]*53),(c[0]+v[0]*70,c[1]+v[1]*70),2)
            self.txt(f"{self.memory.matches} MATCHES   /   {self.memory.shots} SHOTS LEARNED",683,469,12,MUTED,"mono")
            self.button("VIEW LEARNING DATA",(683,501,375,46),lambda:self.set_state("DATA"))
            self.button("RESET AI MEMORY",(683,560,375,39),lambda:self.set_state("RESET"))
        elif self.state=="PAUSE":
            self.panel((414,260,452,288))
            self.txt("MATCH PAUSED",640,289,28,WHITE,"bold","midtop")
            self.txt(f"{self.g.score[0]}  :  {self.g.score[1]}",640,342,32,CYAN,"mono","midtop")
            self.button("RESUME",(451,402,378,46),self.resume,True)
            self.button("RETURN TO MENU",(451,462,378,46),self.open_menu)
            self.txt("Esc to resume",640,529,12,MUTED,"mono","center")
        elif self.state=="RESULT":
            self.panel((394,194,492,421))
            win=self.g.winner==0
            self.txt("MATCH COMPLETE",640,218,13,MUTED,"mono","midtop")
            self.txt("VICTORY" if win else "NOVA WINS",640,252,42,CYAN if win else PINK,"bold","midtop")
            self.txt(f"{self.g.score[0]}  :  {self.g.score[1]}",640,312,45,WHITE,"bold","midtop")
            self.txt(f"{self.g.match_shots} shots observed  /  {self.g.match_saves} intercepted",640,387,14,MUTED,"regular","center")
            status=("AI MEMORY SAVED" if self.saving else "MEMORY SAVE FAILED") if self.learning else "PRACTICE • MEMORY UNCHANGED"
            self.txt(status,640,419,13,CYAN if self.saving else GOLD,"mono","center")
            self.button("PLAY AGAIN",(432,455,416,48),lambda:self.start(self.learning),True)
            self.button("VIEW LEARNING DATA",(432,516,201,44),lambda:self.set_state("DATA"))
            self.button("MAIN MENU",(644,516,204,44),self.open_menu)
            self.txt("Enter to rematch",640,588,12,MUTED,"mono","center")
        elif self.state=="RESET":
            self.panel((392,277,496,252))
            self.txt("Reset NOVA's memory?",640,311,25,WHITE,"bold","midtop")
            self.txt("All learned shots, rewards and match",640,371,15,MUTED,"regular","center")
            self.txt("history will be cleared.",640,396,15,MUTED,"regular","center")
            self.button("CANCEL",(420,448,208,46),self.open_menu)
            self.button("RESET MEMORY",(641,448,218,46),self.reset_memory,True)
        elif self.state=="DATA":
            self.panel((240,118,800,608))
            self.txt("LEARNING DATA",274,145,29,WHITE,"bold")
            self.txt("Persistent online agent • UCB1 shot selection",275,186,14,MUTED)
            self.button("BACK",(914,145,90,38),self.open_menu)
            m=self.memory
            for i,(label,val) in enumerate((("MATCHES",m.matches),("SHOTS",m.shots),("AGENT WINS",m.ai_wins))):
                x=275+i*248
                rr(self.s,(x,224,232,76),PANEL2,9)
                self.txt(label,x+13,235,11,MUTED,"mono");self.txt(val,x+13,254,26,WHITE,"bold")
            self.txt("SHOT STRATEGIES",275,326,13,MUTED,"mono")
            self.txt("ATTEMPTS",844,326,12,MUTED,"mono","topright");self.txt("AVG. REWARD",1004,326,12,MUTED,"mono","topright")
            for i,label in enumerate(STRATEGIES):
                y=356+i*40
                self.txt(label,277,y,13,WHITE,"mono")
                n=m.counts[i]; r=m.rewards[i]/n if n else 0
                self.bar(475,y+5,260,r,PINK)
                self.txt(n,844,y,13,WHITE,"mono","topright")
                self.txt(f"{r:.2f}" if n else "—",1004,y,13,WHITE,"mono","topright")
            line(self.s,LINE,(275,564),(1005,564))
            self.txt("Reward: 1.00 for a goal, 0.12 for a returned shot, 0 for a conceded goal.",275,583,13,MUTED)
            self.txt("NOVA explores untried strategies, then balances reward with exploration.",275,608,13,MUTED)
            self.txt(f"Your average shot speed: {m.speed_avg:.0f} px/s" if m.shots else "Play an adaptive match to begin collecting data.",275,640,15,CYAN)
            self.txt("Data stays on this computer.",275,680,12,MUTED,"mono")
    def set_state(self,v):self.state=v
    def start(self,learning=True):
        self.learning=learning;self.g=Game(self.memory);self.g.agent.learning=learning;self.g.agent.choose_strategy()
        self.state="PLAY";self.acc=0;self.banner="GET READY";self.banner_color=CYAN;self.trail.clear();self.particles.clear();self.flash=0
    def save(self):
        self.saving=self.memory.save(self.path)
    def open_menu(self):
        self.save();self.state="MENU"
    def resume(self):self.state="PLAY";self.acc=0
    def pause(self):self.state="PAUSE";self.save()
    def reset_memory(self):
        # Replace the game object so no old reference survives the reset.
        self.memory=Memory();self.g=Game(self.memory);self.save();self.state="MENU"
    def toggle_sound(self):self.audio.on=not self.audio.on
    def toggle_full(self):
        self.fullscreen=not self.fullscreen
        self.window=pg.display.set_mode((0,0),pg.FULLSCREEN) if self.fullscreen else pg.display.set_mode(self.initial_size(),pg.RESIZABLE)
    def viewport(self):
        w,h=self.window.get_size()
        self.scale=min(w/W,h/H)
        self.offset=V((w-W*self.scale)/2,(h-H*self.scale)/2)
        self.mouse=(V(pg.mouse.get_pos())-self.offset)/self.scale
    def event(self,e):
        if e.type==pg.QUIT:self.running=False
        elif e.type==pg.KEYDOWN:
            if e.key==pg.K_F11:self.toggle_full()
            elif e.key==pg.K_TAB:self.show_prediction=not self.show_prediction
            elif e.key==pg.K_ESCAPE:
                if self.state=="PLAY":self.pause()
                elif self.state=="PAUSE":self.resume()
                elif self.state=="MENU":self.running=False
                else:self.open_menu()
            elif e.key==pg.K_RETURN:
                if self.state=="MENU":self.start(True)
                elif self.state=="PAUSE":self.resume()
                elif self.state=="RESULT":self.start(self.learning)
        elif e.type==pg.MOUSEBUTTONDOWN and e.button==1:
            pos=(V(e.pos)-self.offset)/self.scale
            for rect,fn in reversed(self.buttons):
                if rect.collidepoint(pos):
                    self.audio.play("click");fn();break
        elif e.type==getattr(pg,"WINDOWFOCUSLOST",-999) and self.state=="PLAY" and not self.headless:self.pause()
    def update(self,dt):
        self.now+=dt
        if self.state=="PLAY":
            if L<=self.mouse.x<=R and T<=self.mouse.y<=B+12:
                self.g.target=V(self.mouse)
            self.acc=min(self.acc+dt,.08)
            while self.acc>=STEP:
                self.g.step();self.acc-=STEP
                if self.g.winner is not None:break
            for kind,p,strength in self.g.events:
                if kind!="wall" or strength>.2:
                    self.audio.play("hit" if kind.startswith("hit") else kind)
                if kind.startswith("goal"):
                    you=kind=="goal_player"; self.banner="GOAL!" if you else "NOVA SCORES";self.banner_color=CYAN if you else PINK
                    self.flash=1;self.trail.clear();self.save()
                elif kind=="serve":self.banner=""
                if kind.startswith(("hit","goal")) or kind=="wall":
                    color=PINK if "ai" in kind else CYAN if "player" in kind else WHITE
                    for i in range(22 if kind.startswith("goal") else int(4+strength*10)):
                        v=V(1,0).rotate(random.uniform(0,360))*random.uniform(35,260)
                        self.particles.append([p.copy(),v,random.uniform(.16,.42),color])
            self.g.events.clear()
            if self.g.winner is not None:self.state="RESULT";self.save()
            if self.g.serve<=0 and self.now-self.last_trail>.024:
                self.last_trail=self.now;self.trail.append(self.g.puck.pos.copy());self.trail=self.trail[-14:]
            if self.now-self.last_autosave>15 and self.learning:
                self.last_autosave=self.now;self.save()
        self.flash=max(0,self.flash-dt*1.6)
        self.particles=[[p+v*dt,v*.97,life-dt,c] for p,v,life,c in self.particles if life-dt>0]
    def render(self):
        self.s.blit(self.bg,(0,0));self.buttons=[]
        self.top();self.left_hud();self.arena();self.right_hud()
        self.txt("LOCAL AI ENGINE   /   NO NETWORK REQUIRED",35,765,11,MUTED,"mono")
        self.txt("FIXED 240 HZ PHYSICS  •  V1.0",1245,765,11,MUTED,"mono","topright")
        if self.state!="PLAY":self.modal()
        self.window.fill(BG)
        size=(round(W*self.scale),round(H*self.scale))
        if size==(W,H):self.window.blit(self.s,pt(self.offset))
        else:self.window.blit(pg.transform.smoothscale(self.s,size),pt(self.offset))
        pg.display.flip()
        pg.mouse.set_visible(not(self.state=="PLAY" and L<=self.mouse.x<=R and CY<=self.mouse.y<=B))
    def run(self,frames=0,screenshot=None):
        n=0
        while self.running:
            dt=min(.05,self.clock.tick(120)/1000)
            self.viewport()
            for e in pg.event.get():self.event(e)
            self.update(dt);self.render()
            n+=1
            if frames and n>=frames:break
        if screenshot:pg.image.save(self.s,screenshot)
        if not self.headless:self.save()
        pg.quit()
if __name__=="__main__":
    parser=argparse.ArgumentParser(description="NEUROSTRIKE — adaptive air hockey")
    parser.add_argument("--screenshot",help="Render a screenshot and exit (testing)")
    parser.add_argument("--screen",choices=["menu","play","data"],default="menu")
    parser.add_argument("--frames",type=int,default=0)
    args=parser.parse_args()
    app=App(headless=bool(args.screenshot))
    if args.screen=="play":app.start()
    elif args.screen=="data":app.state="DATA"
    app.run(args.frames or (1 if args.screenshot else 0),args.screenshot)
