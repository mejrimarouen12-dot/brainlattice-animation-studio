import os, time, uuid, shutil, hmac, hashlib
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
import base64, binascii, secrets
from pydantic import BaseModel, Field
from app.script_pipeline import make_script_plan
from app import storage

ROOT=Path(__file__).resolve().parent.parent
app=FastAPI(title='BrainLattice Script-to-3D Studio',version='0.4.0')

SESSION_COOKIE="brainlattice_session"
SESSION_TTL=60*60*24*7

def session_signature(expires):
 key=os.getenv("APP_SESSION_SECRET") or os.getenv("APP_PASSWORD","")
 payload=f"brainlattice-studio:{os.getenv('APP_USERNAME','')}:{expires}"
 return hmac.new(key.encode("utf-8"),payload.encode("utf-8"),hashlib.sha256).hexdigest()

def valid_session(token):
 try:
  expires,signature=token.split(".",1)
  if int(expires)<int(time.time()): return False
  expected=session_signature(expires)
  return secrets.compare_digest(signature,expected)
 except (ValueError,TypeError):
  return False

@app.middleware("http")
async def require_studio_login(request, call_next):
 path=request.url.path
 if path in ("/login","/logout","/healthz") or path.startswith("/api/worker/"):
  return await call_next(request)
 user=os.getenv("APP_USERNAME","").strip()
 password=os.getenv("APP_PASSWORD","")
 if not user or not password:
  if path.startswith("/api/"):
   return JSONResponse({"detail":"Studio access is not configured"},status_code=503)
  return HTMLResponse("Studio login is not configured. Set APP_USERNAME and APP_PASSWORD in Render.",status_code=503)
 authenticated=valid_session(request.cookies.get(SESSION_COOKIE,""))
 if not authenticated:
  header=request.headers.get("authorization","")
  try:
   scheme,token=header.split(" ",1)
   if scheme.lower()!="basic": raise ValueError("wrong auth scheme")
   decoded=base64.b64decode(token,validate=True).decode("utf-8")
   supplied_user,supplied_password=decoded.split(":",1)
   authenticated=secrets.compare_digest(supplied_user,user) and secrets.compare_digest(supplied_password,password)
  except (ValueError,UnicodeDecodeError,binascii.Error):
   authenticated=False
 if authenticated:
  return await call_next(request)
 if path.startswith("/api/"):
  return JSONResponse({"detail":"Authentication required","login_url":"/login"},status_code=401)
 return RedirectResponse(url="/login",status_code=303)
JOBS={}
class ScriptJobRequest(BaseModel):
 title:str=Field(default="",max_length=140)
 script:str=Field(min_length=1,max_length=12000)

class WorkerProgressRequest(BaseModel):
 job_id:str=Field(min_length=8,max_length=80)
 worker_id:str=Field(min_length=36,max_length=36)
 status:str=Field(default="rendering")
 progress:int=Field(default=0,ge=0,le=99)
 message:str=Field(default="",max_length=500)
 error:str=Field(default="",max_length=700)

def authorize_worker(request:Request):
 supplied=request.headers.get("x-bl-worker-token","")
 expected=os.getenv("BRAINLATTICE_STORAGE_TOKEN","").strip()
 if len(expected)<48 or len(supplied)<48 or not hmac.compare_digest(supplied,expected):
  raise HTTPException(401,"Free render worker is not authenticated")

