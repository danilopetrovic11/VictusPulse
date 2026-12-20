#!/usr/bin/python
import platform,os,sys,time,subprocess,csv,re,shutil,datetime
from collections import deque
from pathlib import Path
import psutil as ps
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *

ART={'Frostbyte': 'https://www.hp.com/content/dam/sites/omen/worldwide/desktops/omen-45l-max-intel/OMEN_MAX_45L_Frostbyte_Intel_PDP_Hero_background_DT.jpg', 'HyperX City': 'https://www.hp.com/content/dam/sites/omen/worldwide/laptops/2026-hyperx-omen-16/hero.jpg', 'OMEN Red': 'https://www.hp.com/content/dam/sites/omen/worldwide/desktops/omen-max-35l-gaming-desktop-pc/hero-banner@2x.jpg', 'Gaming Hub': 'https://www.hp.com/content/dam/sites/omen/worldwide/laptops/2022-laptops-2-0/OGH%20Header%20-%20Desktop.jpg', 'Valorant': 'https://www.hp.com/content/dam/sites/omen/worldwide/desktops/omen-45l-max-amd-valorant/background3@2x.jpg', 'Game Library': 'https://www.hp.com/content/dam/sites/omen/worldwide/desktops/omen-45l-max-amd-valorant/backgroundv3@2x.png'}
ROOT=Path(__file__).resolve().parent
S=Path('/sys')
A=S/'firmware/acpi'
H=S/'class/hwmon'
V='dev.radhey.VictusControl1'
K=['busctl','--user']
KD=['org.kde.Solid.PowerManagement','/org/kde/ScreenBrightness/display0','org.kde.ScreenBrightness.Display']
modes={'quiet':'Silenzioso','cool':'Fresco','balanced':'Bilanciato','performance':'Prestazioni'}
fans={'2':'Automatiche','0':'Massime'}
power={'power-saver':'Risparmio','balanced':'Bilanciato','performance':'Prestazioni'}
mint='#ff6271'
blue='#98afff'
gold='#ffbb74'
def read(p):
    try:return p.read_text().strip()
    except OSError:return ''
def num(p,div=1):
    try:return int(read(p))/div
    except ValueError:return None
def fmt(x,u='',n=0):
    return '—' if x is None else f'{x:.{n}f}'+u
def run(*a):
    p=subprocess.run(a,capture_output=True,text=True,timeout=5)
    if p.returncode:raise RuntimeError(p.stderr.strip() or 'Comando rifiutato')
    return p.stdout.strip()
def attempt(*args):
    try:return run(*args)
    except (RuntimeError,OSError,subprocess.SubprocessError):return ''

def find_power(root,kind):
    return [p for p in sorted(root.glob('*')) if read(p/'type')==kind and read(p/'scope')!='Device' and read(p/'present')!='0']

def discover(root=S,cpuinfo=Path('/proc/cpuinfo')):
    dmi=root/'class/dmi/id'
    model=read(dmi/'product_name') or 'PC'
    cpu=next((x.split(':')[-1].strip() for x in read(cpuinfo).splitlines() if x.startswith('model name')),'CPU')
    short=re.search(r'i[3579]-[0-9]+[A-Z]*|Ryzen [3579] [0-9]+[A-Z]*|Core.*Ultra.*?\d{3}[A-Z]+',cpu)
    devices=[p/'device' for p in (root/'class/drm').glob('card*') if re.fullmatch(r'card\d+',p.name) and (p/'device/vendor').exists()]
    if not devices:devices=[p for p in (root/'bus/pci/devices').glob('*') if read(p/'class').startswith('0x03')]
    def rank(p):
        return {'0x10de':4,'0x1002':3,'0x8086':2}.get(read(p/'vendor'),1),int(num(p/'mem_info_vram_total') or 0)
    gpu=max(devices,key=rank,default=root/'missing')
    vendor={'0x10de':'NVIDIA','0x1002':'AMD','0x8086':'Intel'}.get(read(gpu/'vendor'),'GPU')
    slot=gpu.resolve().name
    desc=attempt('lspci','-s',slot) if re.fullmatch('[a-fA-F0-9:.]+',slot) else ''
    match=re.search(r'(?:RTX|GTX|RX)\s*\d{3,4}(?:M| Ti| XT)?\b',desc)
    family='OMEN' if 'omen' in model.lower() else 'Victus' if 'victus' in model.lower() else read(dmi/'sys_vendor') or 'PC'
    return dict(model=model,family=family,board=read(dmi/'board_name'),bios=read(dmi/'bios_version'),
                cpu=short[0] if short else cpu[:21],gpu=match[0] if match else vendor,
                device=gpu,vendor=vendor,slot=slot,battery=next(iter(find_power(root/'class/power_supply','Battery')),root/'missing'))

def brightness_path():
    for path in attempt(*K,'--list','tree',KD[0]).splitlines():
        if re.fullmatch('/org/kde/ScreenBrightness/display[0-9]+',path):
            if attempt(*K,'get-property',KD[0],path,KD[2],'IsInternal')=='b true':return path
    return ''

def temperature(hw):
    for name in ('coretemp','k10temp','zenpower','cpu_thermal'):
        for chip in hw.glob('hwmon*'):
            if read(chip/'name')!=name:continue
            for key in ('Package id 0','Tctl','Tdie'):
                for label in chip.glob('temp*_label'):
                    if read(label)==key:
                        v=num(label.with_name(label.name.replace('label','input')),1000)
                        if v is not None:return v
            if (chip/'temp1_input').exists():return num(chip/'temp1_input',1000)
    return None

def gpu_sample(machine):
    p=machine['device']
    g=[None]*6
    if read(p/'power/runtime_status')=='suspended':return g,True
    if machine['vendor']=='NVIDIA':
        out=attempt('nvidia-smi','-i',machine['slot'],'--query-gpu=utilization.gpu,temperature.gpu,power.draw,memory.used,memory.total,clocks.gr','--format=csv,noheader,nounits')
        for i,x in enumerate(out.split(',')[:6]):
            try:g[i]=float(x)
            except ValueError:pass
    else:
        chip=next((p/'hwmon').glob('hwmon*'),p/'missing')
        g=[num(p/'gpu_busy_percent'),num(chip/'temp1_input',1000),num(chip/'power1_average',1e6),
           num(p/'mem_info_vram_used',2**20),num(p/'mem_info_vram_total',2**20),num(chip/'freq1_input',1e6)]
        if g[5] is None:g[5]=num(p.parent/'gt/gt0/rps_act_freq_mhz')
    return g,False

def linux_profiles():
    return re.findall(r'^\s*\*?\s*(balanced|performance|power-saver):',attempt('env','LC_ALL=C','powerprofilesctl','list'),re.M)

def hp_node(kind):
    if kind=='fan':
        # Only use the HP WMI device, never another vendor's PWM controller.
        p=(sensor('hp')/'pwm1_enable').resolve()
        return p if re.fullmatch(r'/sys/devices/platform/hp-wmi/hwmon/hwmon[0-9]+/pwm1_enable',str(p)) and read(p) in fans else None
    if kind=='hp' and read(S/'class/dmi/id/sys_vendor').lower() in ('hp','hewlett-packard','hp inc.'):
        p=A/'platform_profile'
        if p.resolve()==p and read(p) and read(A/'platform_profile_choices'):return p
    return None

HELPER=Path('/usr/local/lib/victus-pulse/hp-control')

def installed_control():
    try:
        return all(p.stat().st_uid==0 and not p.stat().st_mode & 0o022 and p.resolve()==p
                   for p in (HELPER.parent,HELPER)) and os.access(HELPER,os.X_OK)
    except OSError:return False

def control_group():
    import grp
    try:return grp.getgrnam('victus').gr_gid in os.getgroups()
    except KeyError:return False

def admin_request(command,*args):
    try:
        proc=subprocess.run(['/usr/bin/pkexec','--disable-internal-agent',str(command),*args],
                            text=True,capture_output=True,timeout=110)
    except subprocess.TimeoutExpired:raise RuntimeError('Tempo di autorizzazione scaduto')
    if proc.returncode==126:raise RuntimeError('Richiesta annullata')
    if proc.returncode==127:raise RuntimeError('Accesso negato. Verifica Polkit e la sessione KDE.')
    if proc.returncode:raise RuntimeError(proc.stderr.strip() or 'Comando HP non confermato')

def setup_access(enable):
    admin_request(ROOT/'configura-hp','install' if enable else 'remove')
    time.sleep(1)
    if installed_control()!=enable:raise RuntimeError('Configurazione non confermata')
    if enable:
        for kind in ('fan','hp'):
            node=hp_node(kind)
            if node and read(node) in (fans if kind=='fan' else modes):
                admin_request(HELPER,kind,read(node))

def local_backend(kind):
    node=hp_node(kind)
    if node is None:return ''
    if os.access(node,os.W_OK):return 'direct'
    if installed_control() and control_group():return 'helper'
    if all(os.access(x,os.X_OK) for x in ('/usr/bin/pkexec','/usr/bin/tee')):return 'polkit'
    return ''

