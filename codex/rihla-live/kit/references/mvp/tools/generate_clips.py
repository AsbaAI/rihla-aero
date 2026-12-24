"""Génère trois scènes de test animées originales, en 960 × 540, sans données réelles.

Dépendances de fabrication facultatives : Pillow et FFmpeg avec libx264. Installer
les polices DejaVu Sans et DejaVu Sans Bold (ou indiquer le dossier avec
RIHLA_FONTS). Aucun accès réseau. Les vidéos distribuées sont déjà encodées.
Utilisation : python tools/generate_clips.py [--images dossier]
"""
from math import cos,sin,pi,sqrt
from pathlib import Path
from functools import lru_cache
import argparse,os,subprocess
from PIL import Image,ImageDraw,ImageFont,ImageColor

S=2
W,H,FPS=960,540,24
ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/'fixtures'
FONTS=Path(os.getenv('RIHLA_FONTS','/usr/share/fonts/truetype/dejavu'))
def xy(x,y):return round(x*S),round(y*S)
def box(x,y,r,b):return xy(x,y)+xy(r,b)
def blend(a,b,x):
    return tuple(round(c*(1-x)+d*x) for c,d in zip(ImageColor.getrgb(a) if isinstance(a,str) else a,ImageColor.getrgb(b)))
def mix(a,b,x):return a*(1-x)+b*x
def ease(x):
    x=min(1,max(0,x))
    return x*x*(3-2*x)
def gradient(i,y0,y1,a,b):
    d=ImageDraw.Draw(i)
    for y in range(y0*S,y1*S):
        d.line((0,y,i.width,y),fill=blend(a,b,(y-y0*S)/((y1-y0)*S)))
@lru_cache(maxsize=80)
def font(n,b):
    name='DejaVuSans'+('-Bold' if b else '')+'.ttf'
    path=FONTS/name
    return ImageFont.truetype(str(path) if path.exists() else name, round(n*S))
def poly(d,pts,c):d.polygon([xy(*p) for p in pts],c)
def ell(d,x,y,w,h,c):d.ellipse(box(x-w,y-h,x+w,y+h),c)
def rr(d,x,y,a,b,r,c):d.rounded_rectangle(box(x,y,a,b),round(r*S),c)
def line(d,pts,c,w=1):d.line([xy(*p) for p in pts],c,max(1,round(w*S)),joint='curve')
def label(d,x,y,t,n,c,b=True,anchor='lm'):
    d.text(xy(x,y),t,font=font(n,b),fill=c,anchor=anchor)
def plane(d,x,y,s,c):
    poly(d,[(x+u*s,y+v*s) for u,v in [(-1,-11),(-12,-7),(-12,-4),(-1,-6),(-1,3),(-6,6),(-6,9),(0,8),(6,9),(6,6),(1,3),(1,-6),(12,-4),(12,-7),(1,-11),(1,-17),(0,-19),(-1,-17)]],c)
@lru_cache
def ticket():
    i=Image.new('RGBA',xy(560,275))
    d=ImageDraw.Draw(i)
    rr(d,0,0,559,274,15,'#FFFEFD')
    rr(d,0,0,559,48,15,'#006C69')
    rr(d,0,30,559,52,0,'#006C69')
    plane(d,34,30,1.04,'#DAFACC')
    label(d,60,26,'CARTE D’EMBARQUEMENT',17,'#F6FFFF')
    label(d,530,26,'SPÉCIMEN',14,'#C7FCA4',True,'rm')
    navy='#102E37'
    label(d,29,82,'CMN',35,navy)
    label(d,170,82,'CDG',35,navy)
    label(d,133,82,'→',26,'#00928A')
    label(d,30,113,'Casablanca',12,navy,False)
    label(d,171,113,'Paris',12,navy,False)
    rr(d,350,66,385,87,5,'#E6F6F1')
    label(d,355,77,'VOL',10,'#007161')
    label(d,399,91,'RX102',34,navy)
    for x in range(20,540,12):
        line(d,[(x,134),(x+6,134)],'#ABD0CB',1)
    rr(d,12,142,548,241,0,'#FFFFFF')
    # Code 39 avec début, fin et intervalles étroits. Trois pixels par unité.
    bars={'*':'bSbsBsBsb','R':'BsbsbsBSb','X':'bSbsBsbsB','1':'BsbSbsbsB',
          '0':'bsbSBsBsb','2':'bsBSbsbsB'}
    pattern='s'.join(bars[ch] for ch in '*RX102*')
    x=113*S
    for bit in pattern:
        w=(9 if bit.isupper() else 3)*S
        if bit.lower()=='b':d.rectangle((x,155*S,x+w-1,223*S-1),'#000000')
        x+=w
    assert x==446*S
    label(d,280,249,'R  X  1  0  2',13,navy,True,'mm')
    return i

