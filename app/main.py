import os, json, time, uuid, subprocess, shutil, threading, hmac, hashlib
from pathlib import Path
from urllib.parse import urlparse, parse_qs
import requests
from fastapi import FastAPI, HTTPException, BackgroundTasks, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response, RedirectResponse
import base64, binascii, secrets
from pydantic import BaseModel, Field
from app.youtube_package import volcano_youtube_package
from app.script_pipeline import make_script_plan
from app import storage

ROOT=Path(__file__).resolve().parent.parent
OUT=ROOT/'output'; OUT.mkdir(exist_ok=True)
API=os.getenv('AGNES_API_BASE','https://apihub.agnes-ai.com').rstrip('/'); MODEL='agnes-video-2.5-flash'
app=FastAPI(title='BrainLattice Animation Studio',version='0.3.1')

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
JOBS={}; LOCK=threading.Lock()

class ScriptJobRequest(BaseModel):
 title:str=Field(default="",max_length=140)
 script:str=Field(min_length=1,max_length=12000)

class WorkerProgressRequest(BaseModel):
 job_id:str=Field(min_length=8,max_length=80)
 status:str=Field(default="rendering")
 progress:int=Field(default=0,ge=0,le=99)
 message:str=Field(default="",max_length=500)
 error:str=Field(default="",max_length=700)

def authorize_worker(request:Request):
 supplied=request.headers.get("x-bl-worker-token","")
 expected=os.getenv("BRAINLATTICE_STORAGE_TOKEN","").strip()
 if len(expected)<48 or len(supplied)<48 or not hmac.compare_digest(supplied,expected):
  raise HTTPException(401,"Free render worker is not authenticated")
NARRATION=[
"A volcano can look peaceful while pressure is building underneath. What is happening below the surface?",
"Deep underground, melted rock is called magma. It can rise through cracks in Earth's crust.",
"Magma may collect in an underground space called a magma chamber.",
"As magma rises, dissolved gases form bubbles that grow as pressure drops, just like fizzy soda.",
"Those expanding bubbles help push magma upward. Pressure can build until magma breaks through the rock.",
"When magma reaches the surface, it is called lava. Ash and hot gases may escape too, so people must stay far away.",
"As lava cools, it becomes solid rock. But why do some volcanoes explode while others ooze? Pip will investigate next."
]
CAPTIONS=[(0,8,'A peaceful mountain… with a powerful secret.'),(8,18,'Melted underground rock is called MAGMA.'),(18,26,'Magma can collect in a MAGMA CHAMBER.'),(26,38,'Gas bubbles grow as pressure drops.'),(38,50,'Expanding gas helps push magma upward.'),(50,61,'At the surface, magma becomes LAVA.'),(61,70,'Why do some volcanoes explode while others ooze?')]
class Scene(BaseModel):
 prompt:str=Field(min_length=20,max_length=1800)
 seconds:int=Field(default=10,ge=4,le=12)
class Project(BaseModel):
 title:str='Why Do Volcanoes Erupt?'
 scenes:list[Scene]=Field(min_length=6,max_length=10)
DEFAULT=Project(scenes=[
 Scene(prompt='A small cute orange fox explorer named Pip, large expressive eyes, brown aviator goggles on forehead, teal backpack, stands on a dramatic volcanic ridge at sunrise. Wind moves fur and grass, Pip looks into camera then points toward the volcano. Cinematic family 3D animated feature, detailed environment, smooth dolly-in, volumetric light, continuous natural character motion, no text.'),
 Scene(prompt='The same small orange fox Pip, same face, orange fur, brown aviator goggles and teal backpack, descends into a glowing underground cavern. Molten rock flows in channels, heat shimmer, sparks, tracking camera, cinematic 3D family adventure, expressive motion, no text.'),
 Scene(prompt='Pip watches glowing molten magma rise through layers of dark rock in a vast underground chamber. Keep Pip visually identical. Curious expression, camera cranes upward following magma, cinematic volumetric lighting, detailed 3D animation, no text.'),
 Scene(prompt='Inside a huge underground magma chamber, gas bubbles expand inside glowing orange magma. The same Pip stands safely on a rocky ledge observing, expressive reaction, camera slowly pushes in, polished cinematic 3D family animation, no text.'),
 Scene(prompt='Magma rises inside the volcano conduit, gas bubbles grow larger and pressure builds. Same Pip runs toward a safe tunnel as small rocks tremble, dynamic tracking camera, child-friendly cinematic 3D animation, no text.'),
 Scene(prompt='A volcano erupts in a spectacular distant wide shot, glowing lava fountains and ash plume against twilight sky. Same Pip watches from a protected hill, dramatic camera pullback, cinematic family 3D animation, no text.'),
 Scene(prompt='After the eruption, lava cools into dark new rock under a beautiful sunrise. The same Pip explores safely and discovers a mysterious pattern of cracks glowing beneath the new rock, curious expression, camera pushes toward the clue to set up the next episode, cinematic family 3D animated film, no text.')
])
def headers():
 key=os.getenv('AGNES_API_KEY','').strip()
 if not key: raise RuntimeError('AGNES_API_KEY is not configured on the server')
 # HTTP header values must be Latin-1 encodable; catch copied ellipsis/masked placeholders safely.
 if not key.isascii() or any(ord(ch)<33 or ord(ch)>126 for ch in key):
  raise RuntimeError('AGNES_API_KEY is malformed: it contains an unsupported character or placeholder. Re-enter the complete API key in Render. Never paste the key into chat.')
 return {'Authorization':f'Bearer {key}','Content-Type':'application/json'}
