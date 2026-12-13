import json, os, shutil, signal, sqlite3, subprocess as sp, tempfile, time
from fractions import Fraction
from pathlib import Path

def media_root():
    if os.getenv('RC_ROOT'):
        return Path(os.environ['RC_ROOT']).expanduser().absolute()
    previous = Path.home()/'Vídeos/Resolve'
    if (previous/'Entrada').is_dir():
        return previous
    if shutil.which('xdg-user-dir'):
        path = Path(sp.run(['xdg-user-dir','VIDEOS'],capture_output=True,text=True).stdout.strip())
        if path.is_absolute() and path != Path.home():
            return path/'Resolve'
    return Path.home()/'Videos/Resolve'

ROOT = media_root()
IN, READY, FINAL = [ROOT/n for n in ('Entrada','Listos','Exportados')]
STATE = Path(os.getenv('RC_STATE', Path.home()/'.local/state/resolve-converter'))
for folder in (IN, READY, FINAL, STATE):
    folder.mkdir(parents=True, exist_ok=True)
EXT = {'.mov','.mp4','.m4v','.mkv','.avi','.mxf','.webm','.mts','.m2ts'}
EDIT = {'sq':'Equilibrado · DNxHR SQ','lb':'Ligero · DNxHR LB','hq':'Alta calidad · DNxHR HQ','hqx':'10 bits · DNxHR HQX'}
EXPORT = {'avc':'MP4 · H.264 · original','hevc':'MP4 · H.265 · original','fullhd':'MP4 · H.264 · hasta 1080p','youtube':'YouTube · H.264','instagram':'Instagram · 1080 × 1920','tiktok':'TikTok · 1080 × 1920','whatsapp':'WhatsApp · hasta 720p'}
PROFILES = EDIT | EXPORT
RESERVE = 5*1024**3

def connect():
    c = sqlite3.connect(STATE/'jobs.sqlite', timeout=10, isolation_level=None)
    c.row_factory = sqlite3.Row
    return c

db = connect()
db.executescript('''PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY,v TEXT);
CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY,src TEXT,stamp TEXT,profile TEXT,project TEXT,
 dest TEXT,status TEXT DEFAULT 'En cola',progress REAL DEFAULT 0,eta INTEGER DEFAULT 0,
 info TEXT DEFAULT '',size INTEGER DEFAULT 0,signature TEXT DEFAULT '',batch TEXT,created INTEGER DEFAULT(unixepoch()));
CREATE TABLE IF NOT EXISTS seen(src TEXT PRIMARY KEY, stamp TEXT);
''')

def setting(key, default='1'):
    row = db.execute('SELECT v FROM settings WHERE k=?',(key,)).fetchone()
    return row[0] if row else default

def setopt(key, value):
    db.execute('INSERT OR REPLACE INTO settings VALUES(?,?)',(key,str(value)))

def stamp(p):
    st = p.stat()
    return f'{st.st_dev}:{st.st_ino}:{st.st_size}:{st.st_mtime_ns}'

def videos(path):
    if path.is_file():
        if path.suffix.lower() in EXT:
            yield path.resolve()
        return
    for base, dirs, files in os.walk(path):
        dirs[:] = sorted(d for d in dirs if not d.startswith('.') and not (Path(base)==ROOT and d in ('Listos','Exportados')))
        for name in sorted(files):
            p = Path(base)/name
            if not name.startswith('.') and not p.is_symlink() and p.suffix.lower() in EXT and p.is_file():
                yield p.resolve()

def selection(paths):
    """Relativiza desde el padre de la carpeta elegida o desde Entrada."""
    seen = set()
    for path in paths:
        path = path.resolve()
        for p in videos(path):
            if p in seen:
                continue
            seen.add(p)
            if p.is_relative_to(IN.resolve()):
                relative = p.parent.relative_to(IN.resolve())
            elif path.is_dir():
                relative = p.parent.relative_to(path.parent)
            else:
                relative = Path()
            yield p,relative