def decor():
    i=Image.new('RGB',xy(W,H));d=ImageDraw.Draw(i)
    gradient(i,0,275,'#66A5D0','#FFE7BE')
    for x,y,w in [(164,160,200),(701,147,140),(405,180,150),(856,202,120)]:
        poly(d,[(x-w*.5,y),(x-w*.3,y-3),(x+w*.15,y-4),(x+w*.5,y)],'#FCEFD7')
        for dx,dy,sz in [(0,-6,.12),(.11,-2,.08),(-.11,-2,.08)]:
            ell(d,x+w*dx,y+dy,w*sz,w*sz*.39,'#FCEFD7')
    # Pistes et silhouette de l'aérogare opposée
    rr(d,0,270,W,390,0,'#CED7D0')
    for n in range(16):
        x=n*65
        rr(d,x,250-10*cos(n*2),x+57,270,0,'#99B4B8')
        rr(d,x+3,257-7*cos(n*2),x+54,261-7*cos(n*2),0,'#C2D5CE')
    rr(d,375,212,385,272,1,'#89A4AE')
    poly(d,[(375,231),(385,231),(395,209),(365,209)],'#7997A1')
    rr(d,363,206,396,210,2,'#628493')
    rr(d,377,186,379,206,1,'#64818B')
    line(d,[(0,277),(960,277)],'#F7F4DE',3)
    # Avion au large
    for cx,cy,sc in [(199,255,.52),(723,247,1)]:
        def pt(a,b):return cx+a*sc,cy+b*sc
        def P(p,c):poly(d,[pt(*u) for u in p],c)
        def E(x,y,a,b,c):ell(d,*pt(x,y),a*sc,b*sc,c)
        for xp in (-76,26):
            line(d,[pt(xp,11),pt(xp,24)],'#364F5B',3*sc)
            E(xp,25,4,4,'#284854')
        P([(43,-7),(90,-27),(99,-27),(73,-6)],'#AFBAB7')
        P([(62,0),(101,-57),(116,-57),(102,-3)],'#A84944')
        P([(82,-13),(100,-43),(86,-24)],'#FAE0BC')
        E(-72,0,33,15,'#FFFDF1')
        P([(-79,-15),(60,-15),(121,-5),(95,5),(47,15),(-78,15)],'#FFFDF1')
        P([(-103,5),(-62,9),(33,9),(106,0),(45,15),(-79,15),(-96,11)],'#CEDBD6')
        P([(-98,-5),(-91,-11),(-77,-11),(-81,-6)],'#365C6B')
        for n in range(23):E(-58+n*5.3,-4,1.4,1.7,'#627680')
        P([(-17,3),(77,3),(139,24),(116,23),(17,10)],'#97AEB7')
        P([(-17,3),(47,0),(139,21),(117,21)],'#E6EBE5')
        E(16,14,18,10,'#ADBFBF')
        E(5,14,8,10,'#406070')
        E(5,14,6,7,'#23465A')
    # Mur rideau, menuiseries et zellige ajouré
    for x in range(0,961,120):
        rr(d,x-5,52,x+5,356,0,'#456878')
        rr(d,x-4,52,x-2,356,0,'#7198A2')
        rr(d,x+5,52,x+7,356,0,'#F4D8B1')
    for y in (136,294,343):
        rr(d,0,y,W,y+5,0,'#4E7784')
        rr(d,0,y+5,W,y+7,0,'#EDD3B4')
    for x in range(0,960,120):
        for j in range(3):
            a=x+20+j*40
            pts=[(a+cos(k*pi/8)*(18 if k%2==0 else 10),320+sin(k*pi/8)*(18 if k%2==0 else 10)) for k in range(17)]
            line(d,pts,'#6F8F8F',1.3)
    # Dallage et lumière traversante
    gradient(i,350,540,'#E9DFD0','#C1CCCE')
    for j in range(-9,9):
        line(d,[(480+j*65,350),(480+j*190,540)],'#A9B9BF',.7)
    for y in (364,382,409,452,517):
        line(d,[(0,y),(960,y)],'#ABB8B9',.72)
    light=Image.new('RGBA',i.size);d2=ImageDraw.Draw(light)
    for x in range(0,960,120):
        for j in range(2):
            st=j*.48;end=st+.43
            def P(a,b):return 480+(x+a-480)*(1+b*.63)-210*b,350+183*b
            poly(d2,[P(4,st),P(114,st),P(114,end),P(4,end)],(255,242,202,101))
    i.paste(light,(0,0),light)
    # Plafond à lames suspendues
    rr(d,0,0,W,68,0,'#9C603B')
    for x in range(-510,1470,53):
        a=480+(x-480)*.65
        poly(d,[(x,0),(x+44,0),(a+28,68),(a,68)],'#BC8459')
        poly(d,[(x,0),(x+11,0),(a+7,68),(a,68)],'#E2B784')
    for y in (32,58):
        line(d,[(0,y),(960,y)],'#7D583F',5)
        line(d,[(0,y-2),(960,y-2)],'#FDE8A6',1.5)
    for x in range(55,960,133):
        rr(d,x,14,x+68,18,2,'#FFECC6')
        rr(d,x+14,42,x+68,45,2,'#FFFFDE')
    for x,w in [(0,480),(480,480)]:
        for a in (-1,1):
            p=x+(w if a<0 else 0)
            pts=[(p+a*w*.5*(1-cos(u*pi/30)),194-115*sin(u*pi/30)) for u in range(16)]
            poly(d,[(p,60)]+pts+[(p+a*w*.5,60)],'#B87948')
            line(d,pts,'#825C48',7)
            for t in range(3):
                line(d,[(x1,y1-3-7*t) for x1,y1 in pts],'#F0C587',2.5)
    for x in (0,480,960):
        poly(d,[(x-24,85),(x+24,85),(x+14,310),(x+22,352),(x-22,352),(x-14,310)],'#976648')
        for dx in (-13,-7,-1,5,11):
            line(d,[(x+dx,124),(x+dx,347)],'#D49862',3)
        rr(d,x-25,330,x+25,352,3,'#6B7D7A')
    # Sièges
    for start in (84,629):
        for j in range(4):
            x=start+j*64
            ell(d,x+30,373,39,5,'#A9B0A8')
            line(d,[(x+10,351),(x+5,370)],'#586B70',4)
            line(d,[(x+47,351),(x+54,370)],'#586B70',4)
            rr(d,x,303,x+59,350,9,'#173F50')
            rr(d,x+1,304,x+55,341,9,'#3B6671' if j!=2 else '#3F847F')
            rr(d,x-2,340,x+60,354,7,'#2D4B58')
            rr(d,x-1,340,x+59,347,7,'#719696')
            line(d,[(x,335),(x-2,349)],'#BCBFAB',4)
            line(d,[(x+2,335),(x+5,335)],'#DFE8D1',5)
    # Enseignes
    for x in (91,294,675,880):
        line(d,[(x,31),(x,112)],'#384F52',2.5)
    for x in (42,614):
        rr(d,x+1,105,x+302,171,6,'#925F38')
        rr(d,x,101,x+302,167,6,'#113C48')
        rr(d,x+1,161,x+301,166,3,'#FFBB52')
    plane(d,74,138,1.35,'#FFEAC5')
    label(d,100,123,'Départs',21,'#FBF9DF')
    label(d,100,146,'Departures',12,'#B1D7D9',False)
    label(d,232,132,'T1',23,'#FFC65A')
    label(d,288,133,'↖',32,'#FFCF76')
    label(d,634,122,'Portes',20,'#FFF7DC')
    label(d,634,145,'Gates',12,'#B1D7D9',False)
    label(d,732,133,'A01–06',22,'#FFD275')
    label(d,864,133,'→',31,'#FFD275')
    # Plantes et bacs
    for x in (39,925):
        for n in range(-5,6):
            a=n*.268
            h=91+28*cos(n*2)
            tip=x+sin(a)*h*.68,309-cos(a)*h
            mid=x+sin(a)*h*.35,296-cos(a)*h*.66
            poly(d,[(x,325),(mid[0]-9,mid[1]-a*7),tip,(mid[0]+6,mid[1]+a*6)],'#488577' if n%2==0 else '#145958')
            line(d,[(x,320),mid,tip],'#76A372',1.4)
        ell(d,x,390,44,7,'#9FAB9F')
        poly(d,[(x-35,307),(x+35,307),(x+27,389),(x-27,389)],'#B86540')
        poly(d,[(x-35,307),(x+7,307),(x+2,389),(x-27,389)],'#E2995E')
        rr(d,x-38,305,x+38,317,4,'#F1BC7D')
    return i