def run(cmd): return subprocess.run(cmd,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
def poll(video_id,timeout=1800):
 deadline=time.time()+timeout
 delay=8
 while time.time()<deadline:
  try:
   r=requests.get(f'{API}/agnesapi',params={'video_id':video_id,'model_name':MODEL},headers=headers(),timeout=45)
   if r.status_code in (408,429,500,502,503,504,520,522,524):
    time.sleep(min(delay,60)); delay=min(delay*1.7,60); continue
   r.raise_for_status(); d=r.json(); status=(d.get('status') or '').lower()
   if status=='completed':
    url=d.get('url') or d.get('video_url') or (d.get('data') or {}).get('url')
    if url and urlparse(url).scheme=='https': return url
    raise RuntimeError('Agnes completed without a secure video URL')
   if status=='failed': raise RuntimeError('Agnes generation failed: '+str(d.get('error') or d)[:700])
   time.sleep(12); delay=8
  except requests.RequestException:
   time.sleep(min(delay,60)); delay=min(delay*1.7,60)
 raise TimeoutError('Timed out waiting for video generation')

def srt_time(t):
 ms=int(t*1000); h,rem=divmod(ms,3600000); m,rem=divmod(rem,60000); s,ms=divmod(rem,1000)
 return f'{h:02}:{m:02}:{s:02},{ms:03}'
def create_audio(work,duration):
 voice=work/'narration.mp3'; script=' '.join(NARRATION)
 run(['edge-tts','--voice','en-US-AvaNeural','--rate','+5%','--text',script,'--write-media',str(voice)])
 srt=work/'captions.srt'
 with srt.open('w',encoding='utf-8') as f:
  for i,(a,b,caption) in enumerate(CAPTIONS,1): f.write(f'{i}\n{srt_time(a)} --> {srt_time(min(b,duration))}\n{caption}\n\n')
 music=work/'ambient.wav'
 run(['ffmpeg','-y','-f','lavfi','-i',f'sine=frequency=110:sample_rate=44100:duration={duration}','-f','lavfi','-i',f'sine=frequency=164.81:sample_rate=44100:duration={duration}','-filter_complex','[0:a]volume=0.035,afade=t=in:st=0:d=3,afade=t=out:st=68:d=4[a0];[1:a]volume=0.018,afade=t=in:st=0:d=4,afade=t=out:st=68:d=4[a1];[a0][a1]amix=inputs=2:duration=longest,lowpass=f=700[out]','-map','[out]','-t',str(duration),str(music)])
 return voice,music,srt
def run_job(job_id,project):
 job=JOBS[job_id]; work=OUT/job_id; work.mkdir(exist_ok=True); clips=[]
 try:
  total=sum(s.seconds for s in project.scenes)
  if total<60: raise RuntimeError(f'Project duration {total}s is below 60 seconds')
  for i,scene in enumerate(project.scenes,1):
   job.update(status='generating',progress=round((i-1)/len(project.scenes)*70),message=f'Generating scene {i}/{len(project.scenes)}')
   payload={'model':MODEL,'prompt':scene.prompt,'mode':'text','seconds':str(scene.seconds),'size':'720P','aspect_ratio':'9:16'}
   r=None
   for attempt in range(5):
    r=requests.post(f'{API}/v1/videos',headers=headers(),json=payload,timeout=90)
    if r.status_code==503 and 'video_queue_full' in r.text:
     if attempt==4: raise RuntimeError('Agnes free queue remained full after 5 safe attempts; no scene was created. You can retry later.')
     wait_seconds=(15,30,60,120)[attempt]
     job.update(status='waiting_for_provider',progress=round((i-1)/len(project.scenes)*70),message=f'Agnes free queue is full. Safe retry {attempt+2}/5 in {wait_seconds}s; no scene has been created.')
     time.sleep(wait_seconds)
     continue
    if r.status_code in (408,429,500,502,503,504,520,522,524):
     raise RuntimeError(f'Agnes returned HTTP {r.status_code}; stopping to avoid duplicate scene requests. Check provider status before retrying.')
    break
   if r is None: raise RuntimeError('Agnes request returned no response')
   r.raise_for_status(); task=r.json(); vid=task.get('video_id') or task.get('id') or task.get('task_id') or (task.get('data') or {}).get('video_id')
   if not vid: raise RuntimeError('No video_id in provider response')
   url=poll(vid)
   if urlparse(url).scheme!='https': raise RuntimeError('Unsafe provider video URL')
   path=work/f'scene_{i:02}.mp4'
   with requests.get(url,stream=True,timeout=180) as resp:
    resp.raise_for_status()
    with path.open('wb') as f:
     for chunk in resp.iter_content(1024*1024):
      if chunk:f.write(chunk)
   if path.stat().st_size<100000: raise RuntimeError(f'Scene {i} file unexpectedly small')
   clips.append(path)
  job.update(status='assembling',progress=74,message='Normalizing and joining scenes')
  normalized=[]
  for i,p in enumerate(clips,1):
   n=work/f'norm_{i:02}.mp4'
   run(['ffmpeg','-y','-i',str(p),'-vf','scale=1080:1920:flags=lanczos,fps=24,setsar=1','-c:v','libx264','-preset','veryfast','-crf','20','-an','-pix_fmt','yuv420p','-movflags','+faststart',str(n)]); normalized.append(n)
  listing=work/'concat.txt'; listing.write_text(''.join(f"file '{p.as_posix()}'\n" for p in normalized))
  silent=work/'picture.mp4'; run(['ffmpeg','-y','-f','concat','-safe','0','-i',str(listing),'-c','copy','-movflags','+faststart',str(silent)])
  probe=subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','json',str(silent)],check=True,capture_output=True,text=True); duration=float(json.loads(probe.stdout)['format']['duration'])
  job.update(status='audio',progress=80,message='Creating English narration, timed captions and ambient audio')
  voice,music,srt=create_audio(work,duration); final=OUT/f'{job_id}_brainlattice.mp4'; sub=str(srt).replace('\\','/').replace(':','\\:')
  vp=subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','json',str(voice)],check=True,capture_output=True,text=True)
  voice_duration=float(json.loads(vp.stdout)['format']['duration'])
  tempo=max(0.85,min(1.25,voice_duration/max(duration-0.5,1)))
  run(['ffmpeg','-y','-i',str(silent),'-i',str(voice),'-i',str(music),'-vf',f"subtitles='{sub}':force_style='FontName=DejaVu Sans,FontSize=18,Bold=1,Outline=2,Shadow=1,Alignment=2,MarginV=150'",'-filter_complex',f'[1:a]atempo={tempo:.4f},volume=1.0,apad=pad_dur=2[voice];[2:a]volume=0.20[bed];[voice][bed]amix=inputs=2:duration=first:dropout_transition=2[a]','-map','0:v:0','-map','[a]','-c:v','libx264','-preset','veryfast','-crf','20','-c:a','aac','-b:a','192k','-t',str(duration),'-pix_fmt','yuv420p','-movflags','+faststart',str(final)])
  job.update(status='validating',progress=95,message='Checking duration, resolution, video, audio and subtitles')
  check=subprocess.run(['ffprobe','-v','error','-show_entries','format=duration:stream=codec_type,codec_name,width,height','-of','json',str(final)],check=True,capture_output=True,text=True); info=json.loads(check.stdout); duration=float(info['format']['duration']); streams=info['streams']; v=next(s for s in streams if s.get('codec_type')=='video'); a=next(s for s in streams if s.get('codec_type')=='audio')
  if duration<60 or v.get('width')!=1080 or v.get('height')!=1920 or a.get('codec_name')!='aac': raise RuntimeError(f'Validation failed: {duration:.1f}s {v.get("width")}x{v.get("height")} audio={a.get("codec_name")}')
  if not srt.exists() or voice.stat().st_size<10000: raise RuntimeError('Narration or subtitle validation failed')
  manifest=storage.store_episode(final,{'id':job_id,'title':project.title,'duration':round(duration,2),'width':1080,'height':1920,'fps':24,'video_codec':'h264','audio_codec':'aac','subtitles':True,'validated':True})
  job.update(status='complete',progress=100,message='MP4 passed technical checks and was saved to the private episode library',file=str(final),object_key=manifest['video_key'],duration=round(duration,2),width=1080,height=1920,audio=True,subtitles=True)
 except Exception as e: job.update(status='failed',message=str(e)[:1000])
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
@app.get('/api/projects/volcano/youtube-package')
def volcano_package():
 return volcano_youtube_package()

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
 return {'job':{'id':job['id'],'title':job['title'],'plan':job['plan'],'attempt':job.get('attempt',1)}}

@app.post('/api/worker/progress')
def worker_progress(payload:WorkerProgressRequest,request:Request):
 authorize_worker(request)
 try:
  current=storage.get_script_job(payload.job_id)
  if not current: raise HTTPException(404,'Script job not found')
  if current.get('status') not in ('rendering','uploading'):
   raise HTTPException(409,'Script job is not assigned to an active worker')
  if payload.status not in ('rendering','uploading','failed'):
   raise HTTPException(422,'Unsupported worker progress state')
  updated=storage.update_script_job(payload.job_id,status=payload.status,progress=payload.progress,message=payload.message,error=payload.error or None)
 except storage.StorageError as exc: raise HTTPException(503,str(exc))
 return {'job_id':payload.job_id,'status':updated['status'],'progress':updated['progress']}

@app.post('/api/worker/complete')
def worker_complete(payload:WorkerProgressRequest,request:Request):
 authorize_worker(request)
 try:
  episode=storage.get_episode(payload.job_id)
  if not episode or episode.get('validated') is not True:
   raise HTTPException(409,'A validated MP4 must be uploaded to the private library before completion.')
  updated=storage.update_script_job(
   payload.job_id,status='complete',progress=100,message='Validated MP4 saved in the private episode library.',
   duration=episode.get('duration'),width=episode.get('width'),height=episode.get('height'),fps=episode.get('fps'),
   episode_id=payload.job_id
  )
 except storage.StorageError as exc: raise HTTPException(503,str(exc))
 return {'job_id':payload.job_id,'status':updated['status'],'duration':updated.get('duration'),'stream_url':f'/api/episodes/{payload.job_id}/stream'}

@app.post('/api/worker/fail')
def worker_fail(payload:WorkerProgressRequest,request:Request):
 authorize_worker(request)
 try:
  updated=storage.update_script_job(payload.job_id,status='failed',progress=payload.progress,message='The free render worker stopped this job.',error=payload.error or payload.message or 'Unknown render error')
 except storage.StorageError as exc: raise HTTPException(503,str(exc))
 return {'job_id':payload.job_id,'status':updated['status'],'error':updated.get('error')}

@app.post('/api/projects/volcano')
def create_volcano(background:BackgroundTasks):
 if os.getenv('AGNES_ALLOW_BILLABLE','').lower()!='true':raise HTTPException(503,'The current Agnes video backend is disabled because it may consume paid credits. No generation request was sent.')
 if not storage.is_configured():raise HTTPException(503,'Private persistent episode storage is not configured. The site will not create a video that could disappear after a Render restart.')
 if not os.getenv('AGNES_API_KEY'):raise HTTPException(503,'Private Agnes API key is not configured on server')
 missing=[x for x in ('ffmpeg','ffprobe','edge-tts') if not shutil.which(x)]
 if missing:raise HTTPException(503,'Missing server dependencies: '+', '.join(missing))
 with LOCK:
  if any(j.get('status') not in ('complete','failed') for j in JOBS.values()):raise HTTPException(409,'A production job is already running')
  job_id=str(uuid.uuid4()); JOBS[job_id]={'status':'queued','progress':0,'message':'Queued','file':None}
 background.add_task(run_job,job_id,DEFAULT);return {'job_id':job_id,'status':'queued'}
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