def probe(p):
    res = sp.run(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(p)],capture_output=True,timeout=60)
    if res.returncode:
        raise ValueError('No se pudo leer el vídeo: '+res.stderr.decode(errors='replace')[:200])
    data = json.loads(res.stdout)
    streams = data['streams']
    v = next((s for s in streams if s['codec_type']=='video' and not s['disposition']['attached_pic']),None)
    if not v:
        raise ValueError('Sin pista de vídeo')
    audio = [s for s in streams if s['codec_type']=='audio']
    w,h = v['width'],v['height']
    if any(abs(int(s.get('rotation',0)))%180==90 for s in v.get('side_data_list',[])):
        w,h = h,w
    nominal = v['r_frame_rate']
    avg = v['avg_frame_rate']
    rate = Fraction(nominal if nominal not in ('0/0','0/1') else avg)
    if avg != '0/0' and (rate>120 or rate>Fraction(avg)*1.2):
        rate = min(map(Fraction,('24','25','30','48','50','60','120','24000/1001','30000/1001','60000/1001')),key=lambda x:abs(x-Fraction(avg)))
    duration = float(data['format'].get('duration',v.get('duration',0)))
    if duration<=0 or rate<=0:
        raise ValueError('Duración o frecuencia desconocida')
    hdr = v.get('color_transfer') in ('smpte2084','arib-std-b67')
    deep = hdr or any(n in v.get('pix_fmt','') for n in ('10','12','16'))
    channels = sum(a.get('channels',0) for a in audio)
    return dict(v=v,a=audio,w=w,h=h,fps=rate,seconds=duration,hdr=hdr,deep=deep,channels=channels)

def output_base(profile, project):
    if project and (project in ('.','..','Entrada','Listos','Exportados') or '/' in project or project.startswith('.')):
        raise ValueError('Nombre de proyecto no válido')
    if project:
        return ROOT/project/('Convertidos' if profile in EDIT else 'Exportados')
    return READY if profile in EDIT else FINAL

def check_folder(folder,base):
    if '..' in folder.parts or not folder.is_relative_to(base) or not folder.is_relative_to(ROOT):
        raise ValueError('Destino no permitido')
    if any(p.is_symlink() for p in (folder,*folder.parents) if p.is_relative_to(ROOT) and p!=ROOT):
        raise ValueError('Se detectó un enlace simbólico en el destino')

def plan(p, profile, project='',relative=Path()):
    before = stamp(p)
    m = probe(p)
    if before != stamp(p):
        raise ValueError('El archivo todavía está cambiando')
    if profile=='sq' and m['deep']:
        profile='hqx'
    if m['hdr'] and profile not in ('hqx','hevc'):
        raise ValueError('HDR: usa HQX o H.265 de 10 bits para conservar el rango dinámico')
    edit = profile in EDIT
    base = output_base(profile, project)
    folder = base/relative
    check_folder(folder,base)
    w,h,f = m['w'],m['h'],m['fps']
    bpp = {'lb':0.74,'sq':2.34,'hq':3.55,'hqx':3.55}.get(profile,0.12)
    size = int((max(w,320)*max(h,180)*float(f)*bpp/8 + 144000*m['channels'])*m['seconds']*1.08)
    desc = f"{w}×{h} · {float(f):.2f} fps · {m['seconds']:.1f} s · {m['channels']} canales"
    if m['deep']:
        desc += ' · HDR' if m['hdr'] else ' · 10+ bits'
    dest = folder/(p.stem+'_'+profile.upper()+('.mov' if edit else '.mp4'))
    return (str(p),before,profile,project,str(dest),desc,size)

def retry_plan(j):
    p = Path(j['src'])
    if j['dest']:
        relative = Path(j['dest']).parent.relative_to(output_base(j['profile'],j['project']))
    else:
        relative = p.parent.relative_to(IN.resolve()) if p.is_relative_to(IN.resolve()) else Path()
    return plan(p,j['profile'],j['project'],relative)

def enqueue(plans):
    batch = str(time.time_ns())
    count = 0
    db.execute('BEGIN IMMEDIATE')
    try:
        for item in plans:
            old = db.execute("SELECT status,dest FROM jobs WHERE src=? AND stamp=? AND profile=? AND project=? AND status NOT IN ('Cancelado','Error','Papelera')",item[:4])
            if any(Path(r['dest']).parent==Path(item[4]).parent and (r['status']!='Listo' or Path(r['dest']).exists()) for r in old):
                continue
            db.execute('INSERT INTO jobs(src,stamp,profile,project,dest,info,size,batch) VALUES(?,?,?,?,?,?,?,?)',(*item,batch))
            count += 1
        db.commit()
    except Exception:
        db.rollback()
        raise
    return count