LOGIN_HTML="""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>BrainLattice Studio — Sign in</title>
<style>
:root{color-scheme:dark}*{box-sizing:border-box}body{margin:0;min-height:100vh;display:grid;place-items:center;padding:20px;background:#0c1422;color:#f5f7fb;font:16px system-ui}
.card{width:min(100%,420px);padding:28px;background:#18263b;border:1px solid #31445f;border-radius:20px;box-shadow:0 24px 80px #0005}
.mark{color:#aee7d9;font-size:12px;letter-spacing:.12em;font-weight:800}h1{margin:12px 0 6px;font-size:28px}.sub{color:#b9c6d8;line-height:1.5}
label{display:block;margin:16px 0 7px;font-size:14px;color:#d8e2ef}input{width:100%;padding:14px;border:1px solid #49617d;border-radius:10px;background:#0c1728;color:white;font-size:16px}
button{width:100%;margin-top:22px;padding:15px;border:0;border-radius:11px;background:#ff9855;color:#1b1720;font-weight:800;font-size:16px}
.error{padding:10px 12px;border-radius:9px;background:#4a2229;color:#ffd9dc}.note{margin-top:18px;font-size:12px;color:#92a4bb}
</style></head><body><main class="card"><div class="mark">PRIVATE PRODUCTION WORKSPACE</div>
<h1>BrainLattice Studio</h1><p class="sub">Sign in to open your video production dashboard.</p>
<!-- LOGIN_ERROR -->
<form method="post" action="/login">
<label for="username">Username</label><input id="username" name="username" autocomplete="username" required>
<label for="password">Password</label><input id="password" name="password" type="password" autocomplete="current-password" required>
<button type="submit">Sign in securely</button></form>
<p class="note">Your password is checked on the server and is never stored in this page.</p></main></body></html>"""

@app.get("/healthz")
def service_health():
 return {"ok":True,"service":"brainlattice-studio"}

@app.get("/login",response_class=HTMLResponse)
def login_page():
 return HTMLResponse(LOGIN_HTML,headers={"Cache-Control":"no-store"})

@app.post("/login")
async def login_submit(request:Request):
 user=os.getenv("APP_USERNAME","").strip()
 password=os.getenv("APP_PASSWORD","")
 if not user or not password:
  return HTMLResponse("Studio login is not configured. Set APP_USERNAME and APP_PASSWORD in Render.",status_code=503)
 origin=request.headers.get("origin")
 if origin and urlparse(origin).hostname!=request.url.hostname:
  return HTMLResponse("Invalid login origin.",status_code=403)
 body=(await request.body()).decode("utf-8","replace")
 form=parse_qs(body,keep_blank_values=True)
 supplied_user=form.get("username",[""])[0]
 supplied_password=form.get("password",[""])[0]
 valid=secrets.compare_digest(supplied_user,user) and secrets.compare_digest(supplied_password,password)
 if not valid:
  page=LOGIN_HTML.replace("<!-- LOGIN_ERROR -->",'<p class="error">Incorrect username or password. Please try again.</p>')
  return HTMLResponse(page,status_code=401,headers={"Cache-Control":"no-store"})
 expires=str(int(time.time())+SESSION_TTL)
 token=expires+"."+session_signature(expires)
 response=RedirectResponse(url="/",status_code=303)
 response.set_cookie(SESSION_COOKIE,token,max_age=SESSION_TTL,httponly=True,secure=True,samesite="lax",path="/")
 response.headers["Cache-Control"]="no-store"
 return response

@app.get("/logout")
def logout():
 response=RedirectResponse(url="/login",status_code=303)
 response.delete_cookie(SESSION_COOKIE,path="/",secure=True,httponly=True,samesite="lax")
 return response

@app.get('/',response_class=HTMLResponse)
def home():return (ROOT/'static/index.html').read_text(encoding='utf-8')
@app.get('/api/health')
def health():
 s=storage.status()
 return {'ok':True,'ffmpeg':bool(shutil.which('ffmpeg')),'ffprobe':bool(shutil.which('ffprobe')),'edge_tts':bool(shutil.which('edge-tts')),'agnes_generation_enabled':False,'script_renderer':'free_blender_colab_worker','worker_token_configured':len(os.getenv('BRAINLATTICE_STORAGE_TOKEN','').strip())>=48,'persistent_storage_configured':s['configured'],'storage_provider':s['provider'],'storage_bucket':s['bucket']}
