import gi, threading, shutil, subprocess, sys
from pathlib import Path
gi.require_version('Gtk','4.0')
gi.require_version('Adw','1')
from gi.repository import Gtk, Adw, Gio, Gdk, GLib
import engine as e

def box(vertical=False, gap=10):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL, spacing=gap)

def label(text, style='body'):
    w = Gtk.Label(label=text,xalign=0,wrap=True)
    w.add_css_class(style)
    return w

def button(text, action, icon=None, css=None):
    b = Gtk.Button(valign=Gtk.Align.CENTER)
    if icon:
        b.set_icon_name(icon)
        b.set_tooltip_text(text)
    else:
        b.set_label(text)
    if css: b.add_css_class(css)
    b.connect('clicked',lambda *_: action())
    return b

def gb(size):
    return f'{size/1e9:.2f} GB' if size>=1e9 else f'{size/1e6:.1f} MB'

def duration(sec):
    return f'{sec//60}:{sec%60:02d}'

def open_path(p):
    subprocess.Popen(['gio','open',str(p)])

def group(parent,title=''):
    g=Adw.PreferencesGroup(title=title)
    parent.append(g)
    return g

def row(title,subtitle=''):
    return Adw.ActionRow(title=title,subtitle=subtitle,use_markup=False,title_lines=1,subtitle_lines=2)

