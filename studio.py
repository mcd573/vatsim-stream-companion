"""Validated, separately persisted header layouts."""
import json,re
TYPES=('Callsign','Facility','Frequency','ATIS','Session','UTC','Local','Arrivals','Departures','PTT','Network','Text','Separator')
def validate(v):
    if not isinstance(v,dict) or type(v.get('enabled')) is not bool:raise ValueError('Invalid layout')
    def color(x):
        if not isinstance(x,str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',x):raise ValueError('Invalid color')
        return x
    def integer(x,lo,hi):
        if type(x) is not int or not lo<=x<=hi:raise ValueError('Invalid number')
        return x
    items=v['items']
    if not isinstance(items,list) or len(items)>40:raise ValueError('Too many widgets')
    out=[]
    for a in items:
        if a['type'] not in TYPES:raise ValueError('Invalid widget')
        x=integer(a['x'],0,1919);y=integer(a['y'],0,109)
        w=integer(a['w'],1,1920-x);h=integer(a['h'],1,110-y)
        if a['align'] not in ('left','center','right') or a['font'] not in ('inherit','Arial','Segoe UI','Consolas','Rajdhani','Orbitron','Barlow Condensed','Share Tech Mono'):raise ValueError('Invalid style')
        if not isinstance(a['label'],str) or len(a['label'])>80 or not isinstance(a['text'],str) or len(a['text'])>160:raise ValueError('Invalid text')
        airport=a.get('airport','')
        if not isinstance(airport,str) or not re.fullmatch(r'(?:[A-Z0-9]{3,4})?',airport):raise ValueError('Invalid ATIS airport')
        out.append(dict(airport=airport,type=a['type'],x=x,y=y,w=w,h=h,size=integer(a['size'],8,100),color=color(a['color']),background=color(a['background']),opacity=integer(a['opacity'],0,100),border=integer(a['border'],0,10),borderColor=color(a['borderColor']),radius=integer(a['radius'],0,55),align=a['align'],font=a['font'],label=a['label'],text=a['text']))
    return dict(enabled=v['enabled'],background=color(v['background']),opacity=integer(v['opacity'],0,100),items=out)
DEFAULT=dict(enabled=False,background='#120d2b',opacity=100,items=[])