def options(m, profile):
    v = m['v']
    args = ['-map',f"0:{v['index']}",'-map','0:a?','-map_metadata','-1','-map_chapters','-1']
    filters = [f"fps={m['fps']}"]
    if profile in EDIT:
        if min(m['w'],m['h'])<108 or max(m['w'],m['h'])<256:
            raise ValueError('Resolución demasiado pequeña para DNxHR')
        filters.append('pad=ceil(iw/2)*2:ceil(ih/2)*2')
        args += ['-c:v','dnxhd','-profile:v','dnxhr_'+profile,'-pix_fmt','yuv422p10le' if profile=='hqx' else 'yuv422p','-c:a','pcm_s16le']
    else:
        hevc = profile=='hevc'
        if profile in ('instagram','tiktok'):
            filters += ['scale=1080:1920:force_original_aspect_ratio=decrease:force_divisible_by=2','pad=1080:1920:(ow-iw)/2:(oh-ih)/2']
        elif profile in ('whatsapp','fullhd'):
            width,height=(1280,720) if profile=='whatsapp' else (1920,1080)
            if m['h']>m['w']:
                width,height=height,width
            filters.append(f"scale={min(width,m['w'])}:{min(height,m['h'])}:force_original_aspect_ratio=decrease:force_divisible_by=2")
            if profile=='whatsapp' and m['fps']>30:
                filters[0]='fps=30'
        else:
            filters.append('pad=ceil(iw/2)*2:ceil(ih/2)*2')
        args += ['-c:v','libx265' if hevc else 'libx264','-preset','fast','-crf',{'youtube':'17','whatsapp':'25','hevc':'21'}.get(profile,'19'),'-pix_fmt','yuv420p10le' if hevc and m['deep'] else 'yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart']
        if hevc:
            args += ['-tag:v','hvc1']
    for key,flag in [('color_primaries','-color_primaries'),('color_transfer','-color_trc'),('color_space','-colorspace')]:
        if v.get(key) not in (None,'unknown','reserved'):
            args.extend([flag,v[key]])
    return args + ['-ar','48000','-vf',','.join(filters)]

def launch_resolve():
    """Open the desktop entry using GIO, regardless of the user's app menu."""
    from gi.repository import Gio, GLib
    try:
        for entry in Gio.AppInfo.get_all():
            if entry.get_id() == 'com.blackmagicdesign.resolve.desktop':
                return entry.launch([], None)
    except GLib.Error:
        return False
    return False

def notify(text):
    if 'RC_STATE' not in os.environ:
        try:
            sp.run(['notify-send','-a','Resolve Converter','-i','video-x-generic','Resolve Converter',text],timeout=8,check=False)
        except (OSError,sp.TimeoutExpired):
            pass

def update(i, **fields):
    db.execute('UPDATE jobs SET '+','.join(k+'=?' for k in fields)+' WHERE id=?',(*fields.values(),i))

class Cancelled(Exception): pass

def process(cmd, i, duration, verify=False):
    with tempfile.TemporaryFile() as err:
        child = sp.Popen(cmd,stdout=sp.PIPE,stderr=err)
        os.set_blocking(child.stdout.fileno(),False)
        paused = False
        buf = b''
        try:
            while child.poll() is None:
                status = db.execute('SELECT status FROM jobs WHERE id=?',(i,)).fetchone()[0]
                if status in ('Cancelar','Cancelado'):
                    raise Cancelled
                if paused != (status=='Pausado'):
                    paused = not paused
                    child.send_signal(signal.SIGSTOP if paused else signal.SIGCONT)
                if shutil.disk_usage(ROOT).free < RESERVE and not verify:
                    raise ValueError('Espacio insuficiente: reserva de 5 GiB')
                buf += child.stdout.read() or b''
                while b'progress=' in buf and b'\n' in buf.split(b'progress=',1)[1]:
                    chunk,rest = buf.split(b'progress=',1)
                    buf = rest.split(b'\n',1)[1]
                    values = dict(x.split('=',1) for x in chunk.decode().splitlines() if '=' in x)
                    try:
                        sec = float(values['out_time_us'])/1e6
                        speed = float(values['speed'].strip(' x'))
                    except (ValueError,KeyError):
                        continue
                    frac = min(1,max(0,sec/duration))
                    update(i,progress=(.9+.1*frac if verify else .9*frac),eta=int(max(0,duration-sec)/max(.01,speed)))
                time.sleep(.3)
            if child.returncode:
                err.seek(max(0,err.tell()-1000))
                raise ValueError(err.read(1000).decode(errors='replace').strip() or 'FFmpeg terminó con error')
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
            child.stdout.close()