LOOKS=[
    ('#0C8378','#06525D','#152E4A','#DE8441','#D58D62','#25343C'),
    ('#CA5243','#853839','#37465D','#F3B63C','#EDAA7C','#552E32'),
    ('#E69E35','#B46024','#3B3D50','#195C6E','#AC5B3E','#31283B'),
    ('#364F7B','#1D3252','#202B3F','#D06D43','#DEA17A','#4D302B'),
    ('#805E91','#553665','#22515F','#76B0A6','#9C553B','#231E27'),
    ('#216753','#153F44','#462D34','#CC5035','#F2B584','#463934'),
    ('#2F91A0','#1D5C72','#263A5F','#CE923C','#BA734D','#242836'),
    ('#B6453D','#8C2A40','#343C60','#006C76','#E8AA87','#72403C')]
def traveler(i,t,x,y,h,k,walk,phase,face,bag):
    d=ImageDraw.Draw(i)
    coat,shade,pants,suit,skin,hair=LOOKS[k]
    dark='#1C2B3B'
    shoe='#192333'
    snow='#FFF6E6'
    skind=blend(skin,'#732B22',.35)
    light=blend(coat,'#FFF7C0',.26)
    female=k in (1,4,6,7)
    side=1 if k%3!=2 else -1
    s=h/386
    v=sin(phase)
    bounce=-abs(v)*5*walk+sin(t*3+k)*1.05
    def pt(a,b):return x+s*a,y+s*(b-386+bounce)
    def P(points,c):poly(d,[pt(a,b) for a,b in points],c)
    def E(a,b,r,h,c):ell(d,*pt(a,b),s*r,s*h,c)
    def L(points,c,w):line(d,[pt(a,b) for a,b in points],c,s*w)
    def R(a,b,u,v,r,c):rr(d,*pt(a,b),*pt(u,v),s*r,c)
    def Limb(p1,p2,r1,r2,col):
        a,b=p1;u,w=p2
        norm=max(1,sqrt((w-b)**2+(u-a)**2))
        di,dj=(w-b)/norm,-(u-a)/norm
        P([(a+r1*di,b+r1*dj),(u+r2*di,w+r2*dj),(u-r2*di,w-r2*dj),(a-r1*di,b-r1*dj)],col)
        E(a,b,r1,r1,col);E(u,w,r2,r2,col)
    # Ombres portées sous les deux pieds et sous les roulettes.
    ell(d,x-9*s,y,95*s,9*s,'#A3AFAB')
    ell(d,x,y-1*s,62*s,6*s,'#7D8E8C')
    if bag:
        bx=side*(92+18*walk)
        by=278-bounce
        ell(d,x+bx*s,y,47*s,6*s,'#8A9997')
        for j in (-1,1):
            E(bx+21*j,by+101,5,6,dark)
            E(bx+21*j,by+101,2,2,'#6C7980')
            R(bx+j*12-2,by-54,bx+j*12+1,by+4,1,'#546677')
        R(bx-17,by-57,bx+17,by-49,3,dark)
        R(bx-33,by-4,bx+33,by+97,10,blend(suit,'#1B2434',.3))
        R(bx-32,by-5,bx+22,by+93,10,suit)
        R(bx-28,by+1,bx+17,by+88,8,blend(suit,'#FCECAF',.19))
        for u in range(-21,18,9):
            R(bx+u,by+6,bx+u+3,by+82,1,suit)
        R(bx+4,by+7,bx+17,by+23,2,snow)
        R(bx+6,by+10,bx+15,by+16,1,coat)
    # Appuis et jambes articulées.
    R(-40,187,40,238,17,pants)
    for j in (-1,1):
        footx=25*j+walk*face*(44*v*j+14)-j*14*walk
        footy=373-bounce-26*max(0,cos(phase)*j)*walk
        knee=(24*j+walk*face*(30*v*j+24),290-7*max(0,cos(phase)*j)*walk)
        c=pants if j==1 else blend(pants,'#0E1530',.18)
        Limb((20*j,223),knee,20,16,c)
        Limb(knee,(footx,footy-17),16,12,c)
        L([(20*j+9,236),(knee[0]+9,knee[1]),(footx+8,footy-22)],blend(c,'#BBD4CF',.22),2)
        R(footx-11,footy-17,footx+11,footy+2,2,snow)
        q=footx+face*6*walk+j*4
        R(q-17-j*1.5,footy-7,q+19,footy+11,8,shoe)
        R(q-17,footy+6,q+19,footy+12,2,snow)
        L([(q-7,footy),(q+5,footy)],snow,2)
    # Bras, poignées et sac dorsal.
    R(-60,82,60,195,28,shade)
    if female:
        R(-43,15,43,117,31,hair)
    for j in (-1,1):
        hold=j==side and bag
        hand=(bx,by-54) if hold else (j*58-24*walk*v*j*face,218-20*walk*abs(v))
        elbow=(j*(57+12*hold)-9*walk*v*j*face,166)
        Limb((j*39,107),elbow,17,13,shade)
        Limb(elbow,hand,13,10,shade)
        Limb((j*42,110),(elbow[0]+2,elbow[1]-4),13,9,coat)
        L([(elbow[0],elbow[1]),(hand[0],hand[1]-6)],coat,16)
        E(*hand,10,12,skin)
        E(hand[0]-j*7,hand[1]-4,5,7,skind)
        if hold:R(hand[0]-8,hand[1],hand[0]+7,hand[1]+8,4,skin)
    # Veste et cordons de sac.
    R(-44,87,44,222,22,coat)
    P([(-39,142),(-26,218),(-44,216)],shade)
    P([(-22,89),(21,89),(5,162),(-5,162)],snow)
    R(-14,67,14,97,8,skind)
    P([(-15,81),(-33,95),(-20,109),(-26,119),(-6,177)],light)
    P([(15,81),(33,95),(20,109),(26,119),(6,177)],shade)
    P([(-8,142),(8,142),(15,221),(-15,221)],snow)
    for j in (-1,1):
        L([(j*35,92),(j*40,111),(j*37,146)],dark if not female else shade,8)
        L([(j*35,94),(j*38,111),(j*36,142)],'#59726A' if not female else light,2)
        L([(j*28,177),(j*16,198)],shade,3)
        L([(j*27,174),(j*15,195)],light,1.5)
    R(-6,195,6,219,1,snow)
    R(13,127,29,132,1,light)
    R(14,127,22,132,1,'#FBD176')
    # Visage stylisé et expression. Orientation vers la marche ou vers la caméra.
    off=11*face*walk
    E(0,36,40,39,hair)
    E(-33,50,7,9,skind);E(33,50,7,9,skin)
    R(-33,13,33,76,26,skind)
    E(off*.23,45,32,36,skin)
    E(off*.23+3,44,29,32,skin)
    if k in (0,5,3):
        # Barbe courte
        P([(-31,52),(-26,59),(-15,68),(0,73),(18,68),(31,50),(27,68),(16,79),(1,84),(-16,80),(-27,69)],hair)
    if k in (0,2,4):
        for n in range(8):
            a=n*pi/7
            E(-31*cos(a),28-19*sin(a),10,11,hair)
    else:
        P([(-36,39),(-16,27),(10,15),(28,26),(33,43),(37,26),(18,5),(-25,8)],hair)
        E(-12,16,24,10,hair)
    L([(-28,16),(-18,10),(-4,8)],blend(hair,'#E9B392',.23),2.2)
    for j in (-1,1):
        ex=off*.7+14*j
        L([(ex-6,37+j),(ex+1,36),(ex+6,37-j)],hair,2.3)
        if abs(t-4.8+k*.14)<.065:
            L([(ex-4,46),(ex+3,46)],dark,1.7)
        else:
            E(ex,46,3.2,4,dark);E(ex+.7,44.8,1,1,snow)
        if k in (0,3,6):
            a,b=pt(ex-11,37.8);u,w=pt(ex+11,55)
            d.rounded_rectangle(box(a,b,u,w),7*s*S,outline=dark,width=max(1,round(2*s*S)))
            L([(off*.7-3,43),(off*.7+3,43)],dark,2)
    L([(off+1,47),(off+3,54),(off-1,55)],skind,1.8)
    L([(off*.7-7,61),(off*.7-3,64),(off*.7+3,64),(off*.7+8,60)],'#853B33',1.8)
    if female:
        E(-33,59,3,4,'#FFD36A');E(33,59,3,4,'#FFD36A')
        P([(-21,84),(18,92),(28,84),(19,102),(2,110),(-21,100)],'#F8C664')
        P([(6,103),(17,99),(23,153),(11,142)],'#F5B551')
    if k in (2,5):
        R(-40,-3,40,22,17,shade);R(-42,17,44,24,3,coat)

