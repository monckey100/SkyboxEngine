import sim, numpy as np, sys
GL=np.array([[.62,.36,1.],[.2,.92,.95],[.3,.55,1.],[1,.35,.62],[1,.78,.25]]); G=[.8,.85,.9,.9,.9]
import sky2
for s in (0,4):
    sim.tint_fn=lambda l,T,s=s: GL[s]*G[s] if l=='rings' else np.ones(3)
    for fix in (0,1):
        # the old looser order, for comparison
        src=open('sim.py').read()
        if fix==0: src=src.replace("trans.sort(key=lambda h: -h[4])","trans.sort(key=lambda h: -np.nanmedian(np.where(h[2], h[0], np.nan)) if h[2].any() else 0)").replace("m = ok & (t < depth * 1.00001); depth[m] = t[m]","m = ok & (t < depth)")
        ns={'__name__':'s'}; exec(src,ns); ns['tint_fn']=sim.tint_fn; print('slice',s,'old order' if not fix else 'game order'); ns['compare']('fourth_w%d'%s,13+s,[604])
