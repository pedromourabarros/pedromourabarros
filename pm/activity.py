"""Render public GitHub activity in desktop and narrow layouts."""
from collections import Counter
from datetime import date, timedelta
from html import escape
from pathlib import Path
import json
import os
import urllib.request

OUT = Path(__file__).parent
COLORS = ['#9981ff','#53dcec','#5988ff','#61e5b2','#ef92ce','#ffb766','#abbccd','#7b97ae']
MONTHS = 'jan fev mar abr mai jun jul ago set out nov dez'.split()


def fetch():
    query = """query {
      user(login:"pedromourabarros") {
        contributionsCollection {
          totalCommitContributions
          contributionCalendar { weeks { contributionDays { date contributionCount } } }
        }
        repositories(first:100, privacy:PUBLIC, ownerAffiliations:[OWNER]) {
          totalCount nodes {primaryLanguage {name}}
        }
      }
    }"""
    req = urllib.request.Request('https://api.github.com/graphql',
        data=json.dumps({'query':query}).encode(),
        headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'], 'User-Agent':'profile-activity'})
    with urllib.request.urlopen(req, timeout=30) as response:
        result = json.load(response)
    if result.get('errors'):
        raise ValueError(result['errors'])
    user = result['data']['user']
    repos = user['repositories']
    if len(repos['nodes']) != repos['totalCount']:
        raise ValueError('Paginar repositórios antes de atualizar')
    langs = Counter(r['primaryLanguage']['name'] for r in repos['nodes'] if r['primaryLanguage'])
    activity = user['contributionsCollection']
    counts = {date.fromisoformat(d['date']):d['contributionCount']
              for w in activity['contributionCalendar']['weeks'] for d in w['contributionDays']}
    draw(counts, langs, repos['totalCount'], activity['totalCommitContributions'])


def draw(counts, langs, repos, commits=None):
    end = max(counts)
    start = min(counts)
    first = start - timedelta(days=(start.weekday()+1)%7)
    days = sorted(counts)
    peak = max(days, key=counts.get)
    active = [d for d in days if counts[d]]
    total = sum(counts.values())
    weeks = len({(d-first).days//7 for d in active})
    label = 'contribuições' if commits is not None else 'commits'
    for mobile in [False, True]:
        w = 380 if mobile else 880
        def save(name, height, body, title):
            svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {height}" width="{w}" height="{height}">
<title>{escape(title)}</title>
<defs><linearGradient id="g" x2="1" y2=".4"><stop stop-color="#b29aff"/><stop offset="1" stop-color="#51e9f3"/></linearGradient></defs>
<rect x=".7" y=".7" width="{w-1.4}" height="{height-1.4}" rx="15" fill="#11141f" stroke="#303447"/>
<g font-family="Segoe UI,Arial,sans-serif">{body}</g></svg>'''
            suffix = '-mobile' if mobile else ''
            (OUT/f'activity-{name}{suffix}.svg').write_text(svg,encoding='utf-8')

        def txt(x,y,s,size=15,c='#b8c3d9',bold=400,anchor='start'):
            return f'<text x="{x}" y="{y}" font-size="{size}" fill="{c}" font-weight="{bold}" text-anchor="{anchor}">{escape(str(s))}</text>'

        def box(x,y,b,h,c,r=2):
            return f'<rect x="{x}" y="{y}" width="{b}" height="{h}" rx="{r}" fill="{c}"/>'

        def header(s):
            return txt(23,34,'$',16,'#53dcec',700)+txt(42,34,s,15,'#e0e6fa',600)

        stats = [(total,label), (commits,'commits') if commits is not None else (weeks,'semanas ativas'),
                 (repos,'repos públicos'),(len(active),'dias ativos')]
        cols = 2 if mobile else 4
        s = ''
        for i,(value,caption) in enumerate(stats):
            x = w/cols*(i%cols+.5)
            y = 54+83*(i//cols)
            if i%cols:
                s += box(x-w/cols/2,y-29,1,54,'#2a3042')
            s += txt(x,y,value,33,'url(#g)',700,'middle')+txt(x,y+24,caption,14,anchor='middle')
        h = 205 if mobile else 129
        s += txt(w/2,h-17,f'{start:%d/%m/%Y}  —  {end:%d/%m/%Y}   ·   GitHub público',12,'#96a5c0',400,'middle')
        save('stats',h,s,' · '.join(f'{v} {k}' for v,k in stats))

        items = sorted(langs.items(),key=lambda a:(-a[1],a[0]))
        if len(items)>8:
            items = items[:7]+[('Outras',sum(v for _,v in items[7:]))]
        s = header('Linguagem principal por repositório')
        x = 23
        for i,(lang,n) in enumerate(items):
            b = (w-46)*n/sum(langs.values())
            s += box(x,55,max(1,b-2),12,COLORS[i],2)
            x += b
            a,y = 24+(i%cols)*(w-46)/cols,99+29*(i//cols)
            s += box(a,y-10,10,10,COLORS[i],5)+txt(a+17,y,f'{lang}  ·  {n}',14)
        save('langs',124+29*((len(items)-1)//cols),s,'Linguagens nos repositórios classificados')

        s = header(f'{label.capitalize()} por dia')
        step = 11 if mobile else 15
        per = 28 if mobile else 54
        for d in days:
            week,j = divmod((d-first).days,7)
            x,y = 47+step*(week%per),71+step*j+123*(week//per)
            if d.day==1 and week%per<per-1:
                s += txt(x,y-step*j-9,MONTHS[d.month-1],11)
            if week%per==0 and j in (1,3,5):
                s += txt(13,y+10,['','seg','','qua','','sex'][j],11)
            n=counts[d]
            colors=['#202638','#433d84','#6560d7','#9e88ff','#4dddef']
            s += box(x,y,step-2,step-2,colors[min(4,n.bit_length())])
        h=309 if mobile else 223
        s+=txt(22,h-17,'Menos',12)
        for i,c in enumerate(colors):
            s+=box(65+i*15,h-27,12,12,c)
        s+=txt(145,h-17,'Mais',12)+txt(w-20,h-17,'Últimos 12 meses',12,anchor='end')
        save('calendar',h,s,'Calendário de '+label)

        s=header('Atividade em 3D')
        scale=.53 if mobile else 1
        s+=f'<g transform="translate({16 if mobile else 28},46) scale({scale})">'
        for d in sorted(days, key=lambda d: (-((d-first).days//7),(d-first).days%7)):
            i,j=divmod((d-first).days,7)
            x,y=11*i+10*j,150-1.55*i+5*j
            n=counts[d]
            z=round(62*(n/max(1,counts[peak]))**.5)
            if n:
                s+=f'<path fill="#5049c6" d="M{x-10} {y}v-{z}l10 4v{z}z"/><path fill="#207bb7" d="M{x} {y+4}v-{z}l10 -4v{z}z"/>'
            color='#6ceafa' if n else '#242b40'
            s+=f'<path fill="{color}" stroke="#11141f" stroke-width=".65" d="M{x-10} {y-z}l10 -4 10 4 -10 4z"/>'
        s+='</g>'
        for i,(v,k) in enumerate([(counts[peak],f'pico em {peak:%d/%m}'),(weeks,'semanas ativas'),
                                (f'{total/max(1,len(active)):.1f}'.replace('.',','),'por dia ativo')]):
            x,y=(w/6*(2*i+1),187) if mobile else (716,78+61*i)
            anchor='middle' if mobile else 'start'
            s+=txt(x,y,v,23,'url(#g)',700,anchor)+txt(x,y+18,k,12 if mobile else 14,anchor=anchor)
        save('depth',228 if mobile else 251,s,'Altura por dia de atividade')


if __name__ == '__main__':
    fetch()