class Window(Adw.ApplicationWindow):
    def __init__(self,app):
        super().__init__(application=app,title='Resolve Converter',default_width=850,default_height=760)
        self.overlay=Adw.ToastOverlay()
        self.set_content(self.overlay)
        view=Adw.ToolbarView()
        self.overlay.set_child(view)
        header=Adw.HeaderBar()
        header.pack_start(button('Carpeta Resolve',lambda:open_path(e.ROOT),'folder-open-symbolic'))
        header.pack_end(button('Ajustes',self.settings,'preferences-system-symbolic'))
        view.add_top_bar(header)
        scroller=Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        view.set_content(scroller)
        content=box(True,18)
        content.set_margin_top(18); content.set_margin_bottom(28)
        scroller.set_child(Adw.Clamp(child=content,maximum_size=790,tightening_threshold=620))
        top=box()
        top.append(Gtk.Image.new_from_icon_name('video-x-generic-symbolic'))
        title=label('Preparar vídeos','title-1'); title.set_hexpand(True)
        top.append(title)
        top.append(button('Abrir Resolve',self.launch_resolve))
        content.append(top)
        g=group(content)
        self.mode=Adw.ComboRow(title='Destino',model=Gtk.StringList.new(['Editar en Resolve · MOV','Compartir · MP4']))
        self.profile=Adw.ComboRow(title='Perfil')
        g.add(self.mode); g.add(self.profile)
        self.project=Adw.EntryRow(title='Proyecto (opcional)')
        g.add(self.project)
        self.hint=label('','dim-label'); content.append(self.hint)
        self.mode.connect('notify::selected',self.set_mode)
        self.set_mode()
        actions=box()
        for text,folder in [('Elegir vídeos',False),('Elegir carpeta',True)]:
            b=button(text,lambda f=folder:self.pick(f),css='suggested-action' if not folder else None)
            b.set_hexpand(True); actions.append(b)
        content.append(actions)
        self.drop=Gtk.DropTarget.new(Gdk.FileList,Gdk.DragAction.COPY)
        self.drop.connect('drop',self.dropped); content.add_controller(self.drop)
        self.summary=label('','dim-label'); content.append(self.summary)
        self.overall=Gtk.ProgressBar(); content.append(self.overall)
        self.list=Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.list.add_css_class('boxed-list')
        content.append(self.list)
        self.more=button('Mostrar más',self.expand); content.append(self.more)
        places=group(content,'Carpetas rápidas')
        self.inrow=row('Entrada'); places.add(self.inrow)
        for target,r in [(e.IN,self.inrow),(e.READY,row('Listos','Copias de edición automáticas')),(e.FINAL,row('Exportados','MP4 para compartir'))]:
            if r!=self.inrow: places.add(r)
            r.add_suffix(button('Abrir carpeta',lambda p=target:open_path(p),'folder-open-symbolic','flat'))
        self.limit=25; self.last=None; self.busy=False
        self.refresh()
        self.timer=GLib.timeout_add(800,self.refresh)
        self.connect('close-request',self.closing)

    def closing(self,*_):
        GLib.source_remove(self.timer)
        return False

    def expand(self):
        self.limit+=50; self.refresh()

    def toast(self,text):
        self.overlay.add_toast(Adw.Toast(title=text))

    def launch_resolve(self):
        if not e.launch_resolve():
            self.toast('No se pudo abrir Resolve. Puedes convertir vídeos sin instalar el editor.')

    def set_mode(self,*_):
        edit=self.mode.get_selected()==0
        self.profiles=e.EDIT if edit else e.EXPORT
        self.profile.set_model(Gtk.StringList.new(list(self.profiles.values())))
        self.profile.set_selected(0)
        self.hint.set_label('Arrastra archivos o carpetas aquí. Equilibrado usa HQX para fuentes de 10 bits o HDR. Audio PCM a 48 kHz.' if edit else 'Elige el máster que exportaste desde Resolve. Se creará un MP4 con audio AAC. Los perfiles verticales encajan la imagen sin recortarla.')

    def settings(self):
        dialog=Adw.PreferencesDialog(title='Ajustes')
        page=Adw.PreferencesPage(); dialog.add(page)
        g=Adw.PreferencesGroup(title='Conversión en segundo plano'); page.add(g)
        for key,title,desc in [('watch','Carpeta automática','Procesar los vídeos que copies a Entrada.'),('eco','Modo de bajo consumo','Usar la mitad de los hilos disponibles y prioridad baja a partir del próximo vídeo.'),('launch','Abrir Resolve al terminar','Al completar una cola de edición.')]:
            sw=Adw.SwitchRow(title=title,subtitle=desc,active=e.setting(key,'0' if key=='launch' else '1')=='1')
            sw.connect('notify::active',lambda s,_,k=key:e.setopt(k,int(s.get_active())))
            g.add(sw)
        combo=Adw.ComboRow(title='Perfil de Entrada',model=Gtk.StringList.new(list(e.EDIT.values())),selected=list(e.EDIT).index(e.setting('auto','sq')))
        combo.connect('notify::selected',lambda c,_:e.setopt('auto',list(e.EDIT)[c.get_selected()]))
        g.add(combo)
        dialog.present(self)

    def dropped(self,_,files,*args):
        self.prepare([Path(f.get_path()) for f in files.get_files() if f.get_path()]); return True

    def pick(self,folder):
        dlg=Gtk.FileDialog(title='Selecciona una carpeta' if folder else 'Selecciona vídeos',initial_folder=Gio.File.new_for_path(str(e.ROOT.parent)))
        def selected(d,result):
            try:
                files=[d.select_folder_finish(result)] if folder else d.open_multiple_finish(result)
                self.prepare([Path(f.get_path()) for f in files if f.get_path()])
            except GLib.Error: pass
        (dlg.select_folder if folder else dlg.open_multiple)(self,None,selected)

    def prepare(self,paths):
        if self.busy:
            self.toast('Analizando la selección anterior…'); return
        self.busy=True
        key=list(self.profiles)[self.profile.get_selected()]
        project=self.project.get_text().strip()
        self.toast('Analizando vídeos…')
        def scan():
            plans=[]; issues=[]
            try:
                for p,relative in e.selection(paths):
                    try: plans.append(e.plan(p,key,project,relative))
                    except Exception as ex: issues.append(f'{p.name}: {ex}')
            except Exception as ex: issues.append(str(ex))
            GLib.idle_add(self.confirm,plans,issues)
        threading.Thread(target=scan,daemon=True).start()

    def confirm(self,plans,issues):
        self.busy=False
        total=sum(p[-1] for p in plans)
        free=shutil.disk_usage(e.ROOT).free
        fit=free>=total+e.RESERVE
        body=f'Estimación: {gb(total)} · Libres: {gb(free)}\n'
        if not fit: body+='Espacio insuficiente. Se reservan 5 GiB libres.\n'
        if plans:
            base=e.output_base(plans[0][2],plans[0][3])
            roots={Path(p[4]).relative_to(base).parts[0] if Path(p[4]).parent!=base else '' for p in plans}
            body+=f'Destino: {base/next(iter(roots)) if len(roots)==1 else base}\n'
        if issues: body+=f'\n{len(issues)} omitidos: '+ ' · '.join(issues[:3])+'\n'
        if not plans and not issues: body='No se encontraron vídeos compatibles.'
        for p in plans[:4]: body+=f'\n{Path(p[4]).relative_to(base)}\n{p[-2]}\n'
        if len(plans)>4: body+=f'\nY {len(plans)-4} más.'
        def queue():
            n=e.enqueue(plans)
            self.toast(f'{n} añadidos · {len(plans)-n} duplicados')
            self.refresh()
        self.ask(f'{len(plans)} vídeos seleccionados',body,'Convertir' if plans and fit else None,queue)

    def ask(self,title,text,action=None,callback=None,danger=False):
        dialog=Adw.AlertDialog(heading=title,body=text,body_use_markup=False)
        dialog.add_response('close','Cancelar' if action else 'Cerrar')
        if action:
            dialog.add_response('yes',action)
            dialog.set_response_appearance('yes',Adw.ResponseAppearance.DESTRUCTIVE if danger else Adw.ResponseAppearance.SUGGESTED)
            dialog.connect('response',lambda _,r:callback() if r=='yes' else None)
        dialog.present(self)

    def change(self,j,status):
        e.db.execute('UPDATE jobs SET status=? WHERE id=? AND status=?',(status,j['id'],j['status']))
        self.refresh()

    def cleanup(self,j):
        def trash():
            p=Path(j['dest'])
            try:
                if not p.resolve().is_relative_to(e.ROOT.resolve()) or p.is_symlink() or e.stamp(p)!=j['signature']:
                    raise ValueError('El archivo cambió desde su creación')
                Gio.File.new_for_path(str(p)).trash(None)
                e.update(j['id'],status='Papelera'); self.refresh()
            except Exception as ex: self.ask('No se pudo mover',str(ex))
        self.ask('¿Mover la copia a la papelera?',f"{j['dest']}\n\nLos proyectos que la usen perderán el vínculo. El original se conserva. Vacía la papelera para recuperar espacio.",'Mover',trash,True)

    def refresh(self):
        auto=e.setting('watch')=='1'
        self.inrow.set_subtitle('Automática · '+e.EDIT[e.setting('auto','sq')] if auto else 'Automatización desactivada')
        jobs=e.db.execute("SELECT * FROM jobs ORDER BY CASE status WHEN 'Convirtiendo' THEN 0 WHEN 'Verificando' THEN 0 WHEN 'Pausado' THEN 1 WHEN 'En cola' THEN 2 ELSE 3 END, CASE WHEN status='En cola' THEN id ELSE -id END LIMIT ?",(self.limit+1,)).fetchall()
        self.more.set_visible(len(jobs)>self.limit)
        jobs=jobs[:self.limit]
        self.list.set_visible(bool(jobs))
        count,progress=e.db.execute("SELECT count(*),sum(progress) FROM jobs WHERE batch IN (SELECT batch FROM jobs WHERE status IN ('En cola','Pausado','Convirtiendo','Verificando')) AND status NOT IN ('Cancelado','Error')").fetchone()
        self.overall.set_visible(bool(count))
        if count: self.overall.set_fraction(progress/count)
        text=f'Progreso del lote · {progress/count:.0%}' if count else ('Historial' if jobs else 'Sin tareas pendientes')
        self.summary.set_label(f'{text}   ·   {gb(shutil.disk_usage(e.ROOT).free)} libres')
        signature=[(j['id'],j['status']) for j in jobs]
        if self.last!=signature:
            self.list.remove_all(); self.rows={}
            for j in jobs:
                title=Path(j['src']).name
                if j['dest'] and Path(j['dest']).is_relative_to(e.ROOT):
                    title=str(Path(j['dest']).parent.relative_to(e.ROOT)/title)
                r=row(title); r.set_tooltip_text(j['src'])
                s=j['status']
                def add(text,icon,fn): r.add_suffix(button(text,fn,icon,'flat'))
                if s in ('En cola','Convirtiendo','Verificando','Pausado'):
                    if s=='Pausado':
                        add('Reanudar','media-playback-start-symbolic',lambda j=j:self.change(j,('Verificando' if j['progress']>=.9 else 'Convirtiendo') if j['id']==self.running else 'En cola'))
                    else:
                        add('Pausar','media-playback-pause-symbolic',lambda j=j:self.change(j,'Pausado'))
                    add('Cancelar','process-stop-symbolic',lambda j=j:self.change(j,'Cancelar' if j['id']==self.running else 'Cancelado'))
                elif s=='Listo':
                    add('Abrir carpeta','folder-open-symbolic',lambda j=j:open_path(Path(j['dest']).parent))
                    if j['profile'] in e.EDIT: add('Mover copia a la papelera','user-trash-symbolic',lambda j=j:self.cleanup(j))
                elif s in ('Error','Cancelado'):
                    add('Reintentar','view-refresh-symbolic',lambda j=j:self.retry(j))
                add('Detalles','dialog-information-symbolic',lambda j=j:self.ask(j['status'],j['info']+'\n\n'+j['src']+'\n\n'+j['dest']))
                wrap=box(True,0); wrap.append(r)
                bar=Gtk.ProgressBar(); wrap.append(bar); self.rows[j['id']]=(r,bar)
                self.list.append(wrap)
            self.last=signature
        for j in jobs:
            r,bar=self.rows[j['id']]
            active=j['status'] in ('Convirtiendo','Verificando','Pausado')
            bar.set_visible(active); bar.set_fraction(j['progress'])
            desc=f"{j['status']} · {j['profile'].upper()} · {gb(j['size'])}"
            if active: desc+=f" · {j['progress']:.0%} · {duration(j['eta'])} restantes"
            if j['status']=='Error': desc=j['info'][:150]; r.add_css_class('error')
            r.set_subtitle(desc)
        return True

    @property
    def running(self):
        return int(e.setting('running','0'))

    def retry(self,j):
        try:
            if not e.enqueue([e.retry_plan(j)]): self.toast('Ya está en la cola o convertido')
            self.refresh()
        except Exception as ex: self.ask('No se pudo reintentar',str(ex))

def activate(app):
    Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_DARK)
    win=app.get_active_window() or Window(app)
    win.present()

if __name__=='__main__':
    app=Adw.Application(application_id='org.resolveconverter.App')
    app.connect('activate',activate)
    sys.exit(app.run(sys.argv))
