import numpy as np, oceanpal as o
from PIL import Image
S,W=o.data(); n,c,err,sh=o.fit_water(W); hi,lo,_,D=o.water_ref(W); az,el=o.grid(o.WW,o.WH,-1)
E=np.stack(o.effective(o.alphas([w for _,w in o.masks(az,el,o.WEL,True)])),-1); rows=[]
for T in (600,3000,6000,10400,12100):
    t=T//25; R=(E@c[t,:-1])*(1-D[0])[...,None]+D[0][...,None]*c[t,-1]
    rows.append(np.concatenate([W[0,t],np.full((o.WH,3,3),255),np.clip(R,0,255)],1))
Image.fromarray(np.concatenate(rows).astype(np.uint8)).resize((243*6,300*5),0).save('work/w.png')
