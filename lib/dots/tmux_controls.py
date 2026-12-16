"""Compile literal component preferences into owned tmux options."""
import re
from harness_indicators import DIGITS, HARNESSES, MODES, marker_gap, marker_text, template_parts

ATTRS={'bold':'bold','dim':'dim','italic':'italics','underline':'underscore','reverse':'reverse','strikethrough':'strikethrough'}
STATES=('active','inactive','alert','finished','plan_ready')
SPANS=('number','icon','name','surround','spacer')
ROLES={'session','session.repository','clock.icon','clock.text','clock.surround','clock.spacer','git.surround'}
ROLES.update('battery.'+part for part in ('icon','text','surround','spacer'))
ROLES.update('battery.'+state+'.'+part for state in ('critical','low','normal','charging','unknown') for part in ('icon','text'))
for component,states,spans in (('tabs',STATES,('number','icon','surround','spacer')),
                               ('session',STATES,SPANS),('window',('active','inactive','attention','finished','plan_ready'),SPANS)):
    ROLES.update(component+'.'+part for part in spans)
    ROLES.update(component+'.'+state+suffix for state in states for suffix in ('',*('.'+part for part in spans)))
ROLES.update('indicators.'+name+suffix for name in ('copy','prefix','zoom','open','working','thinking','plan','plan_idle','waiting','question','attention','finished','plan_ready') for suffix in ('','.surround','.spacer'))
ROLES.update('hosts.'+host for host in ('github','gitlab','bitbucket'))
ROLES.update('codex_usage'+suffix for suffix in ('', '.good', '.medium', '.low', '.critical', '.unknown', '.icon', '.text', '.surround', '.spacer', '.git_separator'))
ICONS={'codex_usage','clock.fixed','clock.day','clock.night','clock.unknown','session.default','window.default','status.open','status.question'}
ICONS.update(('status.thinking','status.plan','status.plan_idle','status.plan_ready'))
ICONS.update('battery.'+state for state in ('critical','low','normal','charging','unknown'))


ICONS.update('harness.'+name for name in HARNESSES)
FOREGROUNDS={'indicators.subagents', *('indicators.editor.'+mode for mode in MODES)}
FOREGROUNDS.update('harness.'+name+'.'+state for name in HARNESSES
                   for state in ('open','working','thinking','waiting','plan','plan_idle',
                                 'question','attention','finished','plan_ready'))


def literal(text):
    return str(text).replace('#','##')


def quote(text):
    return "'"+text.replace("'","'\\''")+"'"


def tmux_color(styles,value,background=False):
    from style_config import ALIASES
    value=styles.color(value,'default' if background else 'foreground')
    value=ALIASES.get(value,value)
    return {'foreground':'default','background':'default','reset':'default','muted':'brightblack','bright_foreground':'brightwhite'}.get(value,value.replace('bright_','bright'))


def style(styles,role,fallback='',fields=None):
    result=[]
    for field,value in styles.style(role,app='tmux').items():
        if fields is not None and field not in fields:continue
        if field in ('fg','bg'):result.append(field+'='+tmux_color(styles,value,field=='bg'))
        elif field in ATTRS:result.append(('' if value else 'no')+ATTRS[field])
    return fallback+('#['+','.join(result)+']' if result else '')


