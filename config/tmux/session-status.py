#!/usr/bin/env python3
"""Display-only bounded session list; never switches or modifies a session."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"lib/dots"))
import codex_attention
from harness_indicators import numeral_text
from status_styles import alert_badge, preferences, style, span, surrounds, glyph, format_for, cells, divider


def render(rows,current,width,prefs=None,attention=None):
    prefs=preferences() if prefs is None else prefs
    cfg=prefs.get('options',{}).get('session',{});fmt=format_for('session',prefs)
    attention=attention or {}
    def alert_style(kind,base=''):
        base=style('window.attention',base+'#[fg=brightred,bold,nodim]',prefs)
        if kind in ('finished','plan_ready'):
            base=style('session.finished',base+'#[fg=brightgreen]',prefs)
            return style('session.plan_ready',base+'#[fg=yellow]',prefs) if kind=='plan_ready' else base
        return style('session.alert',base,prefs)
    def overflow(rows, text):
        kind=codex_attention.alert_type(row[3] for row in rows)
        return alert_style(kind)+text+'#[default]' if kind else text
    entries=[]
    for row in rows:
        identity,name,label,number,alerts,data=row
        if not re.fullmatch(r'\$[0-9]+',identity):continue
        try:metadata=json.loads(data)
        except (ValueError,TypeError):metadata={}
        if not isinstance(metadata,dict):metadata={}
        projects=metadata.get('projects',[])
        automatic=isinstance(projects,list) and metadata.get('auto') is True
        if automatic and len(projects)>1:
            if identity==current:return ''
            continue
        kind='regular' if alerts else attention.get(identity)
        state=('alert' if kind=='regular' else kind) if kind else 'active' if identity==current else 'inactive'
        roles=[]
        if automatic and len(projects)==1 and not kind:
            roles.append('window.project.'+state)
        roles.append('session')
        if not kind:roles.append('session.'+state)
        base='#[default]'
        for role in roles:base=style(role,base,prefs)
        if kind:base=alert_style(kind,base)
        def session_span(part,text,parent=base):
            parent=style('session.'+part,parent,prefs)
            if state=='plan_ready':
                parent=style('session.finished.'+part,parent,prefs)
            return span('session.'+state+'.'+part,text,parent,prefs)
        repository=metadata.get('repository',{})
        if not isinstance(repository,dict):repository={}
        if not isinstance(projects,list) or len(projects)!=1:repository={}
        host=repository.get('host','')
        repository_base=style('hosts.'+host,style('session.repository',base,prefs),prefs) if cfg.get('repository_color') and repository and not kind else base
        if cfg.get('name_source','workspace')=='workspace':name=label or name
        elif cfg.get('name_source')=='repository':
            try:
                roots=metadata.get('projects',[])
                if len(roots)==1:name=Path(roots[0]).name or name
            except (ValueError,AttributeError,TypeError):pass
        pieces=[]
        icon=glyph('session.default','',prefs)
        number=numeral_text(number,cfg.get('digits','decimal')) if number else ''
        for part,text,visible in (('number',number,cfg.get('show_number',True)),('icon',icon,True),('name',name,cfg.get('show_name',True))):
            if not visible or not text:continue
            settings=fmt.get(part,{})
            pieces.append(session_span(part,settings.get('before','')+text+settings.get('after',''),repository_base if part in ('icon','name') else base))
        if not pieces:
            if not kind:continue
            pieces.append('!')
        body=session_span('spacer',fmt.get('spacer',' ')).join(pieces)
        before,after=surrounds('session',state,base,prefs,*roles)
        text=before+body+after+'#[default]'
        entries.append((identity,text,cells(text),kind))
    if not entries or width<=0:return ''
    selected=next((i for i,row in enumerate(entries) if row[0]==current),0)
    separator=divider('session.spacer',fmt.get('separator',''),prefs)
    gap=cells(separator)
    left,right=selected,selected+1
    if entries[selected][2]>width:
        # Preserve unread attention even when the current name cannot fit.
        kind=codex_attention.alert_type(row[3] for row in entries)
        if kind:return alert_badge('session',kind,'!',alert_style(kind),prefs,width)
        return span('session.active',current[:width],prefs=prefs)
    while True:
        candidates=[(a,b) for a,b in ((left-1,right),(left,right+1)) if a>=0 and b<=len(entries) and sum(r[2] for r in entries[a:b])+gap*(b-a-1)+(gap+1)*((a>0)+(b<len(entries)))<=width]
        if not candidates:break
        left,right=min(candidates,key=lambda p:abs(selected-p[0]-(p[1]-selected-1)))
    result=[r[1] for r in entries[left:right]]
    spare=width-sum(r[2] for r in entries[left:right])-gap*(right-left-1)
    if left and spare>=gap+1:result.insert(0,overflow(entries[:left],'<'));spare-=gap+1
    if right<len(entries) and spare>=gap+1:result.append(overflow(entries[right:],'>'))
    return separator.join(result)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--socket',required=True);parser.add_argument('--current',required=True);parser.add_argument('--width',type=int,default=31)
    args=parser.parse_args()
    # session_alerts lists indices. Use stable window IDs to distinguish a
    # Codex bell from a separate shell's warning in the same session.
    native='#{?session_alerts,#{W:#{?#{E:@dots-window-native-alert},#{window_id} ,}},}'
    fmt='\t'.join(('#{session_id}','#{session_name}','#{@dots-workspace-label}',
                   '#{@dots-session-number}',native,'#{@dots-workspace-data}','#{session_created}'))
    result=subprocess.run(['tmux','-S',args.socket,'list-sessions','-F',fmt],capture_output=True,text=True,timeout=1)
    if result.returncode or len(result.stdout)>65536:return ''
    rows=[line.split('\t') for line in result.stdout.splitlines()]
    rows=[r for r in rows if len(r)==7 and r[-1].isdigit()]
    key=codex_attention.socket_key(args.socket)
    sessions={(s['id'],s['created']):s for s in codex_attention.sessions(codex_attention.load())
              if s['key']==key}
    alerts={}
    for row in rows:
        session=sessions.get((row[0],int(row[-1])))
        if session:
            windows={pane['window'] for pane in session['panes']}
            row[4]=bool(set(row[4].split())-windows)
            alerts[row[0]]=session['alert_type']
    return render([r[:6] for r in rows],args.current,min(4096,max(0,args.width)),attention=alerts)


if __name__=='__main__':
    try:print(main())
    except (OSError,ValueError,subprocess.SubprocessError):print('')