def convert(j):
    i,p,profile = j['id'], Path(j['src']),j['profile']
    dest = Path(j['dest'])
    check_folder(dest.parent,output_base(profile,j['project']))
    dest.parent.mkdir(parents=True,exist_ok=True)
    if stamp(p)!=j['stamp']:
        raise ValueError('El original cambió. Vuelve a seleccionarlo.')
    if shutil.disk_usage(dest.parent).free < j['size']+RESERVE:
        raise ValueError('Falta espacio para la conversión y 5 GiB de reserva')
    m = probe(p)
    eco = setting('eco')=='1'
    base = ['ffmpeg','-hide_banner','-nostdin','-v','error','-xerror','-progress','pipe:1']
    if eco:
        cpus = sorted(os.sched_getaffinity(0))
        base = ['nice','-n','12','taskset','-c',','.join(map(str,cpus[:max(1,len(cpus)//2)]))]+base
    tmp = dest.parent/f'.rc-{i}-{j["batch"]}.part{dest.suffix}'
    tmp.unlink(missing_ok=True)
    try:
        process(base+['-n','-i',str(p)]+options(m,profile)+[str(tmp)],i,m['seconds'])
        db.execute("UPDATE jobs SET status='Verificando',progress=.9 WHERE id=? AND status='Convirtiendo'",(i,))
        out = probe(tmp)
        if abs(out['seconds']-m['seconds'])>max(.25,2/float(m['fps'])) or out['channels']!=m['channels'] or len(out['a'])!=len(m['a']):
            raise ValueError('La duración o las pistas no coinciden')
        process(base+['-i',str(tmp),'-map','0:v:0','-map','0:a?','-f','null','-'],i,out['seconds'],True)
        if stamp(p)!=j['stamp']:
            raise ValueError('El original cambió durante la conversión')
        if db.execute('SELECT status FROM jobs WHERE id=?',(i,)).fetchone()[0] in ('Cancelar','Cancelado'):
            raise Cancelled
        target = dest
        for n in range(2,10002):
            try:
                os.link(tmp,target)
                break
            except FileExistsError:
                target = dest.with_stem(f'{dest.stem}_{n}')
        else:
            raise ValueError('Demasiados archivos con ese nombre')
        update(i,status='Listo',dest=str(target),progress=1,eta=0,size=target.stat().st_size,signature=stamp(target))
    finally:
        tmp.unlink(missing_ok=True)

def watch():
    stable = {}
    while True:
        if setting('watch')=='1':
            for p,relative in selection([IN]):
                try:
                    key = stamp(p)
                    if db.execute('SELECT 1 FROM seen WHERE src=? AND stamp=?',(str(p),key)).fetchone():
                        continue
                    if stable.get(p)!=key:
                        stable[p]=key
                        continue
                    handles = sp.run(['lsof','-Fa','--',str(p)],capture_output=True,timeout=8)
                    if any(s in (b'aw',b'au') for s in handles.stdout.splitlines()):
                        continue
                    try:
                        enqueue([plan(p,setting('auto','sq'),relative=relative)])
                    except Exception as e:
                        db.execute("INSERT INTO jobs(src,stamp,profile,project,dest,info,status) VALUES(?,?,?,'','',?,'Error')",(str(p),key,setting('auto','sq'),str(e)))
                        notify('Error de lectura: '+p.name)
                    db.execute('INSERT OR REPLACE INTO seen VALUES(?,?)',(str(p),key))
                    stable.pop(p,None)
                except (OSError, sp.TimeoutExpired):
                    continue
        time.sleep(8)

def worker():
    setopt('running',0)
    db.execute("UPDATE jobs SET status='En cola',progress=0,eta=0 WHERE status IN ('Convirtiendo','Verificando')")
    while True:
        db.execute("UPDATE jobs SET status='Cancelado' WHERE status='Cancelar'")
        j = db.execute("SELECT * FROM jobs WHERE status='En cola' ORDER BY id LIMIT 1").fetchone()
        if not j or not db.execute("UPDATE jobs SET status='Convirtiendo' WHERE id=? AND status='En cola'",(j['id'],)).rowcount:
            time.sleep(1)
            continue
        setopt('running',j['id'])
        try:
            convert(j)
        except Cancelled:
            update(j['id'],status='Cancelado',eta=0)
            continue
        except Exception as e:
            update(j['id'],status='Error',info=str(e),eta=0)
            notify('Error: '+Path(j['src']).name+' · '+str(e)[:140])
            continue
        finally:
            setopt('running',0)
        if not db.execute("SELECT 1 FROM jobs WHERE status='En cola'").fetchone():
            notify('Cola terminada. Revisa los resultados en Resolve Converter.')
            if setting('launch','0')=='1' and j['profile'] in EDIT:
                if not launch_resolve():
                    notify('Abre DaVinci Resolve manualmente desde el menú de aplicaciones.')

if __name__=='__main__':
    import sys
    (watch if '--watch' in sys.argv else worker)()