def subject(i,n,t):
    if t<=1 or t>=7.2:return
    if n in (1,2):
        details=[(480,490,392,0,1,0,True)] if n==1 else [(480,685,644,1,1,0,False)]
    else:
        details=[(193,393,287,2,1,.03,False),(399,397,314,6,-1,.21,False),
            (584,393,278,5,1,.17,False),(738,396,307,7,-1,.05,False),
            (503,454,356,4,1,.16,False),(857,462,371,1,-1,.11,False),
            (114,464,384,3,1,.25,False),(313,511,401,0,-1,.12,True),
            (659,511,418,2,1,.21,True)]
    for xx,yy,hh,k,face,jitter,bag in details:
        d0=1+jitter
        d1=2.65+jitter
        d2=5.48+jitter
        d3=6.95+jitter
        if t<=d0 or t>=d3:continue
        entering=t<d1
        # Le groupe arrive des deux côtés du cadre, puis quitte la zone.
        start=-178 if face==1 else 1138
        end=1138 if face==1 else -178
        f=ease((t-d0)/(d1-d0));g=ease((t-d2)/(d3-d2))
        pos=mix(mix(start,xx,f),end,g)
        motion=min(1,abs(pos-xx)/35)
        h=hh*(1-.35*(1-f)-.32*g)
        y=yy-(yy-340)*(.38*(1-f)+.33*g)
        phase=abs(xx-pos)/(h*.52)*2*pi*(-1 if entering else 1)
        traveler(i,t,pos,y,h,k,motion,phase,face,bag)
    if n==2:
        a=ease((t-2.56)/.39)*ease((5.63-t)/.29)
        if a>.01:
            card=ticket();s=.37+.63*a
            w,h=round(560*s),round(275*s)
            if a!=1:card=card.resize(xy(w,h),Image.Resampling.LANCZOS)
            top=round(566-366*a)
            # Les avant-bras suivent le document présenté vers l'objectif.
            d=ImageDraw.Draw(i)
            for direction in (-1,1):
                point=(480+direction*(w*.5-8*s),top+184*s)
                line(d,[(480+direction*78,275),(480+direction*(103+4*a),450),point],'#873D3D',42)
                line(d,[(480+direction*78,275),(480+direction*(103+4*a),438),point],'#CB5343',36)
            i.paste(card,xy(480-w/2,top),card)
            d=ImageDraw.Draw(i)
            for side in (-1,1):
                x=480+side*(w*.5-3*s)
                E=lambda dx,dy,a,b,c:ell(d,x+side*s*dx,top+s*dy,s*a,s*b,c)
                E(-2,186,18,30,'#C67552')
                E(-5,184,17,28,'#EAAA77')
                E(-14,165,14,10,'#ECB280')
                for j in range(3):
                    E(0,181+12*j,17,7,'#C97558')
                    E(-2,180+12*j,15,7,'#F1B887')
