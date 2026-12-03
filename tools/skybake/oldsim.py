import sim, numpy as np
# slice tint as in FourthScript (no tesseract lines here: the same in both runs)
GL=[[.62,.36,1.],[.2,.92,.95],[.3,.55,1.],[1,.35,.62],[1,.78,.25]]; G=[.8,.85,.9,.9,.9]
import sys
for s,sid,sl in (('timevoid',8,0),('distantwormhole',9,0),('blackhole',7,0),('heaven',10,0)):
    sim.tint_fn=lambda l,T: np.ones(3)
    try: sim.compare(s,sid,[604,5000])
    except BaseException as e: print(s,sid,str(e)[:200])
