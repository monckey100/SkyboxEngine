import json,os,subprocess,sys,shutil
SP=os.path.dirname(os.path.abspath(__file__)); M='C:/Users/Admin/Desktop/MultiMC/'; G=SP+'/cli'
d=json.load(open(M+'meta/net.minecraft/26.3.json')); cp=[]
for l in d['libraries']+[d['mainJar']]:
    if l.get('rules') and not any(r.get('os',{}).get('name','windows')=='windows' and r['action']=='allow' for r in l['rules']): continue
    g=l['name'].split(':'); cp.append(M+'libraries/'+g[0].replace('.','/')+'/'+g[1]+'/'+g[2]+'/'+'-'.join(g[1:4])+'.jar')
transp=sys.argv[1] if len(sys.argv)>1 else 'true'
src=open(M+'instances/26.3/.minecraft/options.txt',encoding='utf-8').read().split('\n'); o=dict(x.split(':',1) for x in src if ':' in x)
o.update({'resourcePacks':'["vanilla","file/core.zip","file/live.zip","file/dev"'+os.environ.get('XP','')+']','incompatibleResourcePacks':'[]','improvedTransparency':transp,'graphicsPreset':'"custom"','enableVsync':'false','maxFps':os.environ.get('FPS','120'),'pauseOnLostFocus':'false','fullscreen':'false','renderDistance':'12','tutorialStep':'none','skipMultiplayerWarning':'true','joinedFirstServer':'true','onboardAccessibility':'false','soundCategory_master':'0.0','inactivityFpsLimit':'"minimized"','narrator':'0','guiScale':'1','chatVisibility':'2'})
open(G+'/options.txt','w',encoding='utf-8').write('\n'.join(k+':'+v for k,v in o.items()))
open(G+'/args.txt','w').write('-cp "'+';'.join(cp)+'"')
a=['C:/Program Files/Microsoft/jdk-25.0.4.101-hotspot/bin/javaw.exe','-Xmx4G','--enable-native-access=ALL-UNNAMED','@'+G+'/args.txt',d['mainClass'],'--username','SkyTest','--version','26.3','--gameDir',G,'--assetsDir',M+'assets','--assetIndex',d['assetIndex']['id'],'--uuid','00000000000000000000000000000001','--accessToken','0','--versionType','release','--width','1920','--height','1080','--quickPlayMultiplayer','127.0.0.1:25599']
p=subprocess.Popen(a,cwd=G,stdout=open(G+'/out.log','w'),stderr=subprocess.STDOUT); open(G+'/pid','w').write(str(p.pid)); print('exit',p.wait())