def write_hp(kind,value,backend):
    node=hp_node(kind)
    allowed=fans if kind=='fan' else modes
    if node is None or value not in allowed or (kind=='hp' and value not in read(A/'platform_profile_choices').split()):
        raise RuntimeError('Dispositivo o modalità HP non disponibile')
    if backend=='helper':
        admin_request(HELPER,kind,value)
    elif backend=='direct':
        node.write_text(value+'\n')
    elif backend=='polkit':
        try:
            proc=subprocess.run(['/usr/bin/pkexec','--disable-internal-agent','/usr/bin/tee','--',str(node)],
                                input=value+'\n',text=True,capture_output=True,timeout=90)
        except subprocess.TimeoutExpired:
            raise RuntimeError('Tempo di autorizzazione scaduto. Verifica lo stato del dispositivo.')
        if proc.returncode==126:raise RuntimeError('Autorizzazione annullata. Nessuna modifica richiesta al driver.')
        if proc.returncode==127:raise RuntimeError('Autorizzazione negata o agente Polkit assente. Avvia Pulse dal menu KDE.')
        if proc.returncode:raise RuntimeError(proc.stderr.strip() or 'Scrittura HP rifiutata dal driver')
    else:raise RuntimeError('Nessun metodo di controllo HP disponibile')

def profile_routes(backend,choices,linux):
    routes={k:backend for k in choices if k in modes and backend}
    if backend not in ('polkit','') or hp_node('hp') is None:return routes
    if not any(read(p/'name')=='hp-wmi' for p in (S/'class/platform-profile').glob('*')):return routes
    # The quiet mapping is verified on this board with this set of firmware profiles.
    mapping={'performance':'performance','balanced':'balanced'}
    if HW['board']=='8BB1' and set(choices)=={'quiet','cool','balanced','performance'}:
        mapping['quiet']='power-saver'
    for k,target in mapping.items():
        if target in linux and k in choices:routes[k]='linux/'+target
    return routes

def route_for(caps,key,val):
    if key=='hp':return caps.get('profile_routes',{}).get(val,'')
    return caps.get('routes',{}).get(key,'')

def set_linked_profile(value,target):
    before=run('powerprofilesctl','get')
    previous=read(A/'platform_profile')
    if previous==value:return
    if target not in power:raise ValueError()
    run('powerprofilesctl','set',target)
    for _ in range(8):
        time.sleep(.1)
        if read(A/'platform_profile')==value and run('powerprofilesctl','get')==target:return
    if before in power and run('powerprofilesctl','get')==target:
        run('powerprofilesctl','set',before)
    raise RuntimeError('Il firmware non ha confermato il profilo richiesto. Verifica il profilo attivo.')

def capabilities():
    import json
    try:
        snap=json.loads(attempt('busctl','--json=short','--timeout=2','call',V,'/dev/radhey/VictusControl1',V,'GetSnapshot'))['data'][0]
        caps={k:v['data'] for k,v in snap.items()}
    except (KeyError,IndexError,ValueError,TypeError,AttributeError):caps={}
    hp=read(A/'platform_profile_choices').split()
    if caps.get('can_set_hardware_profile'):
        hp=[v for v in hp if v in caps.get('available_hardware_profiles',hp)]
    routes={}
    for key,flag in [('hp','can_set_hardware_profile'),('fan','can_set_fan_mode')]:
        routes[key]=('victusd' if caps.get(flag) else '') if caps else local_backend(key)
    linux=linux_profiles()
    profiles=profile_routes(routes['hp'],hp,linux) if not caps or routes['hp'] else {}
    return {'fan':list(fans) if routes['fan'] else [],'hp':list(profiles),'linux':linux,'profile_routes':profiles,
            'routes':routes,'service':routes['hp']=='victusd'}

def power_label(d):
    if d['batteria'] is None:return 'Rete' if d['rete']=='1' else ''
    return {'0':'Batteria','1':'Rete'}.get(d['rete'],'')+'  '+fmt(d['batteria'],'%')
HW=discover()
B=HW['battery']
KD[1]=brightness_path()

def bright(prop):
    if not KD[1]:raise RuntimeError('Schermo interno non rilevato')
    return int(run(*K,'get-property',*KD,prop).split()[-1])
def change(kind,value):
    if kind=='linux':
        if value not in power:raise ValueError()
        run('powerprofilesctl','set',value)
        if run('powerprofilesctl','get')!=value:raise RuntimeError('Profilo di sistema non confermato')
    elif kind=='light':
        v=round(bright('MaxBrightness')*max(5,min(100,int(value)))/100)
        run(*K,'call',*KD,'SetBrightness','iu',str(v),'0')
        time.sleep(.45)
        if abs(bright('Brightness')-v)>2:raise RuntimeError('Luminosità non confermata da KDE')
    else:
        fan=kind=='fan'
        if value not in (fans if fan else modes):raise ValueError()
        caps=capabilities()
        if value not in caps[kind]:raise RuntimeError('Comando non disponibile su questo sistema')
        route=route_for(caps,kind,value)
        if route.startswith('linux/'):return set_linked_profile(value,route.split('/')[1])
        if route=='victusd':
            result=run('busctl','call',V,'/dev/radhey/VictusControl1',V,
                       'SetFanMode' if fan else 'SetHardwareProfile','s',
                       {'2':'auto','0':'max'}[value] if fan else value)
            if result!='b true':raise RuntimeError('Richiesta rifiutata da victusd')
        else:
            write_hp(kind,value,route)
        for _ in range(8):
            time.sleep(.15)
            if (read(sensor('hp')/'pwm1_enable') if fan else read(A/'platform_profile'))==value:return
        raise RuntimeError('Il firmware non conferma la modifica')
def sensor(name):
    return next((d for d in H.glob('hwmon*') if read(d/'name')==name),H/'missing')
def counters():
    c=[v for k,v in ps.net_io_counters(pernic=True).items() if k.startswith(('en','wl'))]
    d=ps.disk_io_counters()
    return [sum(x.bytes_recv for x in c),sum(x.bytes_sent for x in c),getattr(d,'read_bytes',0),getattr(d,'write_bytes',0)]
class Monitor:
    def __init__(self):
        self.caps={}
        self.next_check=0
        self.prev=counters()
        self.t=time.monotonic()
        self.cpu=self.cpu_times()
    def cpu_times(self):
        c=ps.cpu_times()
        busy=c.user+c.nice+c.system+c.irq+c.softirq+c.steal
        return busy,busy+c.idle+c.iowait
    def sample(self):
        hp=sensor('hp')
        now=time.monotonic()
        c=counters()
        rates=[(x-y)/max(.01,now-self.t)/1048576 for x,y in zip(c,self.prev)]
        self.prev,self.t=c,now
        if now>=self.next_check:
            self.caps=capabilities()
            self.next_check=now+30
        g,asleep=gpu_sample(HW)
        try:freq=ps.cpu_freq().current
        except (OSError,AttributeError,RuntimeError,NotImplementedError):freq=None
        online=[read(p/'online') for p in find_power(S/'class/power_supply','Mains')]
        ac='1' if '1' in online else '0' if '0' in online else {'Discharging':'0','Charging':'1'}.get(read(B/'status'),'')
        m=ps.virtual_memory()
        try:linux=run('powerprofilesctl','get')
        except Exception:linux=''
        try:light=round(100*bright('Brightness')/bright('MaxBrightness'))
        except Exception:light=None
        busy,total=self.cpu_times()
        usage=100*(busy-self.cpu[0])/max(.001,total-self.cpu[1])
        self.cpu=busy,total
        return dict(ora=datetime.datetime.now().isoformat(timespec='seconds'),cpu_pct=usage,
          cpu_C=temperature(H),cpu_MHz=freq,
          gpu_pct=g[0],gpu_C=g[1],gpu_W=g[2],vram_MiB=g[3],vram_tot_MiB=g[4],gpu_MHz=g[5],gpu_riposo=asleep,
          ram_pct=m.percent,ram_GiB=(m.total-m.available)/2**30,tot_GiB=m.total/2**30,
          fan1=num(hp/'fan1_input'),fan2=num(hp/'fan2_input'),fan=read(hp/'pwm1_enable'),
          hp=read(A/'platform_profile'),linux=linux,light=light,
          batteria=num(B/'capacity'),rete=ac,
          ssd_C=num(sensor('nvme')/'temp1_input',1000),download=rates[0],upload=rates[1],lettura=rates[2],scrittura=rates[3])
def processes():
    rows=[]
    for p in ps.process_iter():
        try:
            if p.uids().real==os.getuid():
                rows.append((p.cpu_percent()/ps.cpu_count(),p.memory_info().rss/2**20,p.name(),p.pid,p.create_time(),p.nice()))
        except ps.Error:pass
    return rows
class Job(QThread):
    done=pyqtSignal(object)
    def __init__(self,fn):
        super().__init__()
        self.fn=fn
    def run(self):
        try:r=self.fn()
        except Exception as e:r=e
        self.done.emit(r)
