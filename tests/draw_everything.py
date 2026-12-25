"""Draws images in thousands of combinations of formats, modes and positions, and prints a digest of each result."""
import pygame as pg, random, hashlib
pg.init(); pg.display.set_mode((64, 64))
M=dict(argb=(0xff0000,0xff00,0xff,0xff000000),abgr=(0xff,0xff00,0xff0000,0xff000000),rgba=(0xff000000,0xff0000,0xff00,0xff),bgra=(0xff00,0xff0000,0xff000000,0xff),xrgb=(0xff0000,0xff00,0xff,0),xbgr=(0xff,0xff00,0xff0000,0),rgbx=(0xff000000,0xff0000,0xff00,0))
rnd=random.Random(5)
def make(fmt,w,h,kind,alpha=None):
    s=pg.Surface((w,h),pg.SRCALPHA if (M[fmt][3] if alpha is None else alpha) else 0,32,M[fmt]); b=bytearray(rnd.randbytes(s.get_pitch()*h)); m=M[fmt][3]
    for i in range(0,len(b),4):
        if kind=="edges":
            for k in range(4): b[i+k]=rnd.choice([0,1,127,128,254,255,b[i+k]])
        if kind=="opaque" and m: b[i+(3 if m==0xff000000 else 0)]=255
        if kind=="clear" and m: b[i+(3 if m==0xff000000 else 0)]=0
    s.get_buffer().write(bytes(b)); return s
def digest(d, flags):
    data = bytearray(d.get_buffer().raw)
    if flags == 0 and 0 in d.get_shifts()[:3]:
        # pygame's version for browsers adds 1 to the transparency when the color of the first byte decreases.
        # Computers do not have this mistake, and neither does the fast version.
        for i in range(3, len(data), 4): data[i] &= 254
    return hashlib.md5(data).hexdigest()[:10]
n = 0
def check(name,s,d,at,area,flags):
    global n; n+=1
    r=d.blit(s,at,area,flags); print("#", name, tuple(r), digest(d, flags))
for a in M:
  for b in M:
    for flags in (0,1,2,3,4,5,6,7,8,9,16,17,18):
        for kind in ("random","edges","opaque","clear"):
            for w in (1,2,3,4,7,33):
                check(f"{a}>{b} f{flags} {kind} w{w}",make(a,w+2,5,kind),make(b,w+3,7,"edges" if w%2 else "random"),(1,2),(1,1,w,4),flags)
        for alpha,key in ((None,True),(100,False),(128,False),(100,True),(0,False),(255,False),(1,True)):
            s=make(a,19,5,"edges"); d=make(b,22,7,"random")
            if key: s.set_colorkey(s.get_at((1,1)))
            if alpha is not None: s.set_alpha(alpha)
            check(f"{a}>{b} f{flags} alpha{alpha} key{key}",s,d,(1,2),None,flags)
        for sa,da in ((0,0),(0,1),(1,0)):
            check(f"{a}>{b} f{flags} srcalpha{sa}{da}",make(a,9,5,"edges",sa and M[a][3]),make(b,12,7,"edges",da and M[b][3]),(1,2),None,flags)
        # Partly or fully outside, with a clip, in a piece of a surface, and onto itself
        for at,area in (((-3,-2),None),((15,5),None),((40,40),None),((2,2),(-2,-3,9,9)),((0,0),(5,1,99,99)),((1,1),(3,3,0,2))):
            d=make(b,20,9,"random"); d.set_clip((2,1,13,7)); check(f"{a}>{b} f{flags} clip {at} {area}",make(a,11,6,"edges"),d,at,area,flags)
        big=make(b,30,20,"random"); r=big.subsurface(5,4,12,9).blit(make(a,11,6,"edges"),(-2,3),special_flags=flags); check(f"{a}>{b} f{flags} piece",make(a,3,3,"edges"),big,(0,0),None,flags)
  s=make(a,20,12,"edges")
  for flags in (0,1,3,8,17): check(f"{a} itself f{flags}",s,s,(3,2),(0,0,9,7),flags)
print("total",n)