def frame(bg,n,t):
    canvas=bg.copy()
    subject(canvas,n,t)
    return canvas.resize((W,H),Image.Resampling.LANCZOS)
def build():
    parser=argparse.ArgumentParser()
    parser.add_argument('--images',type=Path,help='Exporte uniquement les trois exemples fixes à 4 s.')
    parser.add_argument('--clip',type=int,choices=[1,2,3],help='Numéro du clip à régénérer')
    a=parser.parse_args()
    bg=decor()
    for n in ([a.clip] if a.clip else [1,2,3]):
        if a.images:
            a.images.mkdir(parents=True,exist_ok=True)
            frame(bg,n,4).save(a.images/f'{n:02d}.png')
            continue
        DIR.mkdir(parents=True,exist_ok=True)
        result=DIR/f'{n:02d}.mp4'
        cmd=['ffmpeg','-loglevel','error','-y','-f','rawvideo','-s','960x540','-pix_fmt','rgb24','-r',str(FPS),'-i','pipe:0',
            '-c:v','libx264','-threads','2','-preset','fast','-crf','15','-pix_fmt','yuv420p','-movflags','+faststart',str(result)]
        with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
            for f in range(8*FPS):
                proc.stdin.write(frame(bg,n,f/FPS).tobytes())
            proc.stdin.close()
            if proc.wait():raise SystemExit('Échec de la fabrication vidéo')
        print(result)
if __name__=='__main__':build()