class Plot(QWidget):
    def __init__(self,color):
        super().__init__()
        self.c=QColor(color)
        self.data=deque(maxlen=61)
        self.setMinimumHeight(57)
    def push(self,v):
        self.data.append(v)
        self.update()
    def paintEvent(self,e):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w,h=self.width(),self.height()-4
        p.setPen(QColor('#293342'))
        for i in range(1,5):p.drawLine(0,int(h*i/4)+2,w,int(h*i/4)+2)
        path=QPainterPath()
        start=True
        for i,v in enumerate(self.data):
            if v is None:start=True;continue
            x=w*(61-len(self.data)+i)/60
            y=h*(1-min(100,max(0,v))/100)+2
            if start:path.moveTo(x,y);start=False
            else:path.lineTo(x,y)
        p.setPen(QPen(self.c,2.4))
        p.drawPath(path)
        if not start:
            p.setBrush(self.c)
            p.drawEllipse(QPointF(w-2,y),2,2)
def row(parent):
    r=QHBoxLayout()
    r.setSpacing(12)
    parent.addLayout(r)
    return r
def label(layout,s='',size=14,color='#eef3fc',weight=500):
    l=QLabel(s)
    l.setTextFormat(Qt.TextFormat.PlainText)
    l.setStyleSheet(f'color:{color};font-size:{size}px;font-weight:{weight}')
    layout.addWidget(l)
    return l
def sub(l,s=''):return label(l,s,13,'#adaebc')
def panel(layout):
    f=QFrame()
    f.setObjectName('card')
    layout.addWidget(f,1)
    l=QVBoxLayout(f)
    l.setContentsMargins(19,16,19,16)
    l.setSpacing(10)
    return l
def button(l,t,fn):
    b=QPushButton(t)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.clicked.connect(fn)
    l.addWidget(b)
    return b
def navicon(i):
    from PyQt6.QtSvg import QSvgRenderer
    path=[
        'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
        'M2 12h5l3-9 4 18 3-9h5',
        'M8 6h8q4 0 5 6l1 5q0 5-6-1H8q-6 6-6 1l1-5q1-6 5-6z M6 11h4m-2-2v4m7-1h.4m2-2h.4',
        'M3 4h18v13H3z M12 17v4m-5 0h10',
        'M2 4h20v16H2z M3 17l6-6 4 4 3-3 6 6 M16 8h1',
        'M3 6h4m4 0h10M7 4h4v4H7z M3 12h11m4 0h3m-7-2h4v4h-4z M3 18h6m4 0h8M9 16h4v4H9z'][i]
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{path}" fill="none" stroke="#e0e0ec" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    pic=QPixmap(44,44)
    pic.fill(Qt.GlobalColor.transparent)
    paint=QPainter(pic)
    QSvgRenderer(svg.encode()).render(paint)
    paint.end()
    return QIcon(pic)

