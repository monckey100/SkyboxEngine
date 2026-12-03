# shot.py out.png "time,yaw,pitch" ...   (sky set beforehand); prints nothing but saves a sheet
import sys,time,subprocess,os
from PIL import Image
from rcon import run
SP=os.path.dirname(os.path.abspath(__file__)); pid=open(SP+'/cli/pid').read()
def snap(o): subprocess.run(['powershell','-NoProfile','-ExecutionPolicy','Bypass','-File',SP+'/grab.ps1',pid,o],capture_output=True)
if __name__=='__main__':
    subprocess.run(["powershell","-NoProfile","-ExecutionPolicy","Bypass","-File",SP+"/offscreen.ps1",pid],capture_output=True); time.sleep(2); ims=[]
    for a in sys.argv[2:]:
        t,y,p=a.split('/')[-1].split(',');
        if '/' in a: s=a.split('/')[0].split(':'); run('execute as SkyTest run skyboxengine test sky '+' '.join(s)); time.sleep(1.5)
        run('execute as SkyTest run skyboxengine test time '+t,'tp SkyTest 0.5 100 0.5 %s %s'%(y,p)); time.sleep(1.6); f=SP+'/s_%s.png'%a.replace('/','_').replace(':','_').replace(',','_'); snap(f); ims.append(Image.open(f).convert('RGB'))
    w,h=ims[0].size; n=2 if len(ims)>1 else 1; s=Image.new('RGB',(w*n//(1 if n==1 else 2),0+((len(ims)+n-1)//n)*(h if n==1 else h//2)))
    for i,m in enumerate(ims):
        if n>1: m=m.resize((w//2,h//2),Image.LANCZOS)
        s.paste(m,(i%n*m.width,i//n*m.height))
    s.save(sys.argv[1])
