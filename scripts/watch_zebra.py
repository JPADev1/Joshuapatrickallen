import numpy as np, cv2
S=1280;H=1280 # 2x of a 640px tile
rng=np.random.default_rng(17)
fx=np.fft.fftfreq(S)*S; fy=np.fft.fftfreq(H)*H
def noise(cx,cy):  # periodic, cx/cy = cycles per tile cut-off
    n=np.fft.fft2(rng.standard_normal((H,S)))
    n=np.real(np.fft.ifft2(n*np.exp(-((fx[None]/cx)**2+(fy[:,None]/cy)**2)))); return (n/n.std()).astype(np.float32)
x=np.arange(S,dtype=np.float32); d=np.abs(x-S/2)
lift=0.62*(np.sqrt(d*d+14**2)-14); lift=lift-0.00016*np.maximum(d-250,0)**2
Y,X=np.mgrid[0:H,0:S].astype(np.float32); V=(Y+lift[None])%H
def samp(n):
    p=np.vstack([n,n[:1]]); return cv2.remap(p,X,V,cv2.INTER_LINEAR)
N=23; sp=H/N
warp=samp(noise(3.5,5))*0.30+samp(noise(14,16))*0.07
ph=V/sp+warp; k=ph-np.round(ph); dist=np.abs(k)*sp
w=samp(noise(5,13))*8.5+samp(noise(26,20))*2.6+samp(noise(110,60))*1.1+11.5
w=np.clip(w,-6,24)
def cov(a): return np.clip(a+.5,0,1)[...,None]
blue,red,white=[np.array(c,np.float32) for c in((30,72,176),(212,24,48),(255,255,255))]
r=cov(w-dist); wh=cov(w-6.8-dist)
im=blue*(1-r)+red*r; im=im*(1-wh)+white*wh
im=cv2.cvtColor(im.astype(np.uint8),cv2.COLOR_RGB2BGR)
cv2.imwrite('/tmp/zebra.png',im); 
from PIL import Image
Image.open('/tmp/zebra.png').quantize(24).convert('RGB').save('images/watch-zebra.webp',lossless=True,method=6)