def compile_options(root,selected,source,styles=None):
    from config_values import Controls
    from style_config import Styles
    styles=styles or Styles(root,selected)
    values=Controls(root,selected).values
    cfg=values.get('apps',{}).get('tmux',{})
    fmt=values.get('formatting',{}).get('apps',{}).get('tmux',{})
    original={m[1]:m[2] for line in source.splitlines() if (m:=re.fullmatch(r"\s*set -g ([^ ]+) '(.*)'",line))}
    options={}
    # These source-owned predicates also need visual-only refresh on existing
    # servers, without sourcing bindings, hooks or starting workers.
    for key in ('@dots-codex-usage-segment','@dots-gitmux-space','@dots-gitmux-width','@dots-gitmux-body','@dots-gitmux-clipped',
                '@dots-window-marker-before','@dots-window-marker-after','@dots-window-styled-marker',
                '@dots-session-multi','@dots-window-name','@dots-windows-visible',
                '@dots-window-codex-question','@dots-window-native-alert','@dots-window-codex-finished',
                '@dots-window-alert','@dots-window-alert-style',
                '@dots-window-claude','@dots-window-pi','@dots-window-blocked',
                '@dots-window-agents','@dots-window-editor','@dots-window-editor-pid',
                '@dots-window-editor-static',
                '@dots-window-codex-thinking','@dots-window-codex-plan','@dots-window-codex-plan-ready'):
        options[key]=original.get(key,'')
    options['@dots-icon-status-open']=literal(styles.icon('status.open','',app='tmux'))
    options['@dots-icon-status-question']=literal(styles.icon('status.question','',app='tmux'))
    fragments,literals={},{}
    def stored(text):
        if not text:
            return ''
        key=fragments.setdefault(text,'@dots-config-fragment-'+str(len(fragments)))
        options[key]=text
        return '#{E:'+key+'}'
    def choice(predicate,yes,no=''):
        return '#{?'+predicate+','+stored(yes)+','+stored(no)+'}'
    def lit(text):
        # The value is expanded after the enclosing conditional is parsed.
        # Commas, braces and #() in user text cannot become format syntax.
        if not text:
            return ''
        key=literals.setdefault(text,'@dots-config-literal-'+str(len(literals)))
        options[key]=literal(text)
        return '#{'+key+'}'
    def state_style(role,base=''):
        generic=style(styles,role,base)
        if role.startswith('window.') and role.split('.')[1] in SPANS:
            part=role.split('.')[1]
            variants=[style(styles,'window.'+state+'.'+part,generic) for state in ('attention','active','inactive','finished')]
            ready=style(styles,'window.plan_ready.'+part,variants[3])
            if variants!=[generic]*4 or ready!=generic:
                finished=choice('#{E:@dots-window-codex-plan-ready}',ready,variants[3]) if ready!=variants[3] else variants[3]
                return choice('#{E:@dots-window-codex-finished}',finished,choice('#{E:@dots-window-alert}',variants[0],choice('window_active',variants[1],variants[2])))
        if role.startswith('session.') and role.split('.')[1] in SPANS:
            return style(styles,'session.active.'+role.split('.')[1],generic)
        return generic
    def span(role,text,base=''):
        if not text:
            return ''
        selected_style=base
        for name in (role,) if isinstance(role,str) else role:
            selected_style=state_style(name,selected_style)
        return stored('#[default]'+selected_style+text+'#[default]'+base) if selected_style!=base else text
    def surround(component,text,state=None,base=None):
        data=fmt.get(component,{})
        if state:data=dict(data,**data.get(state,{}))
        base=base or ('#{E:@dots-window-style}' if component=='windows' else '#{E:@dots-session-style}' if component=='session' else '#[default]')
        role=('window' if component=='windows' else component)
        return span(role+'.surround',lit(data.get('before',' ')),base)+text+span(role+'.surround',lit(data.get('after',' ')),base)
    def part(component,name,text,base):
        data=fmt.get(component,{}).get(name,{})
        role=('window' if component=='windows' else component)+'.'+name
        return span(role,lit(data.get('before',''))+text+lit(data.get('after','')),base)
    def color(role,default):return tmux_color(styles,styles.style(role,app='tmux').get('fg',default))
    def indicator(names,text,base,restore='#[default]',*,overlay=''):
        if not text and names not in ('copy','prefix','zoom'):return ''
        if isinstance(names,str):names=(names,)
        data={}
        for name in names:
            formatting=fmt.get('indicators',{}).get('attention' if name=='finished' else name,{})
            data.update((k,v) for k,v in formatting.items() if v is not None)
            base=style(styles,'indicators.'+name,base)
        base+=overlay
        surrounds=['indicators.'+name+'.surround' for name in names]
        spacers=['indicators.'+name+'.spacer' for name in names]
        return (base+span(surrounds,lit(data.get('before','')),base)+text+
                span(surrounds,lit(data.get('after','')),base)+
                span(spacers,lit(data.get('spacer','')),base)+restore)

    # Bind the count to the winner's snapshot. Keep arbitrary literal spans
    # in data options so even commas, closing braces and #() stay inert.
    settings=cfg.get('indicators',{})
    counts=settings.get('subagents',{})
    agents='#{E:@dots-window-agents}'
    digits=DIGITS[counts.get('digits','decimal')]
    replace=';'.join('s/'+str(i)+'/'+d+'/g' for i,d in enumerate(digits))
    options['@dots-agent-digits']=agents if digits==DIGITS['decimal'] else '#{'+replace+':'+agents+'}'
    parts=template_parts(counts.get('format','none'))
    options['@dots-agent-count']='#{E:@dots-agent-digits}'.join(lit(part) for part in parts)
    count_style=style(styles,'indicators.subagents')
    icons={key:styles.icon(key,None,app='tmux') for key in ICONS|{'status.working','status.waiting'}}
    icons={k:v for k,v in icons.items() if v is not None}
    restore='#{E:@dots-window-style}'
    def marker(name,*layers,suffix=None,editor=False):
        state=layers[0]
        if state in ('attention','finished'):
            base='#{E:@dots-window-alert-style}'
        else:
            base=style(styles,'icons.status.'+state,style(styles,'status.'+state))
            if state=='question':base=restore+base
        variants={}
        for harness in HARNESSES:
            text=marker_text(harness,layers,suffix,settings,icons)
            overlay=''.join(style(styles,'harness.'+harness+'.'+layer) for layer in layers)
            if editor:overlay+='#{E:@dots-editor-style}'
            variants[harness]=(text,overlay)
        def render(text,overlay):
            glyph=lit(text)
            if counts.get('enabled',True):
                number=count_style+'#{E:@dots-agent-count}'
                if count_style:number+=base+''.join(style(styles,'indicators.'+x) for x in layers)+overlay
                if not glyph:
                    return choice(agents,indicator(layers,number,base,restore,overlay=overlay))
                glyph+=choice(agents,marker_gap(text)+number)
            return indicator(layers,glyph,base,restore,overlay=overlay)
        body=render(*variants['codex'])
        for harness in ('claude','pi'):
            if variants[harness]!=variants['codex']:
                body=choice('#{E:@dots-window-'+harness+'}',render(*variants[harness]),body)
        options['@dots-marker-'+name]=body
        return '#{E:@dots-marker-'+name+'}'
    plan='#{E:@dots-window-codex-plan}'
    thinking='#{E:@dots-window-codex-thinking}'
    def work_markers(wait):
        def job(name,*layers):
            return marker(name+'-wait' if wait else name,*layers,suffix='waiting' if wait else None)
        return choice(plan,
                      choice(thinking,job('plan-thinking','working','thinking','plan'),job('plan','working','plan')),
                      choice(thinking,job('thinking','working','thinking'),job('working','working')))
    def waiting(name,suffix):
        return choice(plan,marker('plan-'+name,'waiting','plan',suffix=suffix),marker(name,'waiting',suffix=suffix))
    idle=choice(plan,marker('plan-idle','open','plan_idle'),marker('open','open'))
    other=choice('#{E:@dots-window-codex-waiting}',waiting('waiting','waiting'),
                 choice('#{E:@dots-window-blocked}',waiting('blocked',None),idle))
    work=choice('#{E:@dots-window-codex-waiting}',work_markers(True),work_markers(False))
    activity=choice('#{E:@dots-window-codex-working}',work,other)
    if settings.get('editor',{}).get('enabled',True):
        mode='#{E:@dots-window-editor}'
        editor=''
        for value in MODES:
            editor=choice('#{==:'+mode+','+value+'}',style(styles,'indicators.editor.'+value),editor)
        options['@dots-editor-style']=editor
        activity=choice(mode,marker('editor','open',editor=True),activity)
    done=choice('#{E:@dots-window-codex-plan-ready}',marker('plan-ready','finished','plan_ready'),
                marker('finished','finished'))
    alert=choice('#{E:@dots-window-codex-finished}',done,choice('#{E:@dots-window-codex-waiting}',
                 marker('attention-wait','attention',suffix='waiting'),marker('regular','attention')))
    content=choice('#{E:@dots-window-codex-question}',marker('question','question',suffix='question'),
                   choice('#{E:@dots-window-alert}',alert,activity))
    options['@dots-window-marker']=choice('#{E:@dots-window-codex}',content)
    clock=cfg.get('clock',{});mode=clock.get('icon_mode','none');icon=''
    if mode=='fixed':icon=lit(styles.icon('clock.fixed','',app='tmux'))
    elif mode=='daylight':
        icons=[lit(styles.icon('clock.'+state,'',app='tmux')) for state in ('day','night','unknown')]
        icon='#{?#{==:#{E:@dots-termux-daylight},day},'+icons[0]+',#{?#{==:#{E:@dots-termux-daylight},night},'+icons[1]+','+icons[2]+'}}'
    options['@dots-termux-daylight-fg']='#{?#{==:#{E:@dots-termux-daylight},day},'+color('daylight.day','yellow')+',#{?#{==:#{E:@dots-termux-daylight},night},'+color('daylight.night','blue')+',#{@dots-termux-fg}}}'
    clockbase='#[bold,bg=#{@dots-termux-clock-bg},fg=#{E:@dots-termux-daylight-fg}]'
    options['@dots-config-clock-time']=literal(literal(fmt.get('clock',{}).get('format','%-I:%M')))
    time=span('clock.text','#{T:@dots-config-clock-time}',clockbase)
    icontext=span('clock.icon',icon,clockbase)+choice('#{!=:'+icon+',}',span('clock.spacer',lit(fmt.get('clock',{}).get('spacer',' ')),clockbase)) if icon else ''
    options['@dots-config-clock']=clockbase+surround('clock',icontext+time,base=clockbase)+'#[default]'
    indicators=[]
    for name,predicate,fg in (('copy','pane_in_mode','indicator'),('prefix','client_prefix','prefix'),('zoom','window_zoomed_flag','indicator')):
        base='#[fg=#{@dots-'+fg+'-fg},bg=#{@dots-'+fg+'-bg},bold]'
        body=indicator(name,lit(cfg.get('indicators',{}).get(name,{}).get('text',name.upper())),base)
        indicators.append(choice(predicate,body))
    options['status-right']=''.join(indicators)
    for state,option in (('active','selected'),('inactive','idle'),('attention','regular')):
        key='@dots-window-'+option+'-style'
        # The theme template already binds state fg/bg to native options. Keep
        # its working/Codex contrast conditions; add nullable attributes here.
        options[key]=style(styles,'window.'+state,original.get(key,''),fields=ATTRS)
    options['@dots-window-finished-style']=style(styles,'window.finished','#{E:@dots-window-regular-style}')
    options['@dots-window-plan-ready-style']=style(styles,'window.plan_ready','#{E:@dots-window-finished-style}')
    for partname,option in (('number','@dots-window-number-style'),('name','@dots-window-name-style')):
        options[option]=state_style('window.'+partname,choice('#{E:@dots-window-alert}','#{E:@dots-window-alert-style}',original.get(option,'')))
    windowbase='#{E:@dots-window-style}'
    options['@dots-window-styled-prefix']=original.get('@dots-window-styled-prefix','').replace('#{E:@dots-window-number-style}#{E:@dots-window-number}','#{E:@dots-window-number-style}'+part('windows','number','#{E:@dots-window-number}',windowbase))
    label=original.get('@dots-window-styled-label','').replace('#{E:@dots-window-name}#{E:@dots-window-style}',part('windows','name','#{E:@dots-window-name}',windowbase)+windowbase)
    spacer=span('window.spacer',lit(fmt.get('windows',{}).get('spacer',' ')),windowbase)
    # The default native label separator is already a configurable icon.
    if fmt.get('windows',{}).get('spacer',' ')!=' ':label=label.replace('#{E:@dots-label-separator}',spacer)
    else:label=label.replace('#{E:@dots-label-separator}',span('window.spacer','#{E:@dots-label-separator}',windowbase))
    window_icon=styles.icon('window.default','',app='tmux')
    if window_icon:label=part('windows','icon',lit(window_icon),windowbase)+spacer+label
    options['@dots-window-styled-label']=label
    alertlabel='#{?#{!=:#{E:@dots-window-label},},#{E:@dots-window-styled-label},#{q/h:window_name}}'
    # Preserve the uniform attention label until a span is explicitly customized.
    if not any(styles.style('window.'+state+'.'+part,app='tmux') or styles.style('window.'+part,app='tmux') for state in ('attention','finished','plan_ready') for part in SPANS) and not window_icon:
        alertlabel='#{?#{!=:#{E:@dots-window-label},},#{?#{E:@dots-window-codex-attention},#{E:@dots-window-label},#{E:@dots-window-styled-label}},#{q/h:window_name}}'
    options['@dots-window-format']=choice('#{E:@dots-windows-visible}',windowbase+choice('#{E:@dots-window-alert}',surround('windows',alertlabel,'alert'),surround('windows','#{E:@dots-window-styled-label}'))+'#[default]')
    options['window-status-separator']=state_style('window.spacer','#[fg=#{@dots-separator-fg},bg=#{@dots-separator-bg},nobold,nounderscore,noreverse,nodim]')+lit(fmt.get('windows',{}).get('separator','│'))+'#[default]'
    session=cfg.get('session',{});sessionbase='#{E:@dots-session-style}'
    options['@dots-session-style']=style(styles,'session.active',style(styles,'session',original.get('@dots-session-style','')))
    # Keep the native width accounting and empty-name suppression.
    options['@dots-session-visible-number']='#{@dots-session-number}' if session.get('show_number',True) else ''
    for key in ('@dots-session-marker-width','@dots-session-prefix-width','@dots-session-name-width',
                '@dots-session-has-tail','@dots-session-has-body','@dots-session-has-separator',
                '@dots-session-body-label','@dots-session-visible'):
        options[key]=original.get(key,'').replace('#{E:@dots-session-number}','#{E:@dots-session-visible-number}').replace('#{@dots-session-number}','#{E:@dots-session-visible-number}')
    name=original.get('@dots-session-name','')
    if session.get('name_source')=='session':name='#{=/#{E:@dots-session-name-width}/;q/h:session_name}'
    elif session.get('name_source')=='repository':name='#{?#{!=:#{@dots-workspace-repository-name},},#{=/#{E:@dots-session-name-width}/;q/h:@dots-workspace-repository-name},#{=/#{E:@dots-session-name-width}/;q/h:session_name}}'
    if not session.get('show_name',True):name=''
    repo_style=style(styles,'session.repository',sessionbase) if session.get('repository_color',False) else sessionbase
    for host in ('github','gitlab','bitbucket') if session.get('repository_color',False) else ():
        host_style=style(styles,'hosts.'+host,repo_style)
        if host_style!=repo_style:repo_style=choice('#{==:#{@dots-workspace-repository-host},'+host+'}',host_style,repo_style)
    if session.get('repository_color',False):repo_style=choice('#{!=:#{@dots-workspace-repository-name},}',repo_style,sessionbase)
    options['@dots-session-name']=name
    session_icon=styles.icon('session.default','',app='tmux')
    options['@dots-session-icon']=lit(session_icon) if session_icon else ''
    text=original.get('@dots-session-text','').replace('#{E:@dots-session-number}',part('session','number','#{E:@dots-session-visible-number}',sessionbase))
    badge=stored(repo_style+part('session','icon','#{E:@dots-session-icon}',repo_style)+sessionbase) if session_icon else ''
    text=text.replace('#{E:@dots-session-icon}',badge,1)
    spacer=span('session.spacer',lit(fmt.get('session',{}).get('spacer',' ')),sessionbase)
    options['@dots-session-name-part']=(choice('#{!=:#{E:@dots-session-icon},}',spacer)
        +repo_style+part('session','name','#{E:@dots-session-name}',repo_style)+sessionbase)
    text=text.replace(', ,}',','+spacer+',}')
    separator=span('session.spacer','#{E:@dots-label-separator}',sessionbase) if fmt.get('session',{}).get('spacer',' ')==' ' else spacer
    text=text.replace('#{E:@dots-label-separator}',separator)
    options['@dots-session-text']=text
    options['status-left']=choice('#{E:@dots-session-visible}',sessionbase+surround('session','#{E:@dots-session-text}')+'#[default]#{?#{E:@dots-windows-visible},#{E:@dots-status-separator},}')
    if session.get('multiple',False):
        options['status-left']=choice('#{E:@dots-session-multi}','', '#(python3 -B "${XDG_CONFIG_HOME:-$HOME/.config}/tmux/session-status.py" --socket #{q:socket_path} --current #{q:session_id} --width #{q:@dots-session-width} 2>/dev/null || printf "\\n")')
    quota_sides=['main_left','main_right']
    if selected['facts']['platform']=='termux' and (fmt.get('rows',0) or 2)==2:
        quota_sides+=['termux_left','termux_right']
    quota_placed=any('codex_usage' in fmt.get(side,[]) for side in quota_sides)
    options['@dots-codex-usage']=original.get('@dots-codex-usage','') if quota_placed and cfg.get('codex_usage',{}).get('enabled',True) else ''
    adjacent=any(('codex_usage','git') in list(zip(fmt.get(side,[]),fmt.get(side,[])[1:])) for side in quota_sides)
    separator=fmt.get('codex_usage',{}).get('git_separator',' ·')
    options['@dots-codex-git-separator-text']=style(styles,'codex_usage.git_separator','#[default,nobold,nodim]')+lit(separator)+'#[default]'
    options['@dots-codex-git-separator']=original.get('@dots-codex-git-separator','') if adjacent and separator else ''
    options['@dots-gitmux-quota-padding']=original.get('@dots-gitmux-quota-padding','') if adjacent and separator else ''
    gitbase=style(styles,'git')
    options['@dots-remote-icon']=original.get('@dots-remote-icon','') if session.get('repository_icon',True) else ''
    content=surround('git','#{E:@dots-gitmux-clipped}',base=gitbase or '#[default]')
    git_visible='#{!=:#{E:@dots-gitmux},}'
    git_content=gitbase+'#[push-default]'+content+'#[pop-default]#[default]'
    # The Git presence check also gates the divider. Custom layouts place the
    # divider themselves when the preceding component is quota.
    options['@dots-gitmux-segment']='#[nolist align=right norange default]'+choice(
        git_visible,'#{E:@dots-codex-git-separator}'+git_content)
    options['@dots-gitmux-content']='#[nolist norange default]'+choice(git_visible,git_content)
    return options


def fragment(root,selected,source,styles=None):
    return '\n'.join('set -g '+key+' '+quote(value) for key,value in compile_options(root,selected,source,styles).items())+'\n'
