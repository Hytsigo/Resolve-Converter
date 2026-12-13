import os, subprocess as sp, tempfile, time
from pathlib import Path

def wait(fn, timeout=90):
    start=time.monotonic()
    while not fn():
        failed=e.db.execute("SELECT info FROM jobs WHERE status='Error'").fetchone()
        if failed: raise RuntimeError(failed[0])
        if time.monotonic()-start>timeout:
            raise TimeoutError([tuple(r) for r in e.db.execute('SELECT status,info FROM jobs')])
        time.sleep(.2)

with tempfile.TemporaryDirectory() as d:
    os.environ.update(RC_ROOT=d+'/media',RC_STATE=d+'/state')
    import engine as e
    sample=Path(d)/'original.mp4'
    sp.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=s=640x360:r=30',
            '-f','lavfi','-i','sine=frequency=440','-t','1','-c:v','libx264','-c:a','aac',str(sample)],check=True)
    src=e.IN/'Boda'/'Día 1'/'test.MOV'
    src.parent.mkdir(parents=True)
    sp.run(['ffmpeg','-v','error','-i',str(sample),'-c','copy',str(src)],check=True)
    proc=[sp.Popen(['/usr/bin/python3',e.__file__,*args]) for args in [[],['--watch']]]
    try:
        def job(): return e.db.execute('SELECT * FROM jobs ORDER BY id DESC LIMIT 1').fetchone()
        wait(lambda: job() and job()['status']=='Listo')
        assert e.probe(Path(job()['dest']))['v']['profile']=='DNXHR SQ'
        assert Path(job()['dest'])==e.READY/'Boda/Día 1/test_SQ.mov'
        assert not e.enqueue([e.retry_plan(job())])
        album=Path(d)/'Viaje'
        for name in ('Cámara A','Cámara B'):
            (album/name).mkdir(parents=True)
            os.link(sample,album/name/'clip.mp4')
        plans=[e.plan(p,'sq',relative=r) for p,r in e.selection([album])]
        assert e.enqueue(plans)==2
        wait(lambda: job()['status']=='Listo')
        for name in ('Cámara A','Cámara B'):
            assert (e.READY/'Viaje'/name/'clip_SQ.mov').is_file()
        assert not (e.READY/'clip_SQ.mov').exists()
        assert e.enqueue(plans)==0
        print('Carpetas manuales, nombres repetidos y subcarpetas OK',flush=True)
        print('Entrada, DNxHR SQ y duplicados OK',flush=True)
        long=Path(d)/'long.mp4'
        sp.run(['ffmpeg','-v','error','-stream_loop','59','-i',str(sample),'-an','-c:v','copy',str(long)],check=True)
        e.enqueue([e.plan(long,'hevc')])
        wait(lambda: job()['progress']>.001)
        e.update(job()['id'],status='Pausado')
        time.sleep(1)
        q=job()['progress']
        time.sleep(1)
        assert job()['progress']==q
        e.update(job()['id'],status='Convirtiendo')
        wait(lambda:job()['progress']>q)
        e.update(job()['id'],status='Cancelar')
        wait(lambda:job()['status']=='Cancelado')
        print('Pausa, reanudación y cancelación OK',flush=True)
        short=Path(d)/'clip.mp4'
        sp.run(['ffmpeg','-v','error','-i',str(src),'-vf','scale=640:360','-c:v','libx264','-c:a','aac',str(short)],check=True)
        e.enqueue([e.plan(short,k,'Proyecto') for k in e.PROFILES])
        wait(lambda:job()['status'] in ('Listo','Error'))
        for r in e.db.execute('SELECT * FROM jobs WHERE project="Proyecto"'):
            assert r['status']=='Listo',dict(r)
            print(r['profile'],e.probe(Path(r['dest']))['v']['codec_name'])
    finally:
        for p in proc: p.terminate(); p.wait()
