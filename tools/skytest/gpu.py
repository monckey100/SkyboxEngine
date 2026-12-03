import subprocess,sys,time,os
from rcon import run
SP=os.path.dirname(os.path.abspath(__file__)); pid=open(SP+'/cli/pid').read()
PS=r"$s=(Get-Counter -Counter '\GPU Engine(pid_%s*engtype_3D)\Utilization Percentage' -SampleInterval 1 -MaxSamples 8).CounterSamples; ($s|Measure-Object CookedValue -Sum).Sum/8"%pid
def one():
    smi=subprocess.Popen(['nvidia-smi','--query-gpu=clocks.gr,power.draw,utilization.gpu','--format=csv,noheader,nounits','-lms','1000'],stdout=subprocess.PIPE,text=True)
    u=float(subprocess.run(['powershell','-NoProfile','-Command',PS],capture_output=True,text=True).stdout.strip().replace(',','.')); smi.kill(); r=[list(map(float,l.split(','))) for l in smi.stdout.read().strip().splitlines() if l.count(',')==2]
    n=len(r); m=[sum(x[k] for x in r)/n for k in range(3)]; return u,m
def sky(s,style='baked'):
    run('skyboxengine skystyle SkyTest '+style,'execute as SkyTest run skyboxengine test off'); 
    if s: run('skyboxengine togglevisuals SkyTest true','execute as SkyTest run skyboxengine test sky '+s)
    else: run('skyboxengine togglevisuals SkyTest false')
    run('execute as SkyTest run skyboxengine test time 6000','tp SkyTest 0.5 100 0.5 180 -10'); time.sleep(5)
for rep in range(2):
    for name,s,st in (('no sky',None,'baked'),('new baked ocean','ocean_baked','baked'),('old stacked ocean','oldocean_baked','baked'),('shader ocean','ocean','shader'),('new aurora','magika_aurora_baked 200','baked'),('shader aurora','magika_aurora 200','shader')):
        sky(s,st); u,m=one(); print('%-18s gpu %5.1f%%  clock %4.0f MHz  busy %5.0f  power %3.0f W'%(name,u,m[0],u*m[0]/100,m[1]),flush=True)
        if rep==0: import shot; shot.snap(SP+'/g_%s.png'%name.replace(' ','_'))
sky('ocean_baked')