@app.post('/api/script-jobs')
def create_script_job(payload:ScriptJobRequest):
 try:
  plan=make_script_plan(payload.title,payload.script)
 except ValueError as exc:
  raise HTTPException(422,str(exc))
 if not storage.is_configured():
  raise HTTPException(503,'Private durable queue is not configured. Configure the BrainLattice storage token and Supabase URL on the preview server.')
 job_id=str(uuid.uuid4())
 job={'id':job_id,'title':plan['title'],'status':'queued','progress':0,'plan':plan}
 try:
  saved=storage.enqueue_script_job(job)
 except storage.StorageError as exc:
  raise HTTPException(503,'Private video queue is unavailable: '+str(exc))
 return {'job_id':job_id,'status':saved['status'],'title':plan['title'],'duration_seconds':plan['duration_seconds'],'scene_count':plan['scene_count'],'word_count':plan['word_count'],'environments':[scene['environment'] for scene in plan['scenes']]}

@app.get('/api/script-jobs/{job_id}')
def script_job_status(job_id:str):
 try: job=storage.get_script_job(job_id)
 except storage.StorageError as exc: raise HTTPException(503,str(exc))
 if not job: raise HTTPException(404,'Script job not found')
 result={k:job.get(k) for k in ('id','title','status','progress','message','duration','width','height','created_at','started_at','updated_at','finished_at','error')}
 if job.get('status')=='complete':
  result['stream_url']=f'/api/episodes/{job_id}/stream'
  result['download_url']=f'/api/episodes/{job_id}/download'
 return result

@app.post('/api/worker/claim')
def worker_claim(request:Request):
 authorize_worker(request)
 try: job=storage.claim_script_job()
 except storage.StorageError as exc: raise HTTPException(503,str(exc))
 if not job: return {'job':None}
 return {'job':{'id':job['id'],'title':job['title'],'plan':job['plan'],'attempt':job.get('attempt',1),'lease_owner':job.get('lease_owner')}}

@app.post('/api/worker/progress')
def worker_progress(payload:WorkerProgressRequest,request:Request):
 authorize_worker(request)
 try:
  current=storage.get_script_job(payload.job_id)
  if not current: raise HTTPException(404,'Script job not found')
  if current.get('status') not in ('rendering','uploading') or str(current.get('lease_owner'))!=payload.worker_id:
   raise HTTPException(409,'This worker no longer owns the active render job.')
  if payload.status not in ('rendering','uploading','failed'):
   raise HTTPException(422,'Unsupported worker progress state')
  updated=storage.update_script_job(payload.job_id,worker_id=payload.worker_id,status=payload.status,progress=payload.progress,message=payload.message,error=payload.error or None)
 except storage.StorageError as exc: raise HTTPException(503,str(exc))
 return {'job_id':payload.job_id,'status':updated['status'],'progress':updated['progress']}

@app.post('/api/worker/complete')
def worker_complete(payload:WorkerProgressRequest,request:Request):
 authorize_worker(request)
 try:
  episode=storage.get_episode(payload.job_id)
  if not episode or episode.get('validated') is not True:
   raise HTTPException(409,'A validated MP4 must be uploaded to the private library before completion.')
  current=storage.get_script_job(payload.job_id)
  if not current or str(current.get('lease_owner'))!=payload.worker_id:
   raise HTTPException(409,'This worker no longer owns the active render job.')
  updated=storage.update_script_job(
   payload.job_id,worker_id=payload.worker_id,status='complete',progress=100,message='Validated MP4 saved in the private episode library.',
   duration=episode.get('duration'),width=episode.get('width'),height=episode.get('height'),fps=episode.get('fps'),
   episode_id=payload.job_id
  )
 except storage.StorageError as exc: raise HTTPException(503,str(exc))
 return {'job_id':payload.job_id,'status':updated['status'],'duration':updated.get('duration'),'stream_url':f'/api/episodes/{payload.job_id}/stream'}

