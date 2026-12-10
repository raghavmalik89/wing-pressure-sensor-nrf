"""Render the open sides of both covers with a fixed rear view."""
import numpy as np
from PIL import Image, ImageDraw

from enclosure import HEIGHT, OUT, model


def view(sdf, color):
    width,height=640,470
    eye=np.array([.46,-.70,.77])
    eye/=np.linalg.norm(eye)
    right=np.cross([0,0,1.],eye)
    right/=np.linalg.norm(right)
    up=np.cross(eye,right)
    px,py=np.meshgrid(np.linspace(-34,34,width),np.linspace(25,-25,height))
    start=np.array([30,0,5.8])+px.reshape(-1,1)*right+py.reshape(-1,1)*up+80*eye
    t=np.zeros(len(start))
    pending=np.ones(len(start),dtype=bool)
    hit=np.zeros(len(start),dtype=bool)
    for _ in range(170):
        i=np.flatnonzero(pending)
        if not len(i):
            break
        q=start[i]-t[i,None]*eye
        dist=sdf(*q.T)
        hit[i[dist<.024]]=True
        t[i]+=np.maximum(dist,.025)
        pending &= ~(hit|(t>151))
    q=start[hit]-t[hit,None]*eye
    normal=np.column_stack([sdf(*(q+v).T)-sdf(*(q-v).T) for v in np.eye(3)*.07])
    normal/=np.maximum(np.linalg.norm(normal,axis=1,keepdims=True),1e-10)
    light=np.array([-.32,-.45,.83])
    intensity=.58 + .40*np.maximum(0,normal@light)
    rgb=np.full((len(start),3),245,dtype=np.uint8)
    rgb[hit]=(np.asarray(color)*intensity[:,None]).astype(np.uint8)
    return Image.fromarray(rgb.reshape(height,width,3))


if __name__=="__main__":
    top,base=model()
    a=view(lambda x,y,z:top[0](x,-y,HEIGHT-z),[111,161,189])
    b=view(base[0],[105,129,140])
    preview=Image.new("RGB",(1280,526),(245,245,245))
    preview.paste(a,(0,40)); preview.paste(b,(640,40))
    draw=ImageDraw.Draw(preview)
    draw.text((228,33),"TOP COVER  /  INTERIOR",fill=(20,34,41))
    draw.text((854,33),"BOTTOM COVER  /  BATTERY TRAY",fill=(20,34,41))
    preview.save(OUT/"Enclosure_Preview.png")
