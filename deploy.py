#!/usr/bin/env python3
"""JSCommander landing deploy — changed-files-only, stop on 429."""
import base64, hashlib, json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
TEAM='team_T9jIa1KFSzVgSRMjFGxRU0iK'; PROJECT='prj_HKs0nLufcqtMAX8Y6qJYO4wHcbAY'
ROOT=os.path.expanduser('~/workspace/jscommander-landing-site')
def is_quota(t):
    t=(t or '').lower()
    return 'api-upload-free' in t or 'rate limit' in t or 'rate_limit' in t or 'too many requests' in t or '"status": 429' in t or '"status":429' in t
def call(tool,args,check=True):
    for a in range(3):
        p=subprocess.run(['/opt/hatch/bin/vercel','call-tool','--name',tool,'--arguments-json',json.dumps(args)],capture_output=True,text=True)
        blob=(p.stdout or '')+(p.stderr or '')
        if is_quota(blob): print(tool,'QUOTA/429 STOP',blob[-400:]); sys.exit(2)
        if p.returncode==0:
            d=json.loads(p.stdout)
            if isinstance(d,dict) and d.get('content'):
                inner=json.loads(d['content'][0]['text']); return inner.get('result',inner)
            return d
        print(tool,'retry',a,p.stdout[-200:],p.stderr[-200:]); time.sleep(3)
    if check: print(tool,'FAIL'); sys.exit(1)
    return None
files=[]; bysha={}
def add(rel,data):
    sha=hashlib.sha1(data).hexdigest(); files.append({'file':rel,'sha':sha,'size':len(data)}); bysha[sha]=(rel,data)
def add_split(prefix,path):
    data=open(path,'rb').read()
    for i in range(0,len(data),40000):
        add(f'{prefix}/part{i//40000:02d}.txt',data[i:i+40000])
add_split('index-parts',os.path.join(ROOT,'index.html'))
add_split('asset-parts/poster.jpg',os.path.join(ROOT,'poster.jpg'))
add_split('asset-parts/jscommander-film.mp4',os.path.join(ROOT,'assets/jscommander-film.mp4'))
for rel in ['scripts/assemble.mjs','vercel.json','README.md']:
    add(rel,open(os.path.join(ROOT,rel),'rb').read())
print(len(files),'files',sum(f['size'] for f in files),'bytes',flush=True)
# known SHAs: last READY prod deployment + upload cache
deps=call('list_deployments',{'teamId':TEAM,'projectId':PROJECT,'limit':5})
deps=(deps or {}).get('deployments',{}).get('deployments',[])
ready=[d for d in deps if d.get('state')=='READY' and d.get('target')=='production']
known=set()
if ready:
    fl=call('list_deployment_files',{'teamId':TEAM,'id':ready[0]['id']})
    known={f['uid'] for f in (fl or {}).get('files',[])}
    print('diff base',ready[0]['id'],'known',len(known),flush=True)
CACHE=os.path.join(ROOT,'.uploaded-shas.json')
cache=set(json.load(open(CACHE))) if os.path.exists(CACHE) else set()
todo=[f for f in files if f['sha'] not in known and f['sha'] not in cache]
print(len(todo),'to upload',flush=True)
lock=threading.Lock(); done=[0]
def upload(f):
    rel,data=bysha[f['sha']]
    r=call('upload_file',{'teamId':TEAM,'xVercelDigest':f['sha'],'contentLength':len(data),'requestBody':base64.b64encode(data).decode()})
    if isinstance(r,dict) and r.get('isError'): raise RuntimeError(f'UPLOAD FAILED {rel} {json.dumps(r)[:400]}')
    with lock:
        cache.add(f['sha']); done[0]+=1
        json.dump(sorted(cache),open(CACHE,'w'))
        print(' uploaded',rel,f"({done[0]}/{len(todo)})",flush=True)
with ThreadPoolExecutor(max_workers=8) as ex:
    for fut in as_completed([ex.submit(upload,f) for f in todo]): fut.result()
res=call('create_deployment',{'forceNew':'1','teamId':TEAM,'requestBody':{'name':'jscommander-landing','target':'production','files':files,'projectSettings':{'framework':None,'buildCommand':'node scripts/assemble.mjs','outputDirectory':'dist','installCommand':None}}},check=False)
dep=(res or {}).get('deployment') or res or {}
did=dep.get('id') or dep.get('uid')
if not did:
    print('CREATE FAILED',json.dumps(res)[:1500]); sys.exit(1)
print('deployment',did,dep.get('url'),flush=True)
for i in range(40):
    time.sleep(10)
    d=call('get_deployment',{'teamId':TEAM,'id':did},check=False) or {}
    d=d.get('deployment',d)
    print(' state',d.get('readyState') or d.get('state'),flush=True)
    if (d.get('readyState') or d.get('state'))=='READY':
        print('READY',d.get('url'),d.get('alias')); break
    if (d.get('readyState') or d.get('state')) in ('ERROR','CANCELED'):
        print('DEPLOY ERROR',json.dumps(d)[:1000]); sys.exit(1)
