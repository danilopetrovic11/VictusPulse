"""Public Wallhaven search, safe-for-work results only."""
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import NamedTemporaryFile
from PyQt6.QtCore import QSize, Qt, QThread
from PyQt6.QtGui import QImage, QImageReader

BASE='https://wallhaven.cc'
def fetch(url,limit,params=None):
    import requests
    with requests.get(url,params=params,timeout=(4,9),stream=True,allow_redirects=False) as r:
        if r.status_code==429:raise RuntimeError('Wallhaven is limiting requests. Wait a minute and try again.')
        if r.status_code!=200:raise RuntimeError(f'Wallhaven unavailable (HTTP {r.status_code}).')
        data=bytearray()
        for block in r.iter_content(65536):
            if len(data)+len(block)>limit:raise ValueError(f'This file exceeds the {limit // 1048576} MiB download limit.')
            data.extend(block)
        return bytes(data)

def search(query,sort,page,root):
    import json
    params={'purity':'100','sorting':sort,'page':page}
    if query:params['q']=query
    result=json.loads(fetch(BASE+'/api/v1/search',2**21,params))
    meta=result['meta']
    thread=QThread.currentThread()
    def thumb(d):
        if thread.isInterruptionRequested():return
        try:
            code=d['id']
            if d['purity']!='sfw' or not re.fullmatch('[a-z0-9]{6}',code):return
            url=d['path']
            if not re.fullmatch(r'https://w\.wallhaven\.cc/full/'+code[:2]+'/wallhaven-'+code+r'\.(?:jpg|png|webp)',url):return
            size=QSize(int(d['dimension_x']),int(d['dimension_y']))
            if not size.isValid():return
            small=d['thumbs']['original']
            if small!=f'https://th.wallhaven.cc/orig/{code[:2]}/{code}.jpg':return
            img=QImage.fromData(fetch(small,2**21),'JPEG')
            if img.isNull():return
            img=img.scaled(262,146,Qt.AspectRatioMode.KeepAspectRatioByExpanding,Qt.TransformationMode.SmoothTransformation)
            return str(root/Path(url).name),size,img.copy((img.width()-262)//2,(img.height()-146)//2,262,146),url
        except Exception:return
    with ThreadPoolExecutor(max_workers=5) as pool:
        items=[x for x in pool.map(thumb,result['data'][:24]) if x]
    return items,max(1,int(meta['last_page'])),int(meta['total']),len(result['data'])-len(items)

def download(path,url):
    p=Path(path)
    p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists():
        if QImageReader(str(p)).canRead():return path
        raise RuntimeError('Pulse can’t open the existing wallpaper. Move it out of the folder and try again.')
    data=fetch(url,50*1024**2)
    if QThread.currentThread().isInterruptionRequested():raise RuntimeError('Operation cancelled')
    with NamedTemporaryFile(dir=p.parent,delete=False) as tmp:
        temp=Path(tmp.name)
        try:
            tmp.write(data)
            tmp.flush()
            reader=QImageReader(str(temp))
            if bytes(reader.format()) not in (b'jpeg',b'png',b'webp') or reader.read().isNull():
                raise RuntimeError('Unsupported format or image too large.')
            p.hardlink_to(temp)
        finally:temp.unlink(missing_ok=True)
    return path
