"""StatusNotifierItem with the activation coordinates supplied by Plasma."""
import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from PyQt6.QtCore import QPoint, QTimer
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QImage

SNI='org.kde.StatusNotifierItem'
WATCH='org.kde.StatusNotifierWatcher'
PROPS='org.freedesktop.DBus.Properties'
MENU='com.canonical.dbusmenu'

class Menu(dbus.service.Object):
    def __init__(self,bus,owner):
        self.owner=owner
        super().__init__(bus,'/Menu')
    def item(self,i):
        return dbus.Dictionary([('label',['','Open Victus Pulse','Quit Victus Pulse'][i])],signature='sv')
    @dbus.service.method(MENU,in_signature='iias',out_signature='u(ia{sv}av)')
    def GetLayout(self,parent,depth,names):
        children=dbus.Array([],signature='v')
        if parent==0 and depth!=0:
            for i in [1,2]:
                children.append(dbus.Struct((dbus.Int32(i),self.item(i),dbus.Array([],signature='v')),signature='ia{sv}av',variant_level=1))
        return 1,(parent,{},children)
    @dbus.service.method(MENU,in_signature='aias',out_signature='a(ia{sv})')
    def GetGroupProperties(self,ids,names):
        return [(i,self.item(i)) for i in ids if i in (1,2)]
    @dbus.service.method(MENU,in_signature='i',out_signature='b')
    def AboutToShow(self,i):
        return False
    @dbus.service.method(MENU,in_signature='isvu',out_signature='')
    def Event(self,i,event,data,timestamp):
        if event=='clicked':
            if i==1:self.owner.restore()
            if i==2:QTimer.singleShot(0,self.owner.exit_all)
    @dbus.service.method(MENU,in_signature='a(isvu)',out_signature='ai')
    def EventGroup(self,events):
        for args in events:self.Event(*args)
        return []
    @dbus.service.method(PROPS,in_signature='ss',out_signature='v')
    def Get(self,iface,name):
        return {'Version':dbus.UInt32(4),'TextDirection':'ltr','Status':'normal'}[name]

class PlasmaTray(dbus.service.Object):
    def __init__(self,owner):
        self.owner=owner
        self.bus=dbus.SessionBus(private=True,mainloop=DBusGMainLoop())
        self.menu=Menu(self.bus,owner)
        self.tip='Victus Pulse'
        self.active=False
        self.icons=dbus.Array([],signature='(iiay)')
        for n in (16,22,32,48):
            img=owner.windowIcon().pixmap(n,n).toImage().convertToFormat(QImage.Format.Format_RGBA8888)
            data=img.constBits().asstring(img.sizeInBytes())
            argb=bytearray(len(data))
            for i in range(4):argb[i::4]=data[(i+3)%4::4]
            self.icons.append((img.width(),img.height(),dbus.ByteArray(argb)))
        super().__init__(self.bus,'/StatusNotifierItem')
        self.watch=self.bus.watch_name_owner(WATCH,self.register)
    def register(self,name):
        self.active=False
        if name:
            obj=self.bus.get_object(WATCH,'/StatusNotifierWatcher',introspect=False)
            obj.RegisterStatusNotifierItem('/StatusNotifierItem',dbus_interface=WATCH,timeout=2)
            self.active=True
    def show(self):
        self.register(self.bus.name_has_owner(WATCH))
        if not self.active:raise RuntimeError('KDE’s system tray is unavailable.')
    def hide(self):
        self.active=False
        self.watch.cancel()
        self.bus.close()
    def isVisible(self):return self.active
    def toolTip(self):return self.tip
    def setToolTip(self,tip):
        self.tip=tip
        if self.active:self.NewToolTip()
    @dbus.service.signal(SNI,signature='')
    def NewToolTip(self):pass
    @dbus.service.method(PROPS,in_signature='s',out_signature='a{sv}')
    def GetAll(self,iface):
        return dict(Category='Hardware',Id='it.victuspulse',Title='Victus Pulse',Status='Active',
            WindowId=dbus.UInt32(0),IconName='',IconPixmap=self.icons,ItemIsMenu=False,
            Menu=dbus.ObjectPath('/Menu'),ToolTip=dbus.Struct(('',dbus.Array([],signature='(iiay)'),'Victus Pulse',self.tip),signature='sa(iiay)ss'))
    @dbus.service.method(PROPS,in_signature='ss',out_signature='v')
    def Get(self,iface,name):
        return self.GetAll(iface).get(name,'')
    @dbus.service.method(SNI,in_signature='ii',out_signature='')
    def Activate(self,x,y):
        self.owner.quickpanel.toggle(QPoint(x,y))
    @dbus.service.method(SNI,in_signature='ii',out_signature='')
    def SecondaryActivate(self,x,y):
        self.owner.restore()
    @dbus.service.method(SNI,in_signature='ii',out_signature='')
    def ContextMenu(self,x,y):
        self.owner.traymenu.popup(QPoint(x,y))
    @dbus.service.method(SNI,in_signature='is',out_signature='')
    def Scroll(self,delta,orientation):pass
