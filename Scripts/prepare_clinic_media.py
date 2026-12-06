"""Prepare image and PCM inputs for the level (Pillow, NumPy)."""
import math
import shutil
import wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

root=Path(__file__).resolve().parents[1]
original=root.parent/'aftertone'
env=root/'RawAssets/Environment'
audio=root/'RawAssets/Audio'
finish=original/'art/Recovery finish'
for source,target in [('canopy-condensation.png','T_FrostOpacity'),('canopy-normal.jpg','T_FrostNormal'),
        ('canopy-roughness.jpg','T_FrostRoughness'),('rolled-rim.jpg','T_Rim'),
        ('padded-normal.jpg','T_MattressNormal')]:
    with Image.open(finish/source) as im: im.save(env/(target+'.png'))
# Reproject the station's original window plate on the sunward arc of a full spherical sky.
# The opposite glazing faces the dark sky. No second sun or mirrored Earth.
w,h=4096,2048
rng=np.random.default_rng(420)
sky=np.broadcast_to(np.uint8([2,4,9]),(h,w,3)).copy()
for x,y,b in zip(rng.integers(0,w,9000),rng.integers(0,h,9000),rng.integers(35,150,9000)):
    sky[y,x]=b
plate=np.array(Image.open(original/'assets/world/orbit.jpg').convert('RGB'))
lon=(np.arange(w)+.5-w/2)*2*math.pi/w
for row in range(h):
    lat=(.5-(row+.5)/h)*math.pi
    x=np.tan(np.clip(lon,-1.5,1.5))/math.tan(math.radians(67))
    y=(np.tan(lat)/np.maximum(.01,np.cos(lon)))/math.tan(math.radians(44))
    u=(x+1)*.5*(plate.shape[1]-1); v=(1-y)*.5*(plate.shape[0]-1)
    mix=np.clip((1-abs(x))/.17,0,1)*np.clip((1-abs(y))/.25,0,1)*(abs(lon)<math.pi/2)
    u=np.clip(u,0,plate.shape[1]-1); v=np.clip(v,0,plate.shape[0]-1)
    i=u.astype(int);j=v.astype(int)
    a=(u-i)[:,None];b=(v-j)[:,None]
    sample=((1-a)*plate[j,i]+a*plate[j,np.minimum(i+1,plate.shape[1]-1)])*(1-b)
    sample+=((1-a)*plate[np.minimum(j+1,plate.shape[0]-1),i]+a*plate[np.minimum(j+1,plate.shape[0]-1),np.minimum(i+1,plate.shape[1]-1)])*b
    sky[row]=mix[:,None]*sample+(1-mix[:,None])*sky[row]
Image.fromarray(sky).save(env/'T_OrbitDome.png')
im=Image.new('RGB',(1536,1024),(7,19,22));d=ImageDraw.Draw(im)
font='/System/Library/Fonts/Supplemental/Arial.ttf'
def text(pos,label,size,color): d.text(pos,label,font=ImageFont.truetype(font,size),fill=color)
text((60,47),'C-07   /   RECOVERY TELEMETRY',52,(151,204,194))
text((64,930),'PULSE OXIMETRY     /     LOCAL SENSOR   04',31,(102,150,146))
for y in range(160,890,35): d.line((50,y,1300,y),fill=(18,41,41),width=1)
for x in range(50,1301,35): d.line((x,150,x,887),fill=(18,41,41),width=1)
for k,(level,label,value) in enumerate([(306,'ECG','72'),(565,'SpO2','96'),(773,'RESP','14')]):
    pts=[]
    for x in range(55,1200):
        t=((x-55)/185)%1
        v=sum(a*math.exp(-((t-center)/span)**2) for a,center,span in [(.13,.17,.046),(-.16,.39,.017),(1.,.43,.016),(-.30,.46,.018),(.22,.71,.085)]) if k==0 else (.45+.48*math.sin(2*math.pi*t-.8))*math.exp(-1.4*t) if k==1 else .39*math.sin(x/100)
        pts.append((x,level-v*95))
    d.line(pts,fill=(79,196,165),width=4)
    text((1270,level-91),label,33,(173,207,197));text((1260,level-51),value,81,(115,211,182))
im.save(env/'T_Telemetry.png')
for p in [*(original/'assets/voices').glob('wake-*.wav'),original/'assets/voices/awake.wav']:
    shutil.copyfile(p,audio/(p.stem.replace('-','_')+'.wav'))
shutil.copyfile(original/'assets/radio/clinic.wav',audio/'clinic_radio.wav')
# The original ambient bed in audio.js is procedural. Bake its three detuned
# oscillators and ventilation band into a phase-continuous 24 s PCM loop.
sr=48000;duration=24
t=np.arange(sr*duration)/sr
freq=lambda n:440*2**((n-69)/12)
noise=rng.standard_normal(len(t));bins=np.fft.rfftfreq(len(t),1/sr)
air=np.fft.irfft(np.fft.rfft(noise)*np.exp(-((bins-285)/155)**2))
loop=air*.025
for n,detune,gain in [(47,0,.036),(54,-4,.017),(59,2,.011)]:
    hz=round(freq(n)*2**(detune/1200)*duration)/duration
    loop+=gain*np.sin(2*math.pi*hz*t)
with wave.open(str(audio/'clinic_ambience.wav'),'wb') as out:
    out.setparams((1,2,sr,0,'NONE','not compressed'))
    out.writeframes(np.round(32767*loop).astype('<i2').tobytes())