@app.post('/api/worker/fail')
def worker_fail(payload:WorkerProgressRequest,request:Request):
 authorize_worker(request)
 try:
  current=storage.get_script_job(payload.job_id)
  if not current or str(current.get('lease_owner'))!=payload.worker_id:
   raise HTTPException(409,'This worker no longer owns the active render job.')
  updated=storage.update_script_job(payload.job_id,worker_id=payload.worker_id,status='failed',progress=payload.progress,message='The free render worker stopped this job.',error=payload.error or payload.message or 'Unknown render error')
 except storage.StorageError as exc: raise HTTPException(503,str(exc))
 return {'job_id':payload.job_id,'status':updated['status'],'error':updated.get('error')}

@app.get('/api/jobs/{job_id}')
def job_status(job_id:str):
 if job_id in JOBS:
  j=JOBS[job_id].copy(); j.pop('file',None); j.pop('object_key',None)
  if JOBS[job_id].get('object_key'):
   j['download_url']=f'/api/jobs/{job_id}/download'; j['stream_url']=f'/api/jobs/{job_id}/stream'
  return j
 try: episode=storage.get_episode(job_id)
 except storage.StorageError as exc: raise HTTPException(503,str(exc))
 if not episode: raise HTTPException(404,'Job or saved episode not found')
 return {'job_id':job_id,'status':'complete','progress':100,'message':'Validated MP4 is available in the private episode library','duration':episode.get('duration'),'width':episode.get('width'),'height':episode.get('height'),'download_url':f'/api/jobs/{job_id}/download','stream_url':f'/api/jobs/{job_id}/stream'}
@app.get('/api/episodes')
def episodes():
 try: items=storage.list_episodes()
 except storage.StorageError as exc: raise HTTPException(503,str(exc))
 return {'episodes':[{'id':x['id'],'title':x.get('title','BrainLattice episode'),'duration':x.get('duration'),'width':x.get('width'),'height':x.get('height'),'created_at':x.get('created_at'),'stream_url':f"/api/episodes/{x['id']}/stream",'download_url':f"/api/episodes/{x['id']}/download"} for x in items]}
@app.get('/api/episodes/{episode_id}/stream')
def episode_stream(episode_id:str):
 try: episode=storage.get_episode(episode_id)
 except storage.StorageError as exc: raise HTTPException(503,str(exc))
 if not episode: raise HTTPException(404,'Saved episode not found')
 try: return RedirectResponse(storage.signed_url(episode['video_key']))
 except storage.StorageError as exc: raise HTTPException(503,str(exc))
@app.get('/api/episodes/{episode_id}/download')
def episode_download(episode_id:str):
 try: episode=storage.get_episode(episode_id)
 except storage.StorageError as exc: raise HTTPException(503,str(exc))
 if not episode: raise HTTPException(404,'Saved episode not found')
 try: return RedirectResponse(storage.signed_url(episode['video_key'],download_name=f"BrainLattice-{episode_id}.mp4"))
 except storage.StorageError as exc: raise HTTPException(503,str(exc))
@app.get('/api/jobs/{job_id}/stream')
def job_stream(job_id:str):
 j=JOBS.get(job_id)
 if j and j.get('status')=='complete' and j.get('object_key'):
  key=j['object_key']
 else:
  try: episode=storage.get_episode(job_id)
  except storage.StorageError as exc: raise HTTPException(503,str(exc))
  if not episode: raise HTTPException(404,'Validated MP4 not available')
  key=episode['video_key']
 try: return RedirectResponse(storage.signed_url(key))
 except storage.StorageError as exc: raise HTTPException(503,str(exc))
@app.get('/api/jobs/{job_id}/download')
def download(job_id:str):
 j=JOBS.get(job_id)
 if j and j.get('status')=='complete' and j.get('object_key'):
  key=j['object_key']
 else:
  try: episode=storage.get_episode(job_id)
  except storage.StorageError as exc: raise HTTPException(503,str(exc))
  if not episode: raise HTTPException(404,'Validated MP4 not available')
  key=episode['video_key']
 try: return RedirectResponse(storage.signed_url(key,download_name=f'BrainLattice-{job_id}.mp4'))
 except storage.StorageError as exc: raise HTTPException(503,str(exc))