COLORS=[('Rosso','#ff4056'),('Viola','#ae8aff'),('Ghiaccio','#53cbff'),('Menta','#65e8c1')]
class QuickPanel(QFrame):
    def __init__(self,owner):
        super().__init__(None,Qt.WindowType.Popup|Qt.WindowType.FramelessWindowHint)
        self.owner=owner
        self.setObjectName('quick')
        self.setFixedWidth(388)
        self.setWindowTitle('Victus Pulse')
        self.actions={}
        self.colors={}
        box=QVBoxLayout(self)
        box.setContentsMargins(15,13,15,13)
        box.setSpacing(10)
        h=row(box)
        label(h).setPixmap(owner.windowIcon().pixmap(26,26))
        label(h,'VICTUS PULSE',15,'#ffffff',800)
        h.addStretch()
        self.power=label(h,'',12,'#c9c9d4')
        r=row(box)
        r.setSpacing(6)
        self.sensors={}
        for name,c in [('CPU',mint),('GPU',blue),('RAM',gold)]:
            p=panel(r)
            p.setContentsMargins(10,8,10,8)
            p.setSpacing(3)
            label(p,name,11,c,750)
            self.sensors[name]=(label(p,'—',20,'#ffffff',700),label(p,'—',11,'#b8b8c5'))
        self.rpm=label(box,'Ventole   ·   Lettura…',13,'#eeeeff',650)
        self.switches(box,'fan',fans)
        label(box,'PROFILO TERMICO HP',11,'#ababba',750)
        self.switches(box,'hp',modes)
        label(box,'STILE',11,'#ababba',750)
        r=row(box)
        r.setSpacing(5)
        for name,c in COLORS:
            b=button(r,name,lambda _,c=c:owner.theme(c))
            b.setCheckable(True)
            b.setStyleSheet('QPushButton{color:'+c+';border-bottom:2px solid '+c+'} QPushButton:checked{background:'+c+';color:#101014}')
            self.colors[c]=b
        h=row(box)
        self.stamp=label(h,'In attesa…',11,'#b8b8c5')
        h.addStretch()
        button(h,'Apri app  ↗',owner.restore)
        self.restyle(owner.pref.value('accent','#ff4056'))
    def switches(self,l,key,opts):
        self.actions[key]={}
        r=row(l)
        r.setSpacing(5)
        for k,title in opts.items():
            b=button(r,title,lambda _,key=key,k=k:self.owner.apply(key,k))
            b.setCheckable(True)
            b.setEnabled(False)
            self.actions[key][k]=b
    def restyle(self,c):
        self.setStyleSheet(self.owner.styleSheet()+"""
            QFrame#quick{background:#121216;border:1px solid #383842;border-top:3px solid ACCENT}
            QPushButton{font-size:12px;padding:7px 4px}
        """.replace('ACCENT',c))
        for col,b in self.colors.items():b.setChecked(col==c)
    def update_sample(self,d):
        self.power.setText(power_label(d))
        for k in ('cpu','gpu'):
            main,small=self.sensors[k.upper()]
            main.setText(fmt(d[k+'_C'],' °C'))
            small.setText('In riposo' if k=='gpu' and d['gpu_riposo'] else fmt(d[k+'_pct'],'% utilizzo'))
        self.sensors['RAM'][0].setText(fmt(d['ram_pct'],' %'))
        self.sensors['RAM'][1].setText(fmt(d['ram_GiB'],' GiB',1))
        self.rpm.setText('Ventola 1   '+fmt(d['fan1'],' rpm')+'       Ventola 2   '+fmt(d['fan2'],' rpm'))
        if not self.owner.busy:
            for key,opts in self.actions.items():
                for k,b in opts.items():
                    src=self.owner.controls[key][k]
                    b.setChecked(src.isChecked())
                    b.setEnabled(src.isEnabled())
                    b.setToolTip(src.toolTip())
            self.stamp.setText('SSD  '+fmt(d['ssd_C'],' °C')+'    ·    '+d['ora'][-8:])
    @staticmethod
    def placement(pos,screen,area,size):
        # Clamp horizontally only when centring would run off screen.
        w,h=size.width(),size.height()
        x=max(area.left(),min(pos.x()-w//2,area.right()+1-w))
        top=pos.y()<screen.center().y()
        if top:
            y=area.top() if area.top()>screen.top() else pos.y()+1
        else:
            y=(area.bottom()+1 if area.bottom()<screen.bottom() else pos.y())-h
        return QPoint(x,max(area.top(),min(y,area.bottom()+1-h))),top
    def toggle(self,pos=None):
        if self.isVisible():
            self.hide()
            return
        self.adjustSize()
        if pos is None:pos=QCursor.pos()
        screen=QGuiApplication.screenAt(pos) or QGuiApplication.primaryScreen()
        origin,top=self.placement(pos,screen.geometry(),screen.availableGeometry(),self.size())
        self.move(origin)
        if hasattr(self,'anim'):
            self.anim.stop()
            self.anim.deleteLater()
        self.anim=QVariantAnimation(self)
        self.anim.setDuration(145)
        self.anim.setStartValue(1)
        self.anim.setEndValue(self.height())
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        def reveal(h):
            self.setMask(QRegion(0,0 if top else self.height()-h,self.width(),h))
        self.anim.valueChanged.connect(reveal)
        self.anim.finished.connect(self.clearMask)
        if QGuiApplication.platformName()=='xcb':
            reveal(1)
            self.anim.start()
        self.show()
        self.raise_()
        self.activateWindow()
        if not self.owner.log:self.owner.tick()
    def keyPressEvent(self,event):
        if event.key()==Qt.Key.Key_Escape:self.hide()
        else:super().keyPressEvent(event)

def hp_table(path):
    if path.stat().st_size>32768:raise ValueError('File troppo grande')
    with path.open(encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f,delimiter=';'))
    if not 1<=len(rows)<=42:raise ValueError('Numero di livelli non valido')
    result=[]
    profile=rows[0]['profile']
    if profile not in ('Bilanciato','Prestazioni','Eco','Altro'):raise ValueError('Etichetta profilo non valida')
    for r in rows:
        if not HW['board'] or not HW['bios'] or r['board']!=HW['board'] or r['bios']!=HW['bios'] or profile!=r['profile']:
            raise ValueError('Scheda, BIOS o profilo non corrispondenti')
        levels=[int(r[k]) for k in ('temperature_C','fan1_level','fan2_level')]
        if not all(0<=v<=255 for v in levels) or levels[0]>125:raise ValueError('Valori fuori intervallo')
        result.append(levels)
    return profile,result

class Pulse(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Victus Pulse')
        self.setWindowIcon(QIcon(str(ROOT/'pulse.svg')))
        self.resize(1190,785)
        self.jobs=set()
        self.busy=False
        self.log=deque(maxlen=1800)
        self.monitor=Monitor()
        self.previous_ac=None
        self.rules={}
        self.controls={}
        self.metrics={}
        self.pref=QSettings('VictusPulse','Desktop')
        self.css="""
        QWidget{color:#edf3ff;font-family:'Noto Sans';font-size:14px}
        QMainWindow,QWidget#base{background:#101014}
        QFrame#card{background:#1c1c22;border:1px solid #303039;border-radius:7px}
        QPushButton,QComboBox{background:#292930;border:1px solid #383842;border-radius:4px;padding:9px 10px;font-weight:600}
        QPushButton:hover{background:#41414b} QPushButton:checked{background:ACCENT;color:#110e13;border-color:ACCENT}
        QPushButton:disabled{color:#778499} QTableWidget{background:#1c1c22;border:none;selection-background-color:#324965}
        QHeaderView::section{background:#212c3f;padding:8px;border:0;color:#adaebc}
        QSlider::groove:horizontal{height:5px;background:#383842} QSlider::sub-page:horizontal{background:ACCENT}
        QSlider::handle:horizontal{background:ACCENT;width:15px;margin:-5px 0;border-radius:7px}
        QFrame#rail{background:#16161a;border-right:1px solid #2d2d34}
        QPushButton#tab{background:transparent;text-align:left;border:none;border-left:3px solid transparent;color:#b8b8c5;padding:13px 10px}
        QPushButton#tab:hover{background:#292930;color:white}
        QPushButton#tab:checked{border-left:3px solid ACCENT;background:#302d35;color:white}
        QListWidget,QComboBox QAbstractItemView,QDialog{background:#151519;border:none}
        QListWidget::item{border:2px solid transparent;padding:4px}
        QListWidget::item:selected{border:2px solid ACCENT;background:#25242b;color:white}
        QPushButton#primary{background:ACCENT;color:#101014}
        QCheckBox{spacing:12px;padding:8px}
        QCheckBox::indicator{width:18px;height:18px;background:#35353c;border-radius:4px}
        QCheckBox::indicator:checked{background:ACCENT}
        """
        self.theme(self.pref.value('accent','#ff4056'))
        base=QWidget()
        base.setObjectName('base')
        self.setCentralWidget(base)
        shell=QHBoxLayout(base)
        shell.setContentsMargins(0,0,0,0)
        shell.setSpacing(0)
        rail=QFrame()
        rail.setObjectName('rail')
        rail.setFixedWidth(187)
        shell.addWidget(rail)
        nav=QVBoxLayout(rail)
        nav.setContentsMargins(10,22,10,20)
        nav.setSpacing(5)
        brand=row(nav)
        label(brand).setPixmap(self.windowIcon().pixmap(35,35))
        label(brand,'PULSE' if HW['family']=='OMEN' else 'VICTUS',19,'#ffffff',850)
        nav.addSpacing(25)
        label(nav,'   PULSE   /   HUB',11,'#92919f',750)
        nav.addSpacing(9)
        outer=QVBoxLayout()
        shell.addLayout(outer,1)
        outer.setContentsMargins(22,18,22,15)
        outer.setSpacing(15)
        top=row(outer)
        self.heading=label(top,'PANORAMICA',24,'#ffffff',800)
        top.addStretch()
        self.heading.setMinimumWidth(255)
        sub(top,HW['cpu']+'    /    '+HW['gpu'])
        self.ac=label(top,'',14,'#e1e2ea',650)
        self.stack=QStackedWidget()
        self.navgroup=QButtonGroup(self)
        for i,(name,fn) in enumerate([('Panoramica',self.home),('Processi',self.tasks),('Giochi',self.games),('Sistema',self.system),('Wallpaper',self.wallpaper),('Aspetto',self.style_page),('Curve HP',self.fan_page)]):
            if i==4:
                nav.addSpacing(22)
                label(nav,'   PERSONALIZZA',11,'#92919f',750)
                nav.addSpacing(9)
            b=button(nav,'  '+name,lambda _,i=i:self.navigate(i))
            b.setObjectName('tab')
            b.setIcon(navicon(1 if i==6 else i))
            b.setIconSize(QSize(21,21))
            b.setCheckable(True)
            self.navgroup.addButton(b,i)
            b.setChecked(i==0)
            w=QWidget()
            l=QVBoxLayout(w)
            l.setContentsMargins(0,0,0,0)
            l.setSpacing(12)
            fn(l)
            self.stack.addWidget(w)
        nav.addStretch()
        label(nav,'  '+HW['family'].upper()[:14],14,'#eeeef6',750)
        sub(nav,'  '+HW['board'][:8]+'   /   '+HW['bios'][:8])
        nav.addSpacing(10)
        button(nav,'Esporta CSV',self.export)
        outer.addWidget(self.stack,1)
        bottom=row(outer)
        self.status=sub(bottom,'Lettura dei sensori…')
        bottom.addStretch()
        self.clock=sub(bottom)
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(2000)
        self.polling=False
        QTimer.singleShot(300,self.tick)
    def wallpaper(self,l):
        self.wall_dir=Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation))/'Wallpapers'
        self.cache=Path.home()/'.local/share/victus-pulse/sfondi'
        self.collection=QComboBox()
        self.collection.addItems(['HP • Immagini dal sito OMEN','OMEN Hub • Cartella collegata','I miei wallpaper','Preferiti','Wallhaven • Online'])
        r=row(l)
        r.addWidget(self.collection,1)
        self.linker=button(r,'Collega cartella Hub',self.link_folder)
        self.refresh=button(r,'Aggiorna',self.load_gallery)
        self.wh_button=button(r,'Wallhaven',lambda:self.collection.setCurrentIndex(4))
        self.wh_button.setCheckable(True)
        self.wh_button.clicked.connect(lambda:self.wh_button.setChecked(self.collection.currentIndex()==4))
        button(r,'wallhaven.cc ↗',lambda:QDesktopServices.openUrl(QUrl('https://wallhaven.cc/')))
        self.wh_bar=QWidget()
        l.addWidget(self.wh_bar)
        line=QHBoxLayout(self.wh_bar)
        line.setContentsMargins(0,0,0,0)
        self.wh_query=QLineEdit()
        self.wh_query.setMaxLength(140)
        self.wh_query.setPlaceholderText('Cerca su Wallhaven…')
        self.wh_query.setClearButtonEnabled(True)
        self.wh_query.setStyleSheet('background:#24242d;border:1px solid #444453;border-radius:4px;padding:9px')
        self.wh_query.returnPressed.connect(self.wh_search)
        line.addWidget(self.wh_query,1)
        self.wh_sort=QComboBox()
        for title,sort in [('Popolari','toplist'),('Recenti','date_added'),('Rilevanza','relevance'),('Più apprezzati','favorites')]:
            self.wh_sort.addItem(title,sort)
        line.addWidget(self.wh_sort)
        button(line,'Cerca',self.wh_search).setObjectName('primary')
        self.wh_prev=button(line,'‹',lambda:self.wh_move(-1))
        self.wh_page=label(line,'1 / 1',13)
        self.wh_next=button(line,'›',lambda:self.wh_move(1))
        self.wh_num=self.wh_last=1
        self.wh_params=('','toplist')
        self.wh_files={}
        self.wh_bar.hide()
        self.hint=sub(l)
        self.hint.setWordWrap(True)
        self.gallery=QListWidget()
        self.gallery.setViewMode(QListView.ViewMode.IconMode)
        self.gallery.setMovement(QListView.Movement.Static)
        self.gallery.setResizeMode(QListView.ResizeMode.Adjust)
        self.gallery.setIconSize(QSize(262,146))
        self.gallery.setGridSize(QSize(286,193))
        self.gallery.setUniformItemSizes(True)
        self.gallery.setWordWrap(False)
        self.gallery.currentItemChanged.connect(self.selected)
        self.gallery.itemDoubleClicked.connect(lambda *_:self.wh_get(self.fullscreen))
        l.addWidget(self.gallery,1)
        self.detail=label(l,'',15,'#ebedf2',650)
        r=row(l)
        self.openwall=button(r,'Anteprima',lambda:self.wh_get(self.fullscreen))
        self.star=button(r,'☆  Preferito',lambda on:self.wh_get(lambda:self.favorite(on)))
        self.star.setCheckable(True)
        self.wh_save=button(r,'Scarica',lambda:self.wh_get(lambda:None))
        self.wh_origin=button(r,'Fonte ↗',self.wh_source)
        r.addStretch()
        self.crop=QComboBox()
        self.crop.addItems(['Riempi','Adatta','Estendi'])
        r.addWidget(self.crop)
        self.applywall=button(r,'Applica al desktop',lambda:self.wh_get(self.setwall))
        self.applywall.setObjectName('primary')
        self.collection.currentIndexChanged.connect(self.load_gallery)
        self.loading=False
        self.selected()
    def wh_search(self):
        if self.loading:return
        self.wh_params=(self.wh_query.text().strip(),self.wh_sort.currentData())
        self.wh_num=1
        self.load_gallery()
    def wh_move(self,step):
        self.wh_num=max(1,min(self.wh_last,self.wh_num+step))
        self.load_gallery()
    def wh_controls(self,busy):
        self.loading=busy
        for widget in (self.wh_bar,self.collection,self.refresh,self.wh_button,self.linker,self.gallery):
            widget.setEnabled(not busy)
        for widget in (self.openwall,self.star,self.applywall,self.wh_save):
            widget.setEnabled(not busy and self.gallery.currentItem() is not None)
    def wh_results(self,result):
        self.wh_controls(False)
        self.wh_prev.setEnabled(self.wh_num>1)
        self.wh_next.setEnabled(False)
        if isinstance(result,Exception):
            self.wh_page.setText(str(self.wh_num))
            self.hint.setText('Ricerca non riuscita. '+str(result)[:160])
            return
        items,self.wh_last,total,errors=result
        self.wh_page.setText(f'{self.wh_num} / {self.wh_last}')
        self.wh_next.setEnabled(self.wh_num<self.wh_last)
        self.hint.setText(f'Wallhaven   /   SFW   ·   {total} risultati'+(f'   ·   {errors} anteprime non disponibili' if errors else ''))
        for path,size,img,url in items:
            self.wh_files[path]=url
            item=QListWidgetItem(QIcon(QPixmap.fromImage(img)),f'{size.width()} × {size.height()}')
            item.setData(Qt.ItemDataRole.UserRole,(path,size))
            item.setToolTip(Path(path).stem)
            self.gallery.addItem(item)
        if items:self.gallery.setCurrentRow(0)
    def wh_get(self,action):
        item=self.gallery.currentItem()
        if not item or self.loading:return
        path=item.data(Qt.ItemDataRole.UserRole)[0]
        if path not in self.wh_files:return action()
        from wallhaven import download
        url=self.wh_files[path]
        self.wh_controls(True)
        self.note('Scaricamento originale da Wallhaven…')
        self.wh_callback=action
        self.job(lambda:download(path,url),self.wh_done)
    def wh_done(self,result):
        self.wh_controls(False)
        if isinstance(result,Exception):
            self.note(str(result))
            self.selected()
            return
        self.note('Salvato in '+str(self.wall_dir))
        self.wh_callback()
        self.selected()
    def wh_source(self):
        item=self.gallery.currentItem()
        if not item:return
        code=Path(item.data(Qt.ItemDataRole.UserRole)[0]).stem.split('-')[-1]
        if re.fullmatch('[a-z0-9]{6}',code):QDesktopServices.openUrl(QUrl('https://wallhaven.cc/w/'+code))
    def link_folder(self):
        path=QFileDialog.getExistingDirectory(self,'Cartella con gli sfondi scaricati da OMEN Gaming Hub')
        if path:
            self.pref.setValue('hubFolder',path)
            if self.collection.currentIndex()==1:self.load_gallery()
            else:self.collection.setCurrentIndex(1)
    def load_gallery(self,*args):
        if self.loading:return
        idx=self.collection.currentIndex()
        folder=self.pref.value('hubFolder','')
        favorites=self.pref.value('favorites',[],type=list)
        self.wh_button.setChecked(idx==4)
        self.wh_bar.setVisible(idx==4)
        self.wh_files.clear()
        self.wh_controls(True)
        self.gallery.clear()
        self.selected()
        self.hint.setText('Caricamento delle anteprime…')
        if idx==4:
            from wallhaven import search
            args=(*self.wh_params,self.wh_num,self.wall_dir)
            self.job(lambda:search(*args),self.wh_results)
            return
        def fetch():
            items=[]
            failed=0
            if idx==0:
                import requests
                self.cache.mkdir(parents=True,exist_ok=True)
                files=[self.cache/(name+Path(url).suffix) for name,url in ART.items()]
            elif idx==3:files=[Path(p) for p in favorites]
            else:
                root=Path(folder) if idx==1 and folder else self.wall_dir
                files=sorted(p for p in root.glob('*') if p.suffix.lower() in ('.png','.jpg','.webp','.jpeg') and p.is_file()) if idx!=1 or folder else []
            for p in files:
                if QThread.currentThread().isInterruptionRequested():break
                try:
                    if idx==0 and not p.exists():
                        resp=requests.get(ART[p.stem],timeout=(3,6))
                        resp.raise_for_status()
                        if QImage.fromData(resp.content).isNull():raise ValueError()
                        from tempfile import NamedTemporaryFile
                        with NamedTemporaryFile(dir=self.cache,delete=False) as tmp:tmp.write(resp.content)
                        Path(tmp.name).replace(p)
                    reader=QImageReader(str(p))
                    size=reader.size()
                    if not size.isValid():raise ValueError()
                    reader.setScaledSize(size.scaled(262,146,Qt.AspectRatioMode.KeepAspectRatioByExpanding))
                    pic=reader.read()
                    if pic.isNull():raise ValueError()
                    items.append((str(p),size,pic.copy((pic.width()-262)//2,(pic.height()-146)//2,262,146)))
                except Exception:failed+=1
            return idx,items,failed
        self.job(fetch,self.gallery_ready)
    def gallery_ready(self,result):
        self.wh_controls(False)
        if isinstance(result,Exception):return self.hint.setText(str(result))
        idx,items,failed=result
        if idx!=self.collection.currentIndex():return self.load_gallery()
        msg=['Immagini promozionali di HP dal sito OMEN. Il catalogo online di Gaming Hub resta separato.',
             self.pref.value('hubFolder','') or 'Collega una cartella con gli originali salvati da OMEN Gaming Hub.',
             str(self.wall_dir),'Aggiungi immagini da qualsiasi raccolta con il pulsante Preferito.'][idx]
        self.hint.setText(msg+(f'   ·   {failed} non disponibili' if failed else ''))
        for path,size,img in items:
            it=QListWidgetItem(QIcon(QPixmap.fromImage(img)),Path(path).stem)
            it.setData(Qt.ItemDataRole.UserRole,(path,size))
            it.setToolTip(ART.get(Path(path).stem,path) if idx==0 else path)
            self.gallery.addItem(it)
        if items:self.gallery.setCurrentRow(0)
    def selected(self,*args):
        item=self.gallery.currentItem()
        for b in (self.openwall,self.star,self.applywall):b.setEnabled(item is not None)
        self.wh_save.hide()
        self.wh_origin.hide()
        self.detail.clear()
        if item:
            path,size=item.data(Qt.ItemDataRole.UserRole)
            self.wh_save.setVisible(path in self.wh_files)
            self.wh_save.setEnabled(not self.loading and not Path(path).exists())
            self.wh_save.setText('Salvato' if Path(path).exists() else 'Scarica')
            self.wh_origin.setVisible(bool(re.fullmatch('wallhaven-[a-z0-9]{6}',Path(path).stem)))
            self.star.setChecked(path in self.pref.value('favorites',[],type=list))
            self.detail.setText(Path(path).stem[:56]+f'     /     {size.width()} × {size.height()} px')
    def favorite(self,on):
        path=self.gallery.currentItem().data(Qt.ItemDataRole.UserRole)[0]
        favs=set(self.pref.value('favorites',[],type=list))
        (favs.add if on else favs.discard)(path)
        self.pref.setValue('favorites',sorted(favs))
        if self.collection.currentIndex()==3:self.load_gallery()
    def fullscreen(self,*args):
        path=self.gallery.currentItem().data(Qt.ItemDataRole.UserRole)[0]
        dlg=QDialog(self)
        dlg.setWindowTitle(Path(path).stem)
        box=QVBoxLayout(dlg)
        area=self.screen().availableGeometry().size()*.82
        img=QPixmap(path)
        if img.isNull():return self.note('Immagine non disponibile')
        label(box).setPixmap(img.scaled(area,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
        dlg.exec()
    def setwall(self):
        path=self.gallery.currentItem().data(Qt.ItemDataRole.UserRole)[0]
        mode=['preserveAspectCrop','preserveAspectFit','stretch'][self.crop.currentIndex()]
        if not Path(path).is_file():return self.note('File non disponibile')
        try:
            run('plasma-apply-wallpaperimage','--fill-mode',mode,path)
            self.note('Sfondo applicato a KDE Plasma')
        except Exception as e:self.note(str(e))
    def fan_page(self,l):
        p=panel(l)
        h=row(p)
        self.livefans=label(h,'Lettura…',16,'#ffffff',700)
        h.addStretch()
        self.auto_hp=button(h,'Ripristina Auto HP',lambda:self.apply('fan','2'))
        self.auto_hp.setEnabled(False)
        sub(p,'In Auto il firmware regola le ventole per il profilo attivo. I dati della tabella servono solo per consultazione.').setWordWrap(True)
        r=row(p)
        self.sources=QComboBox()
        self.sources.addItem('CachyOS   /   Misure della sessione',None)
        r.addWidget(self.sources,1)
        button(r,'Importa tabella Windows',self.add_table)
        self.curve_note=sub(p)
        self.curve_note.setWordWrap(True)
        self.fan_grid=QTableWidget(0,4)
        self.fan_grid.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.fan_grid.verticalHeader().hide()
        self.fan_grid.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.fan_grid.setShowGrid(False)
        p.addWidget(self.fan_grid)
        self.curvedir=Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))/'tabelle'
        for f in sorted(self.curvedir.glob('*.csv')):
            try:self.register_table(f)
            except (ValueError,TypeError,KeyError,OSError,csv.Error):continue
        self.sources.currentIndexChanged.connect(self.render_table)
        self.render_table()
    def register_table(self,f):
        profile,rows=hp_table(f)
        self.sources.addItem('BIOS da Windows   /   '+profile+'   /   '+f.stem[-15:],rows)
    def add_table(self):
        path,_=QFileDialog.getOpenFileName(self,'Tabella di LeggiCurveHP.ps1','','CSV (*.csv)')
        if not path:return
        try:
            src=Path(path)
            hp_table(src)
            self.curvedir.mkdir(exist_ok=True,parents=True)
            out=self.curvedir/datetime.datetime.now().strftime('%Y%m%d-%H%M%S.csv')
            with out.open('xb') as f:f.write(src.read_bytes())
            self.register_table(out)
            self.sources.setCurrentIndex(self.sources.count()-1)
        except (ValueError,TypeError,KeyError,OSError,csv.Error) as e:
            QMessageBox.warning(self,'Importazione non riuscita','Usa il CSV di LeggiCurveHP.ps1 dello stesso PC e BIOS.\n'+str(e))
    def render_table(self,*args):
        data=self.sources.currentData()
        if data:
            titles=['Livello','Soglia °C','Ventola 1 · valore BIOS','Ventola 2 · valore BIOS']
            lines=[[i+1,*v] for i,v in enumerate(data)]
            note='Tabella del BIOS letta da Windows. I livelli sono valori grezzi. Il profilo è indicato da chi ha effettuato la lettura.'
        else:
            titles=['CPU °C','Ventola 1 · rpm medi','Ventola 2 · rpm medi','Campioni']
            buckets={}
            profile=self.log[-1]['hp'] if self.log else ''
            for d in self.log:
                if d['hp']!=profile or d['fan']!='2' or None in (d['cpu_C'],d['fan1'],d['fan2']):continue
                group=buckets.setdefault(int(d['cpu_C']//5)*5,[0,0,0])
                group[0]+=d['fan1']
                group[1]+=d['fan2']
                group[2]+=1
            lines=[[f'{t} – {t+4}',round(a/n),round(b/n),n] for t,(a,b,n) in sorted(buckets.items())]
            note='Solo letture in Auto per il profilo corrente. Le medie per temperatura CPU risentono anche del carico GPU e dei ritardi del firmware. Non identificano le soglie di attivazione.'
        self.curve_note.setText(note)
        self.fan_grid.setHorizontalHeaderLabels(titles)
        self.fan_grid.setRowCount(len(lines))
        for i,line in enumerate(lines):
            for j,n in enumerate(line):
                item=QTableWidgetItem(str(n))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.fan_grid.setItem(i,j,item)
    def style_page(self,l):
        p=panel(l)
        label(p,'Colore interfaccia',20,'#ffffff',700)
        sub(p,'Personalizza la navigazione e i controlli attivi.')
        r=row(p)
        self.swatches=QButtonGroup(self)
        for name,c in COLORS:
            b=button(r,'◆   '+name,lambda _,c=c:self.theme(c))
            b.setStyleSheet('QPushButton{color:'+c+'} QPushButton:checked{background:#24232c;border:2px solid '+c+'}')
            b.setCheckable(True)
            self.swatches.addButton(b)
            b.setChecked(self.pref.value('accent','#ff4056')==c)
        label(p,'Monitoraggio',20,'#ffffff',700)
        self.topmost=QCheckBox('Mantieni la finestra in primo piano')
        self.topmost.toggled.connect(self.pin)
        p.addWidget(self.topmost)
        self.temp_mode=QCheckBox('Mostra le temperature di CPU e GPU nei grafici al posto del carico')
        self.temp_mode.setChecked(self.pref.value('temps',False,type=bool))
        self.temp_mode.toggled.connect(self.change_chart)
        p.addWidget(self.temp_mode)
        sub(p,'La scala dei grafici va da 0 a 100. I valori istantanei restano visibili.')
        p.addSpacing(15)
        if B.exists():
            label(p,'Cambio automatico del profilo Linux',20)
            sub(p,'Solo al collegamento o scollegamento del caricatore. Il profilo Linux può cambiare anche quello HP.')
            profiles=linux_profiles()
            for ac,name in [('1','Collego il caricatore'),('0','Passo a batteria')]:
                line=row(p)
                label(line,name)
                line.addStretch()
                box=QComboBox()
                box.addItem('Nessuna modifica','')
                for k in profiles:box.addItem(power[k],k)
                box.setCurrentIndex(max(0,box.findData(self.pref.value('ac'+ac,''))))
                box.currentIndexChanged.connect(lambda _,ac=ac,box=box:self.pref.setValue('ac'+ac,box.currentData()))
                line.addWidget(box)
                self.rules[ac]=box
                box.setEnabled(bool(profiles))
        p.addStretch()
    def automate(self,d):
        ac=d['rete']
        if ac not in self.rules or self.busy:return
        before,self.previous_ac=self.previous_ac,ac
        target=self.rules[ac].currentData()
        if before is not None and before!=ac and target and target!=d['linux'] and target in self.monitor.caps.get('linux',[]):
            self.apply('linux',target)
    def change_chart(self,enabled):
        self.pref.setValue('temps',enabled)
        for key in ('cpu','gpu'):
            g=self.metrics[key][2]
            g.data.clear()
            for d in list(self.log)[-61:]:g.push(d[key+('_C' if enabled else '_pct')])
    def pin(self,on):
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint,on)
        self.show()
    def navigate(self,i):
        self.stack.setCurrentIndex(i)
        self.heading.setText(self.navgroup.button(i).text().strip().upper())
        if i==4 and not (self.collection.currentIndex()==4 and self.gallery.count()):self.load_gallery()
        if i==6:self.render_table()
    def theme(self,c):
        self.pref.setValue('accent',c)
        self.setStyleSheet(self.css.replace('ACCENT',c))
        if hasattr(self,'quickpanel'):self.quickpanel.restyle(c)
        if hasattr(self,'swatches'):
            for b,(_,color) in zip(self.swatches.buttons(),COLORS):b.setChecked(c==color)
    def choices(self,l,key,opts):
        self.controls[key]={}
        r=row(l)
        for k,t in opts.items():
            b=button(r,t,lambda _,k=k:self.apply(key,k))
            b.setCheckable(True)
            b.setEnabled(False)
            self.controls[key][k]=b
    def home(self,l):
        r=row(l)
        for key,title,color in [('cpu','CPU',mint),('gpu','GPU  /  '+HW['vendor'],blue),('ram','RAM',gold)]:
            p=panel(r)
            h=row(p)
            label(h,title,14,color,700)
            h.addStretch()
            temp=label(h)
            val=label(p,'—',34,'#f3f6ff',700)
            chart=Plot(color)
            p.addWidget(chart,1)
            self.metrics[key]=(val,temp,chart,sub(p))
        r=row(l)
        a=panel(r)
        label(a,'Profilo termico HP',17,'#ffffff',650)
        self.choices(a,'hp',modes)
        label(a,'Energia di Linux',17,'#ffffff',650)
        self.choices(a,'linux',power)
        self.profile_hint=sub(a,'Il cambio di energia può aggiornare anche il profilo HP.')
        b=panel(r)
        label(b,'Raffreddamento',17,'#ffffff',650)
        self.choices(b,'fan',fans)
        self.rpm=label(b,'—',21,mint,650)
        self.fan_hint=sub(b,'Auto affida entrambe le ventole al firmware HP.')
        c=panel(l)
        c.parentWidget().setMaximumHeight(105)
        self.quick=label(c,'',14,'#cad6ea')
        r=row(c)
        label(r,'Schermo')
        self.slider=QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(5,100)
        self.slider.setEnabled(False)
        self.slider.valueChanged.connect(lambda v:self.level.setText(str(v)+' %'))
        self.light_timer=QTimer(self)
        self.light_timer.setSingleShot(True)
        self.light_timer.timeout.connect(lambda:self.apply('light',self.slider.value()))
        self.slider.actionTriggered.connect(lambda _:self.light_timer.start(250) if not self.slider.isSliderDown() else None)
        self.slider.sliderReleased.connect(lambda:self.light_timer.start(50))
        r.addWidget(self.slider,1)
        self.level=label(r,'—')
        self.io=label(r,'',13,blue)
    def tasks(self,l):
        p=panel(l)
        h=row(p)
        label(h,'Processi del tuo utente',18)
        h.addStretch()
        self.sort=QComboBox()
        self.sort.addItems(['Ordina per CPU','Ordina per memoria'])
        h.addWidget(self.sort)
        self.table=QTableWidget(0,5)
        self.table.setHorizontalHeaderLabels(['Processo','PID','CPU totale','RAM (MiB)','Nice'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setShowGrid(False)
        p.addWidget(self.table)
        sub(p,'I primi 60 processi. Un valore nice più alto riduce la priorità CPU del thread principale.')
        button(p,'Riduci priorità del processo selezionato',self.lower_priority)
    def lower_priority(self):
        item=self.table.item(self.table.currentRow(),0)
        if item is None:return self.note('Seleziona un processo.')
        pid,created=item.data(Qt.ItemDataRole.UserRole)
        try:
            proc=ps.Process(pid)
            if proc.create_time()!=created or proc.uids().real!=os.getuid():raise RuntimeError('Processo cambiato')
            v=min(19,proc.nice()+5)
            if QMessageBox.question(self,'Priorità CPU',f'Portare {proc.name()} (PID {pid}) a nice {v}? Per ripristinarlo potrebbe servire riavviare il programma.')==QMessageBox.StandardButton.Yes:
                proc.nice(v)
                self.note(f'PID {pid}  ·  nice {proc.nice()}')
        except Exception as e:self.note(str(e))
    def games(self,l):
        p=panel(l)
        label(p,'Libreria Steam',20,mint,650)
        self.gameslist=QComboBox()
        for f in sorted((Path.home()/'.local/share/Steam/steamapps').glob('appmanifest_*.acf')):
            n=re.search(r'"name"\s+"([^"]+)"',read(f))
            app=f.stem.split('_')[-1]
            if n and app.isdigit() and not n[1].startswith(('Steam Linux','Proton ','Steamworks')):
                self.gameslist.addItem(n[1],app)
        p.addWidget(self.gameslist)
        button(p,'Avvia con Steam',self.launch).setEnabled(bool(self.gameslist.count() and shutil.which('steam')))
        label(p,'Opzioni di avvio per Steam',18)
        self.flags=[]
        for cmd,t in [('prime-run','Usa la GPU NVIDIA'),('gamemoderun','GameMode  ·  ottimizzazione durante la partita'),('mangohud','MangoHud  ·  FPS e sensori in sovrimpressione')]:
            if cmd=='prime-run' and HW['vendor']!='NVIDIA':continue
            c=QCheckBox(t)
            c.setEnabled(bool(shutil.which(cmd)))
            self.flags.append((cmd,c))
            p.addWidget(c)
            c.toggled.connect(self.preview)
        self.command=label(p,'%command%',16,blue)
        button(p,'Copia opzioni',lambda:QApplication.clipboard().setText(self.command.text()))
        sub(p,'Incolla nelle proprietà del gioco su Steam, in Generali → Opzioni di avvio. Verifica prima le opzioni esistenti.')
        p.addStretch()
    def preview(self):
        self.command.setText(' '.join([cmd for cmd,c in self.flags if c.isChecked()]+['%command%']))
    def launch(self):
        if not QProcess.startDetached('/usr/bin/steam',['-applaunch',self.gameslist.currentData()])[0]:self.note('Avvio di Steam fallito')
    def system(self,l):
        p=panel(l)
        label(p,'Hardware e alimentazione',19,mint,650)
        label(p,HW['model']+'    /    '+HW['board']+'    /    BIOS '+HW['bios']).setWordWrap(True)
        sub(p,platform.freedesktop_os_release().get('PRETTY_NAME','Linux')+'    /    '+os.uname().release)
        full=num(B/'energy_full',1e6)
        design=num(B/'energy_full_design',1e6)
        if B.exists():label(p,f'Batteria    {fmt(full," Wh",1)} su {fmt(design," Wh",1)} di progetto    ·    '+fmt(100*full/design if full and design else None,' %'))
        self.storage=label(p)
        self.more=label(p)
        self.peaks=label(p)
        label(p,'Interfacce di controllo',18,blue,650)
        self.check=label(p)
        self.support=sub(p,'Rilevamento interfacce…')
        self.support.setWordWrap(True)
        self.access=button(p,'Autorizza ventole e profili HP',self.configure_access)
        self.access.setVisible(control_group() and (ROOT/'configura-hp').exists())
        self.refresh_access()
        sub(p,'Grafici degli ultimi 120 secondi. Il CSV contiene fino a 1.800 campioni della sessione corrente.')
        button(p,'Azzera cronologia e picchi',self.clear)
        p.addStretch()
    def refresh_access(self):
        self.access.setText('Revoca accesso rapido HP' if installed_control() else 'Autorizza ventole e profili HP')
    def configure_access(self):
        if self.busy:return
        enable=not installed_control()
        msg=('Consenti al gruppo victus nella sessione locale attiva di usare Automatiche, Massime e i quattro profili HP senza ulteriori password? KDE chiederà conferma per installare il controllo.' if enable else 'Rimuovere il controllo rapido e ripristinare le richieste di autorizzazione?')
        if QMessageBox.question(self,'Controllo HP',msg)!=QMessageBox.StandardButton.Yes:return
        self.begin_access(enable)
    def begin_access(self,enable):
        self.busy=True
        self.request_popup=False
        self.access.setEnabled(False)
        for group in self.controls.values():
            for b in group.values():b.setEnabled(False)
        self.note('Conferma la richiesta di KDE…')
        self.job(lambda:setup_access(enable),self.access_done)
    def access_done(self,result):
        self.access.setEnabled(True)
        self.refresh_access()
        self.monitor.next_check=0
        self.applied(result)
        if not isinstance(result,Exception):
            self.note('Accesso rapido HP attivo' if installed_control() else 'Accesso rapido HP revocato')
    def clear(self):
        self.log.clear()
        self.render_table()
        for _,_,g,_ in self.metrics.values():g.data.clear();g.update()
        self.peaks.clear()
        self.note('Cronologia azzerata')
    def export(self):
        path,_=QFileDialog.getSaveFileName(self,'Esporta campioni','victus.csv','CSV (*.csv)')
        if path and self.log:
            try:
                with open(path,'w',newline='') as f:
                    w=csv.DictWriter(f,self.log[0].keys(),delimiter=';')
                    w.writeheader()
                    w.writerows(self.log)
                self.note('CSV salvato')
            except OSError as e:self.note(str(e))
    def note(self,t):
        self.status.setText(QFontMetrics(self.status.font()).elidedText(t,Qt.TextElideMode.ElideRight,620))
        self.status.setToolTip(t)
    def job(self,fn,cb):
        j=Job(fn)
        self.jobs.add(j)
        j.done.connect(cb)
        j.finished.connect(lambda:self.jobs.discard(j))
        j.start()
    def apply(self,key,val):
        if self.busy:return
        self.request_popup=hasattr(self,'quickpanel') and self.quickpanel.isVisible()
        auth=route_for(self.monitor.caps,key,val)=='polkit'
        if auth and self.request_popup:self.quickpanel.hide()
        self.busy=True
        self.auto_hp.setEnabled(False)
        if hasattr(self,'quickpanel'):
            self.quickpanel.stamp.setText('Verifica in corso…')
            for opts in self.quickpanel.actions.values():
                for b in opts.values():b.setEnabled(False)
        self.note('Conferma la richiesta di KDE per il controllo HP…' if auth else 'Verifica in corso…')
        for opts in self.controls.values():
            for b in opts.values():b.setEnabled(False)
        self.slider.setEnabled(False)
        self.job(lambda:change(key,val),self.applied)
    def applied(self,r):
        self.busy=False
        if isinstance(r,Exception):
            self.monitor.next_check=0
            if self.request_popup:self.quickpanel.hide()
            if self.request_popup or self.isVisible():
                QMessageBox.warning(self if self.isVisible() else None,'Victus Pulse',str(r))
        self.note(str(r) if isinstance(r,Exception) else 'Modifica confermata dal sistema')
        self.tick()
    def tick(self):
        if self.polling:return
        self.polling=True
        tasks=self.isVisible() and self.stack.currentIndex()==1
        self.job(lambda:(self.monitor.sample(),processes() if tasks else None),self.update_data)
    def update_data(self,result):
        self.polling=False
        if isinstance(result,Exception):return self.note(str(result))
        d,rows=result
        if not self.log and not self.busy:self.note('Sensori in tempo reale   ·   Grafici 2 min')
        self.log.append(d)
        self.automate(d)
        self.clock.setText('Ultima lettura   '+d['ora'][-8:])
        self.ac.setText(power_label(d))
        for key,(v,t,g,s) in self.metrics.items():
            x=d[key+'_pct']
            v.setText(fmt(x,' %'))
            thermal=key!='ram' and self.temp_mode.isChecked()
            g.push(d[key+'_C'] if thermal else x)
            if key!='ram':t.setToolTip('Grafico temperatura' if thermal else 'Grafico utilizzo')
            if key=='ram':
                t.setText(fmt(d['tot_GiB'],' GiB',1))
                s.setText(fmt(d['ram_GiB'],' GiB in uso',1))
            else:
                t.setText(('↗  ' if thermal else '')+fmt(d[key+'_C'],' °C'))
                s.setText(fmt(d['cpu_MHz']/1000 if d['cpu_MHz'] else None,' GHz',2)+f'   ·   {ps.cpu_count() or 1} thread' if key=='cpu' else
                   'GPU in riposo' if d['gpu_riposo'] else fmt(d['gpu_W'],' W',1)+'   ·   '+fmt(d['vram_MiB'],' MiB VRAM'))
        self.rpm.setText('1    '+fmt(d['fan1'],' rpm')+'       2    '+fmt(d['fan2'],' rpm'))
        self.quick.setText('SSD   '+fmt(d['ssd_C'],' °C')+'        /        Lettura   '+fmt(d['lettura'],' MiB/s',1)+'        /        Scrittura   '+fmt(d['scrittura'],' MiB/s',1)+'        /        VRAM   '+fmt(d['vram_MiB'],' MiB')+' su '+fmt(d['vram_tot_MiB'],' MiB'))
        self.io.setText('Rete   ↓ '+fmt(d['download'],'',2)+'   ↑ '+fmt(d['upload'],' MiB/s',2))
        if not self.busy:
            caps=self.monitor.caps
            available=[t for k,t in [('hp','Profili HP'),('fan','Ventole'),('linux','Energia Linux')] if caps.get(k) and d[k]]
            if d['light'] is not None:available.append('Schermo')
            routes=caps.get('routes',{})
            auth='polkit' in routes.values()
            self.fan_hint.setText('KDE chiederà conferma per le ventole.' if routes.get('fan')=='polkit' else 'Auto affida entrambe le ventole al firmware HP.')
            self.refresh_access()
            protected=[modes[k] for k,r in caps.get('profile_routes',{}).items() if r=='polkit']
            if routes.get('fan')=='polkit':protected.append('ventole')
            via_linux=any(r.startswith('linux/') for r in caps.get('profile_routes',{}).values())
            self.profile_hint.setText('I profili rapidi regolano anche l’energia Linux.' if via_linux else 'Il cambio di energia può aggiornare anche il profilo HP.')
            self.support.setText('Controlli disponibili   ·   '+('   /   '.join(available) or 'Solo monitoraggio')+
                ('\nAutorizzazione KDE richiesta per '+', '.join(protected) if protected else '\nAccesso rapido HP attivo' if 'helper' in routes.values() else ''))
            for k,opts in self.controls.items():
                for v,b in opts.items():
                    b.setChecked(d[k]==v)
                    enabled=bool(d[k]) and v in caps.get(k,[])
                    b.setEnabled(enabled)
                    r=route_for(caps,k,v)
                    hint='Richiede autorizzazione KDE' if r=='polkit' else ''
                    if r.startswith('linux/'):hint='Energia Linux · '+power[r.split('/')[1]]
                    b.setToolTip(hint if enabled else 'Comando non supportato o servizio assente')
            self.slider.setEnabled(d['light'] is not None)
            if not self.light_timer.isActive() and not self.slider.isSliderDown() and d['light'] is not None:
                self.slider.setValue(d['light'])
                self.level.setText(str(d['light'])+' %')
        if hasattr(self,'quickpanel'):
            self.quickpanel.update_sample(d)
            tip='Victus Pulse  ·  '+modes.get(d['hp'],'—')+'\nCPU '+fmt(d['cpu_C'],' °C')+'   GPU '+fmt(d['gpu_C'],' °C')+'\n'+fans.get(d['fan'],'—')+'   '+fmt(d['fan1'])+' / '+fmt(d['fan2'],' rpm')
            if self.tray.toolTip()!=tip:self.tray.setToolTip(tip)
        self.livefans.setText('HP   /   '+modes.get(d['hp'],'—')+'    ·    '+fans.get(d['fan'],'—')+'    ·    '+fmt(d['fan1'])+' / '+fmt(d['fan2'],' rpm'))
        self.auto_hp.setEnabled(not self.busy and self.controls['fan']['2'].isEnabled() and d['fan']!='2')
        if self.stack.currentIndex()==6 and self.sources.currentIndex()==0:self.render_table()
        self.storage.setText('NVMe    '+fmt(d['ssd_C'],' °C')+'     /     Dischi    '+fmt(d['lettura'],' MiB/s letti',1)+'    '+fmt(d['scrittura'],' MiB/s scritti',1))
        self.more.setText(HW['gpu']+'    '+fmt(d['gpu_MHz'],' MHz')+'    /    '+fmt(d['vram_MiB'],' MiB')+' su '+fmt(d['vram_tot_MiB'],' MiB'))
        self.peaks.setText('Picchi    '+'      '.join(k.upper()+'  '+fmt(max((x[k+'_C'] for x in self.log if x[k+'_C'] is not None),default=None),' °C') for k in ('cpu','gpu')))
        self.check.setText('HP   '+modes.get(d['hp'],'—')+'     /     Linux   '+power.get(d['linux'],'—')+'     /     Ventole   '+fans.get(d['fan'],'—'))
        if rows is not None:
            table=self.table
            old=table.item(table.currentRow(),0)
            sel=old.data(Qt.ItemDataRole.UserRole) if old else None
            table.setCurrentCell(-1,-1)
            rows.sort(key=lambda r:r[self.sort.currentIndex()],reverse=True)
            table.setRowCount(min(60,len(rows)))
            for i,(cpu,ram,name,pid,born,nice) in enumerate(rows[:60]):
                for j,val in enumerate([name,str(pid),fmt(cpu,' %',1),fmt(ram),str(nice)]):
                    item=QTableWidgetItem(val)
                    item.setData(Qt.ItemDataRole.UserRole,(pid,born))
                    table.setItem(i,j,item)
                if (pid,born)==sel:table.selectRow(i)
    def setup_tray(self):
        self.quickpanel=QuickPanel(self)
        self.traymenu=QMenu(self)
        self.traymenu.addAction('Apri Victus Pulse',self.restore)
        self.traymenu.addSeparator()
        self.traymenu.addAction('Esci',self.exit_all)
        try:
            if 'KDE' not in os.getenv('XDG_CURRENT_DESKTOP',''):raise ImportError()
            from plasmatray import PlasmaTray
            self.tray=PlasmaTray(self)
            self.tray.show()
        except Exception as exc:
            if str(exc):print('Tray Qt:',exc,file=sys.stderr)
            self.tray=QSystemTrayIcon(self.windowIcon(),self)
            self.tray.setToolTip('Victus Pulse')
            self.tray.setContextMenu(self.traymenu)
            self.tray.activated.connect(self.tray_click)
            self.tray.show()
        QApplication.instance().aboutToQuit.connect(self.stop)
    def exit_all(self):
        self.quitting=True
        self.quickpanel.hide()
        self.hide()
        QApplication.quit()
    def tray_click(self,reason):
        if reason==QSystemTrayIcon.ActivationReason.Trigger:self.quickpanel.toggle()
        elif reason in (QSystemTrayIcon.ActivationReason.MiddleClick,QSystemTrayIcon.ActivationReason.DoubleClick):self.restore()
    def restore(self):
        if getattr(self,'quitting',False):return
        self.quickpanel.hide()
        if self.isMinimized():self.showNormal()
        else:self.show()
        self.raise_()
        self.activateWindow()
    def closeEvent(self,event):
        if not getattr(self,'quitting',False) and hasattr(self,'tray') and self.tray.isVisible() and QSystemTrayIcon.isSystemTrayAvailable():
            self.hide()
            event.ignore()
        else:
            self.stop()
            event.accept()
            QApplication.quit()
    def stop(self):
        if getattr(self,"stopped",False):return
        self.stopped=True
        self.timer.stop()
        self.light_timer.stop()
        if hasattr(self,'tray'):
            self.tray.hide()
            self.quickpanel.hide()
        for j in list(self.jobs):j.requestInterruption()
        for j in list(self.jobs):j.wait()
        self.pref.sync()

if __name__=='__main__':
    from PyQt6.QtNetwork import QLocalServer,QLocalSocket
    # XWayland supports absolute placement of a top-level popup next to Plasma's tray.
    if os.getenv('WAYLAND_DISPLAY') and os.getenv('DISPLAY') and 'KDE' in os.getenv('XDG_CURRENT_DESKTOP',''):
        os.environ.setdefault('QT_QPA_PLATFORM','xcb;wayland')
    app=QApplication(sys.argv)
    app.setStyle('Fusion')
    app.setDesktopFileName('it.victuspulse')
    app.setApplicationName('Victus Pulse')
    path=QStandardPaths.writableLocation(QStandardPaths.StandardLocation.RuntimeLocation)+'/victus-pulse'
    lock=QLockFile(path+'.lock')
    if not lock.tryLock(0):
        client=QLocalSocket()
        client.connectToServer(path)
        if client.waitForConnected(1000):client.disconnectFromServer()
        sys.exit(0)
    server=QLocalServer()
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
    QLocalServer.removeServer(path)
    if not server.listen(path):sys.exit(server.errorString())
    win=Pulse()
    def reopen():
        while server.hasPendingConnections():server.nextPendingConnection().deleteLater()
        win.restore()
    server.newConnection.connect(reopen)
    win.setup_tray()
    if server.hasPendingConnections():reopen()
    app.setQuitOnLastWindowClosed(False)
    if '--tray' not in sys.argv or not (win.tray.isVisible() and QSystemTrayIcon.isSystemTrayAvailable()):win.show()
    if '--configure-hp' in sys.argv and not installed_control() and control_group():
        win.navgroup.button(3).click()
        QTimer.singleShot(800,win.configure_access)
    sys.exit(app.exec())
