import os, json, time, uuid, subprocess, shutil, threading
from pathlib import Path
from urllib.parse import urlparse
import requests
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
import base64, binascii, secrets
from pydantic import BaseModel, Field

ROOT=Path(__file__).resolve().parent.parent
OUT=ROOT/'output'; OUT.mkdir(exist_ok=True)
API=os.getenv('AGNES_API_BASE','https://apihub.agnes-ai.com').rstrip('/'); MODEL='agnes-video-2.5-flash'
app=FastAPI(title='BrainLattice Animation Studio',version='0.3.1')

@app.middleware("http")
async def require_studio_login(request, call_next):
 user=os.getenv("APP_USERNAME","").strip()
 password=os.getenv("APP_PASSWORD","")
 if not user or not password:
  return JSONResponse({"detail":"Studio access is not configured"},status_code=503)
 header=request.headers.get("authorization","")
 try:
  scheme, token=header.split(" ",1)
  if scheme.lower()!="basic": raise ValueError("wrong auth scheme")
  decoded=base64.b64decode(token,validate=True).decode("utf-8")
  supplied_user,supplied_password=decoded.split(":",1)
  valid=secrets.compare_digest(supplied_user,user) and secrets.compare_digest(supplied_password,password)
 except (ValueError,UnicodeDecodeError,binascii.Error):
  valid=False
 if not valid:
  return Response("Authentication required",status_code=401,headers={"WWW-Authenticate":'Basic realm="BrainLattice Studio", charset="UTF-8"'})
 return await call_next(request)
JOBS={}; LOCK=threading.Lock()
NARRATION=[
'What makes a volcano erupt? Come with Pip and look beneath Earths surface.',
'Deep underground, intense heat can melt rock. This melted rock is called magma. While it stays underground, it is magma, not lava.',
'Magma can be less dense than the solid rock around it, so it slowly rises through cracks in Earths crust.',
'It can collect in an underground space called a magma chamber.',
'Magma contains dissolved gases. As magma rises, pressure drops and gas bubbles grow, just like bubbles in fizzy soda.',
'Growing gas bubbles push magma upward. Trapped gas can build pressure until magma breaks through the rock.',
'When magma reaches the surface, we call it lava. Ash and hot gases may escape too, so people must stay far away.',
'As lava cools, it becomes solid rock. Over many eruptions, these layers can build a volcano higher and higher.',
'Now you know the secret: rising magma, expanding gas, and pressure can trigger an eruption. Follow CurioMind for more discoveries!'
]
CAPTIONS=[(0,8,'What happens underneath a volcano?'),(8,17,'Melted underground rock is called MAGMA.'),(17,25,'Magma can slowly move upward.'),(25,33,'It may collect in a MAGMA CHAMBER.'),(33,42,'Dissolved gases form growing bubbles.'),(42,50,'Pressure can push magma toward the surface.'),(50,58,'At the surface, magma is called LAVA.'),(58,67,'Cooling lava hardens into new rock.'),(67,72,'Follow CurioMind for more adventures!')]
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
 Scene(prompt='After the eruption, lava cools into dark new rock under a beautiful sunrise. The same Pip explores safely, smiles and waves goodbye, gentle crane shot, uplifting cinematic family 3D animated film, no text.')
])
def headers():
 key=os.getenv('AGNES_API_KEY','').strip()
 if not key: raise RuntimeError('AGNES_API_KEY is not configured on the server')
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
   payload={'model':MODEL,'prompt':scene.prompt,'mode':'text','seconds':scene.seconds,'size':'720P','aspect_ratio':'3:4'}
   r=None
   for attempt in range(5):
    r=requests.post(f'{API}/v1/videos',headers=headers(),json=payload,timeout=90)
    if r.status_code==503 and 'video_queue_full' in r.text: raise RuntimeError('Agnes free queue is full; no scene was created. Retry later.')
    if r.status_code in (408,429,500,502,503,504,520,522,524): time.sleep(min(8*(2**attempt),60)); continue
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
   run(['ffmpeg','-y','-i',str(p),'-vf','scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=24,setsar=1','-c:v','libx264','-preset','veryfast','-crf','20','-an','-pix_fmt','yuv420p','-movflags','+faststart',str(n)]); normalized.append(n)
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
  job.update(status='complete',progress=100,message='MP4 passed technical checks',file=str(final),duration=round(duration,2),width=1080,height=1920,audio=True,subtitles=True)
 except Exception as e: job.update(status='failed',message=str(e)[:1000])
@app.get('/',response_class=HTMLResponse)
def home():return (ROOT/'static/index.html').read_text(encoding='utf-8')
@app.get('/api/health')
def health():return {'ok':True,'ffmpeg':bool(shutil.which('ffmpeg')),'ffprobe':bool(shutil.which('ffprobe')),'edge_tts':bool(shutil.which('edge-tts')),'agnes_key_configured':bool(os.getenv('AGNES_API_KEY'))}
@app.post('/api/projects/volcano')
def create_volcano(background:BackgroundTasks):
 if not os.getenv('AGNES_API_KEY'):raise HTTPException(503,'Private Agnes API key is not configured on server')
 missing=[x for x in ('ffmpeg','ffprobe','edge-tts') if not shutil.which(x)]
 if missing:raise HTTPException(503,'Missing server dependencies: '+', '.join(missing))
 with LOCK:
  if any(j.get('status') not in ('complete','failed') for j in JOBS.values()):raise HTTPException(409,'A production job is already running')
  job_id=str(uuid.uuid4()); JOBS[job_id]={'status':'queued','progress':0,'message':'Queued','file':None}
 background.add_task(run_job,job_id,DEFAULT);return {'job_id':job_id,'status':'queued'}
@app.get('/api/jobs/{job_id}')
def job_status(job_id:str):
 if job_id not in JOBS:raise HTTPException(404,'Job not found')
 j=JOBS[job_id].copy(); j.pop('file',None)
 if JOBS[job_id].get('file'):j['download_url']=f'/api/jobs/{job_id}/download'
 return j
@app.get('/api/jobs/{job_id}/download')
def download(job_id:str):
 j=JOBS.get(job_id)
 if not j or j.get('status')!='complete' or not j.get('file'):raise HTTPException(404,'Validated MP4 not available')
 return FileResponse(j['file'],media_type='video/mp4',filename='BrainLattice-Volcano.mp4')
