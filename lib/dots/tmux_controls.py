"""Compile literal component preferences into owned tmux options."""
import re
from codex_title import TITLE_ITEMS
from git.mux_view import HOSTS, SYMBOLS, COLORS, ROLES as GIT_ROLES, cells
from harness_indicators import (CODEX_GENERIC, HARNESSES, MODES, WHOLE_NUMERALS, marker_gap, marker_segments,
                                numeral_mapping, replacement_wait, template_parts, working_layer)

ATTRS={'bold':'bold','dim':'dim','italic':'italics','underline':'underscore','reverse':'reverse','strikethrough':'strikethrough'}
STATES=('active','inactive','alert','finished','plan_ready')
SPANS=('number','icon','name','surround','spacer')
ROLES={'session','session.repository','clock.icon','clock.text','clock.surround','clock.spacer','git.surround','agents'}
HEADINGS=('project','submodule','directory')
ROLES.update('git.' + key for key in (*GIT_ROLES, *COLORS, 'literal', 'spacer'))
ROLES.update('window.'+kind+'.'+state for kind in HEADINGS for state in ('active','inactive'))
ROLES.update(('window.project.parent', 'git.child.name'))
ROLES.update('battery.'+part for part in ('icon','text','surround','spacer'))
ROLES.update('battery.'+state+'.'+part for state in ('critical','low','normal','charging','unknown') for part in ('icon','text'))
for component,states,spans in (('tabs',STATES,('number','icon','surround','spacer')),
                               ('session',STATES,SPANS),('window',('active','inactive','attention','finished','plan_ready'),SPANS)):
    ROLES.update(component+'.'+part for part in spans)
    ROLES.update(component+'.'+state+suffix for state in states for suffix in ('',*('.'+part for part in spans)))
# A selected tab suppresses ordinary markers. Alerts have their own span roles.
ROLES.difference_update(('tabs.active.icon','tabs.active.spacer'))
ROLES.update('indicators.'+name+suffix for name in ('copy','prefix','zoom','open','working','thinking','plan','plan_idle','waiting','question','attention','finished','plan_ready') for suffix in ('','.surround','.spacer'))
ROLES.update('hosts.'+host for host in ('github','gitlab','bitbucket'))
ROLES.update('codex_usage'+suffix for suffix in ('', '.good', '.medium', '.low', '.critical', '.unknown', '.icon', '.text', '.surround', '.spacer', '.git_separator'))
ICONS={'codex_usage','clock.fixed','clock.day','clock.night','clock.unknown','session.default','window.default','status.open','status.question'}
ICONS.update(('status.thinking','status.plan','status.plan_idle','status.plan_ready'))
ICONS.update('git.' + key for key in SYMBOLS)
ICONS.update(('status.check','status.question_suffix','status.edit','status.unnamed'))
ICONS.update('editor.'+mode for mode in MODES)
ICONS.update('battery.'+state for state in ('critical','low','normal','charging','unknown'))


ICONS.update('harness.'+name for name in HARNESSES)
EFFORTS=('low','medium','high','xhigh','persistent','max','ultra')
ICONS.update('agents.'+key for key in ('codex','claude','pi','copilot','gemini','context',
                                     'compactions','subagents','tasks','input','output'))
ICONS.update('agents.reasoning.'+key for key in EFFORTS)
ROLES.update('agents.'+key.replace('-','_') for key in TITLE_ITEMS)
ROLES.update('agents.'+key for key in ('version','separator','model_separator','running','slash','total','usage','harness',
                                      'context','compactions','compaction_count','subagents','subagent_count',
                                      'current','sessions'))
ROLES.update('agents.reasoning.'+key for key in EFFORTS)
FOREGROUNDS={'indicators.subagents', *('indicators.editor.'+mode for mode in MODES)}
FOREGROUNDS.update(('indicators.open.active','indicators.open.inactive'))
FOREGROUNDS.update('harness.'+name+'.'+state for name in HARNESSES
                   for state in ('open','working','thinking','waiting','plan','plan_idle',
                                 'question','attention','finished','plan_ready')
                   if state != 'thinking' or name == 'codex')


def literal(text):
    return str(text).replace('#','##')


def numeral_format(value, digits, *, count=False):
    """Translate only displayed digits, leaving numeric tmux targets intact."""
    mapping = numeral_mapping(digits, count=count)
    if not mapping:
        return value
    # Anchors keep 10 distinct from 1 and preserve out-of-range decimal values.
    pattern = 's/^{key}$/{glyph}/' if digits in WHOLE_NUMERALS else 's/{key}/{glyph}/g'
    replace = ';'.join(pattern.format(key=key, glyph=glyph) for key, glyph in mapping.items())
    return '#{'+replace+':'+value+'}'


def quote(text):
    return "'"+text.replace("'","'\\''")+"'"


def tmux_color(styles,value,background=False):
    from style_config import ALIASES
    value=styles.color(value,'default' if background else 'foreground')
    value=ALIASES.get(value,value)
    return {'foreground':'default','background':'default','reset':'default','muted':'brightblack','bright_foreground':'brightwhite'}.get(value,value.replace('bright_','bright'))


def component_style(styles, role):
    """Resolve optional native swatches against the component's own foreground."""
    fallback = None
    if role == 'window.project.parent':
        fallback = {'fg': styles.style('window.project.active', app='tmux').get('fg', 'cyan')}
    elif role == 'git.child.name':
        fallback = {'fg': 'cyan'}
    return styles.style(role, fallback, app='tmux')


def style(styles,role,fallback='',fields=None):
    result=[]
    for field,value in component_style(styles,role).items():
        if fields is not None and field not in fields:continue
        if field in ('fg','bg'):result.append(field+'='+tmux_color(styles,value,field=='bg'))
        elif field in ATTRS:result.append(('' if value else 'no')+ATTRS[field])
    return fallback+('#['+','.join(result)+']' if result else '')


def compile_options(root,selected,source,styles=None,*,native=True):
    from config_values import Controls
    from style_config import Styles
    styles=styles or Styles(root,selected)
    controls=Controls(root,selected)
    values=controls.values
    cfg=values.get('apps',{}).get('tmux',{})
    fmt=values.get('formatting',{}).get('apps',{}).get('tmux',{})
    original={m[1]:m[2] for line in source.splitlines() if (m:=re.fullmatch(r"\s*set -g ([^ ]+) '(.*)'",line))}
    options={}
    options['@dots-agent-spinner']='1' if cfg.get('agents',{}).get('spinner',True) else '0'
    options['@dots-git-row']='1' if cfg.get('git_row',True) else '0'
    git=cfg.get('git',{})
    options['@dots-git-provider']=git.get('provider','native')
    placement=git.get('placement','auto')
    # Honor an explicit legacy boolean, but do not treat the original shipped
    # true default as a request to force the dedicated row.
    for source, layer in controls.layers:
        saved=layer.get('apps',{}).get('tmux',{})
        if 'placement' in saved.get('git',{}) and source.parent!=root/'default':
            placement=saved['git']['placement']
        elif 'git_row' in saved and (source.parent!=root/'default' or not saved['git_row']):
            placement='row' if saved['git_row'] else 'inline'
    options['@dots-git-placement']=placement
    options['@dots-git-padding']=str(sum(cells(fmt.get('git',{}).get(k,'▏')) for k in ('before','after')))
    # These source-owned predicates also need visual-only refresh on existing
    # servers, without sourcing bindings, hooks or starting workers.
    for key in ('@dots-codex-job','@dots-codex-snapshot','@dots-git-legacy','@dots-git-snapshot','@dots-termux-numbers',
                '@dots-termux-battery','@dots-row-edge','@dots-termux-tabs-space',
                '@dots-window-spinning','@dots-agent-wrapped','@dots-gitmux-inline-width',
                '@dots-codex-usage-segment','@dots-gitmux-space','@dots-gitmux-width','@dots-gitmux-body','@dots-gitmux-clipped',
                '@dots-window-marker-before','@dots-window-marker-after','@dots-window-styled-marker',
                '@dots-cell-leading','@dots-repo-labelled','@dots-native-enabled','@dots-native-ready','@dots-native-segment','@dots-gitmux-row',
                '@dots-grouped','@dots-group-window','@dots-group-list','@dots-main-row',
                '@dots-solo','@dots-session-location','@dots-session-display-name',
                '@dots-location-default','@dots-inline-label','@dots-window-location-style',
                '@dots-session-multi','@dots-session-project','@dots-session-default-style','@dots-session-label',
                '@dots-workspace-cell-version','@dots-window-label','@dots-window-name','@dots-flat-window-name','@dots-windows-visible',
                '@dots-window-codex-question','@dots-window-native-alert','@dots-window-codex-finished',
                '@dots-window-alert','@dots-window-alert-style','@dots-window-alert-edge',
                '@dots-window-claude','@dots-window-pi','@dots-window-other-harness','@dots-window-blocked',
                '@dots-window-agents','@dots-window-editor','@dots-window-editor-pid',
                '@dots-window-editor-static',
                '@dots-window-codex-thinking','@dots-window-codex-plan','@dots-window-codex-plan-ready'):
        options[key]=original.get(key,'')
    options['@dots-icon-status-open']=literal(styles.icon('status.open',CODEX_GENERIC,app='tmux'))
    options['@dots-icon-status-question']=literal(styles.icon('status.question_suffix','',app='tmux'))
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
    def background(role, fallback):
        value = styles.style(role, app='tmux').get('bg')
        return tmux_color(styles, value, True) if value else fallback

    def edges(data, base, bg, *roles):
        """Paint only the edge glyphs. User text keeps the ordinary label style."""
        for role in roles:
            bg = background(role, bg)
        if bg == 'default':
            # A terminal's default foreground and background are different.
            bg = '#{@dots-termux-bg}'
        paint = '#[default fg=#{@dots-termux-bg} bg=' + bg + ' nobold nodim noreverse nounderscore]'
        def edge(side, glyph):
            value = data.get(side, glyph)
            if not value:
                return ''
            result = paint if value == glyph else base
            if side == 'before' and value == glyph and roles[0] in ('session.surround','window.surround','git.surround'):
                result = paint.replace('#{@dots-termux-bg}', '#{E:@dots-cell-leading}', 1)
            for role in roles:
                result = style(styles, role, result)
            return result + lit(value)
        return edge('before','▏') + '#[default]' + base, edge('after','▕')

    def surround(component, text, base, bg, *roles):
        before, after = edges(fmt.get(component, {}), base, bg, *roles)
        return before + text + after
    def part(component,name,text,base):
        data=fmt.get(component,{}).get(name,{})
        role=('window' if component=='windows' else component)+'.'+name
        return span(role,lit(data.get('before',''))+text+lit(data.get('after','')),base)
    def color(role,default):return tmux_color(styles,styles.style(role,app='tmux').get('fg',default))
    def indicator(names,text,base,restore='#[default]',*,overlay='',bg=None):
        if not text:return ''
        if isinstance(names,str):names=(names,)
        data={}
        for name in names:
            formatting=fmt.get('indicators',{}).get(name,{}) if name!='finished' or names[-1]!='plan_ready' else {}
            data.update((k,v) for k,v in formatting.items() if v is not None)
            base=style(styles,'indicators.'+name,base)
        base+=overlay
        surrounds=['indicators.'+name+'.surround' for name in names]
        spacers=['indicators.'+name+'.spacer' for name in names]
        if bg:
            before, after = edges(data,base,background('indicators.'+names[0],bg),*surrounds)
            return before+text+after+span(spacers,lit(data.get('spacer','')),base)+restore
        return (base+span(surrounds,lit(data.get('before','')),base)+text+
                span(surrounds,lit(data.get('after','')),base)+
                span(spacers,lit(data.get('spacer','')),base)+restore)

    # Bind the count to the winner's snapshot. Keep arbitrary literal spans
    # in data options so even commas, closing braces and #() stay inert.
    settings=cfg.get('indicators',{})
    counts=settings.get('subagents',{})
    agents='#{E:@dots-window-agents}'
    options['@dots-agent-digits']=numeral_format(agents,counts.get('digits','decimal'),count=True)
    parts=template_parts(counts.get('format','none'))
    # Different harnesses may share a marker, so select the count style from
    # the winning harness even when its icon has no separate format branch.
    codex_count=style(styles,'agents.subagent_count','#[fg=brightblue,bold]',fields=('fg','bold'))
    count_style=choice('#{E:@dots-window-other-harness}','',codex_count)+style(styles,'indicators.subagents')
    options['@dots-agent-count']=count_style+'#{E:@dots-agent-digits}'.join(lit(part) for part in parts)
    icons={key:styles.icon(key,None,app='tmux') for key in ICONS|{'status.working','status.waiting'}}
    icons={k:v for k,v in icons.items() if v is not None}
    def slice_icon(provider, fallback):
        # Evaluate in the current session, so every window shares one job
        # per provider per client, including the borrowed singleton marker.
        key = '@dots-slice-' + provider + '-job'
        options[key] = ('#(python3 -B "${XDG_CONFIG_HOME:-$HOME/.config}/tmux/codex-usage.py"'
                        ' --slice ' + provider + ' 2>/dev/null || printf "\\n")')
        reading = '#{S:,#{E:' + key + '}}'
        return choice('#{!=:' + reading + ',}', reading, lit(fallback))

    restore='#{E:@dots-window-style}'
    def marker(name,*layers,suffix=None,editor=None,todo_idle=False,named=None):
        state=layers[0]
        if state in ('attention','finished'):
            base='#{E:@dots-window-alert-style}'
        else:
            base=style(styles,'icons.status.'+state,style(styles,'status.'+state))
            if state=='open':
                # An explicit shared open.fg still overrides both focus defaults.
                base+=choice('window_active',style(styles,'indicators.open.active'),
                             style(styles,'indicators.open.inactive'))
            if state=='question':base=restore+base
        variants={}
        for harness in ('codex',) if editor or todo_idle else HARNESSES:
            provider,text,tail=marker_segments(harness,layers,suffix,settings,icons,editor=editor,todo_idle=todo_idle,named=named)
            overlay=''.join(style(styles,'harness.'+harness+'.'+layer) for layer in layers)
            if editor:overlay+=style(styles,'indicators.editor.'+editor)
            tail_style=style(styles,'harness.'+harness+'.waiting') if tail else ''
            if tail and 'plan' in layers:
                tail_style+=style(styles,'indicators.plan')+style(styles,'harness.'+harness+'.plan')
            variants[harness]=(provider,text,overlay,tail,tail_style)
        def render(provider,text,overlay,tail,tail_style,*,codex=False):
            glyph=slice_icon(provider,text[0])+lit(text[1:]) if provider else lit(text)
            active=base+''.join(style(styles,'indicators.'+x) for x in layers)+overlay
            if tail:
                waitbase=style(styles,'icons.status.waiting',style(styles,'status.waiting',active))
                glyph+=indicator('waiting',lit(tail),waitbase,active,overlay=tail_style)
            gap=marker_gap(tail or text)
            if (glyph and codex and state=='working' and not suffix and options['@dots-agent-spinner']=='1'
                    and working_layer(layers,settings) is None):
                glyph=choice('#{E:@dots-window-spinning}','#{@dots-codex-frame}',glyph)
                if not gap:
                    gap=choice('#{E:@dots-window-spinning}',' ')
            if counts.get('enabled',True):
                # Restore both weight and color before any trailing wrapper.
                number='#{E:@dots-agent-count}'+restore+active
                if not glyph:
                    return choice(agents,indicator(layers,number,base,restore,overlay=overlay))
                glyph+=choice(agents,gap+number)
            return indicator(layers,glyph,base,restore,overlay=overlay)
        body=render(*variants['codex'],codex=True)
        for harness in variants:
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
    def open_marker(named=None):
        prefix='unnamed-' if named is False else ''
        return choice(plan,marker(prefix+'plan-idle','open','plan_idle',named=named),
                      marker(prefix+'open','open',named=named))
    if settings.get('open',{}).get('icon_mode')=='thread':
        idle=choice('#{m:*|#{window_id}:named|*,#{E:@dots-codex-snapshot}}',open_marker(True),open_marker(False))
    else:
        idle=open_marker()
    todo=choice(plan,marker('todo-plan-idle','open','plan_idle',todo_idle=True),
                marker('todo-idle','open',todo_idle=True))
    idle=choice('#{m:*|#{window_id}:todo_idle|*,#{E:@dots-codex-snapshot}}',todo,idle)
    wait_marker=waiting('waiting','waiting')
    other=choice('#{E:@dots-window-codex-waiting}',wait_marker,
                 choice('#{E:@dots-window-blocked}',waiting('blocked',None),idle))
    work=work_markers(False)
    regular=marker('regular','attention')
    wait=settings.get('waiting',{})
    if wait.get('icon_mode')!='harness' or wait.get('text') is not None:
        work=choice('#{E:@dots-window-codex-waiting}',wait_marker if replacement_wait(settings) else work_markers(True),work)
        regular=choice('#{E:@dots-window-codex-waiting}',marker('attention-wait','attention',suffix='waiting'),regular)
    activity=choice('#{E:@dots-window-codex-working}',work,other)
    if settings.get('editor',{}).get('enabled',True):
        mode='#{E:@dots-window-editor}'
        editor=activity
        for value in MODES:
            editor=choice('#{==:'+mode+','+value+'}',marker('editor-'+value,'open',editor=value),editor)
        activity=choice(mode,editor,activity)
    done=choice('#{E:@dots-window-codex-plan-ready}',marker('plan-ready','finished','plan_ready'),
                marker('finished','finished'))
    alert=choice('#{E:@dots-window-codex-finished}',done,regular)
    content=choice('#{E:@dots-window-codex-question}',marker('question','question',suffix='question'),
                   choice('#{E:@dots-window-alert}',alert,activity))
    options['@dots-window-marker']=choice('#{E:@dots-window-codex}',content)
    # Only a verified, unchanged automatic Todo label yields its place to
    # the marker. The underlying window name and targeting stay untouched.
    todo_label='#{m:*|#{window_id}:todo_label|*,#{E:@dots-codex-snapshot}}'
    plain_name='#{q/h:window_name}'
    display_name=stored('#{?'+todo_label+',#{?#{!=:#{E:@dots-window-marker},},,'+plain_name+'},'+plain_name+'}')
    for key in ('@dots-workspace-cell-version','@dots-window-label','@dots-window-name','@dots-flat-window-name'):
        options[key]=options[key].replace(plain_name,display_name)
    clock=cfg.get('clock',{});mode=clock.get('icon_mode','none');icon=''
    if mode=='fixed':icon=lit(styles.icon('clock.fixed','',app='tmux'))
    elif mode=='daylight':
        icons=[lit(styles.icon('clock.'+state,'',app='tmux')) for state in ('day','night','unknown')]
        icon='#{?#{==:#{E:@dots-termux-daylight},day},'+icons[0]+',#{?#{==:#{E:@dots-termux-daylight},night},'+icons[1]+','+icons[2]+'}}'
    options['@dots-termux-daylight-fg']='#{?#{==:#{E:@dots-termux-daylight},day},'+color('daylight.day','yellow')+',#{?#{==:#{E:@dots-termux-daylight},night},'+color('daylight.night','blue')+',#{@dots-termux-clock-fg}}}'
    clockbase='#[bold,bg=#{@dots-termux-clock-bg},fg=#{E:@dots-termux-daylight-fg}]'
    options['@dots-config-clock-time']=literal(literal(fmt.get('clock',{}).get('format','%-I:%M')))
    time=span('clock.text','#{T:@dots-config-clock-time}',clockbase)
    icontext=span('clock.icon',icon,clockbase)+choice('#{!=:'+icon+',}',span('clock.spacer',lit(fmt.get('clock',{}).get('spacer',' ')),clockbase)) if icon else ''
    options['@dots-config-clock']=surround('clock',icontext+time,clockbase,'#{@dots-termux-clock-bg}','clock.surround')+'#[default]'
    indicators=[]
    for name,predicate,fg in (('copy','pane_in_mode','indicator'),('prefix','client_prefix','prefix'),('zoom','window_zoomed_flag','indicator')):
        mode=cfg.get('indicators',{}).get(name,{})
        if not mode.get('enabled',True) or not mode.get('text',name.upper()):continue
        base='#[fg=#{@dots-'+fg+'-fg},bg=#{@dots-'+fg+'-bg},bold]'
        body=indicator(name,lit(mode.get('text',name.upper())),base,bg='#{@dots-'+fg+'-bg}')
        indicators.append(choice(predicate,body))
    options['status-right']=''.join(indicators)
    for state,option in (('active','selected'),('inactive','idle'),('attention','regular')):
        key='@dots-window-'+option+'-style'
        # The theme template already binds state fg/bg to native options. Keep
        # its working/Codex contrast conditions; add nullable attributes here.
        options[key]=style(styles,'window.'+state,original.get(key,''),fields=ATTRS)
    options['@dots-window-finished-style']=style(styles,'window.finished','#{E:@dots-window-regular-style}')
    options['@dots-window-plan-ready-style']=style(styles,'window.plan_ready','#{E:@dots-window-finished-style}')
    session = cfg.get('session', {})
    for name, fallback in {**HOSTS, 'submodule': ''}.items():
        role = 'git.repository' if name == 'repository' else 'hosts.' + name
        glyph = git.get('child', {}).get('icon', fallback) if name == 'submodule' else styles.icon(role, fallback, app='tmux')
        if not session.get('repository_icon', True):
            glyph = ''
        options['@dots-symbol-' + name] = literal(glyph)
        options['@dots-badge-' + name] = '#{@dots-symbol-' + name + '} ' if glyph else ''
    heading_bg = {}
    for kind in HEADINGS:
        for state in ('active','inactive','parent') if kind=='project' else ('active','inactive'):
            key='@dots-'+kind+'-'+state
            role='window.'+kind+'.'+state
            base=original.get(key+'-style','')
            options[key+'-style']=style(styles,role,base)
            bg=background(role,'#{@dots-project-'+state+'-bg}')
            heading_bg[kind,state]=bg
            options[key+'-before'],options[key+'-after']=edges(
                fmt.get('windows',{}),'#{E:'+key+'-style}',bg,'window.surround','window.'+state+'.surround')
    options['@dots-window-order']='manual' if cfg.get('windows',{}).get('order')=='manual' else 'hierarchy'
    digits=cfg.get('windows',{}).get('digits','decimal')
    options['@dots-window-number']=original.get('@dots-window-number','').replace(
        '#I',numeral_format('#{window_index}',digits))
    # The prefix already sets the number style and restores the window style.
    # A second span here would discard native emphasis and repeat every alert test.
    number_fmt=fmt.get('windows',{}).get('number',{})
    number_text=(lit(number_fmt.get('before',''))+'#{E:@dots-window-number}'
                 +lit(number_fmt.get('after',''))+'#[default]')
    options['@dots-window-number-style']=state_style('window.number',original.get('@dots-window-number-style',''))
    options['@dots-window-name-style']=state_style('window.name',choice(
        '#{E:@dots-window-alert}','#{E:@dots-window-alert-style}',original.get('@dots-window-name-style','')))
    windowbase='#{E:@dots-window-style}'
    options['@dots-window-styled-prefix']=original.get('@dots-window-styled-prefix','').replace(
        '#{E:@dots-window-number}#{E:@dots-window-style}',number_text+windowbase)
    label=original.get('@dots-window-styled-label','').replace('#{E:@dots-window-name}#{E:@dots-window-style}',part('windows','name','#{E:@dots-window-name}',windowbase)+windowbase)
    spacer=span('window.spacer',lit(fmt.get('windows',{}).get('spacer',' ')),windowbase)
    # The default native label separator is already a configurable icon.
    if fmt.get('windows',{}).get('spacer',' ')!=' ':label=label.replace('#{E:@dots-label-separator}',spacer)
    else:label=label.replace('#{E:@dots-label-separator}',span('window.spacer','#{E:@dots-label-separator}',windowbase))
    window_icon=styles.icon('window.default','',app='tmux')
    if window_icon:label=part('windows','icon',lit(window_icon),windowbase)+spacer+label
    options['@dots-window-styled-label']=label
    alertlabel='#{?#{!=:#{E:@dots-window-label},},#{E:@dots-window-styled-label},#{q/h:window_name}}'
    # Keep attention text and markers together while styling the number independently.
    if not any(styles.style('window.'+state+'.'+part,app='tmux') or styles.style('window.'+part,app='tmux') for state in ('attention','finished','plan_ready') for part in SPANS) and not window_icon:
        alertlabel='#{?#{!=:#{E:@dots-window-label},},#{?#{E:@dots-window-codex-attention},#{E:@dots-window-label},#{E:@dots-window-styled-label}},#{q/h:window_name}}'
    # Choose the outer style and surrounds together. Re-evaluating the alert
    # predicate for each part of every window can exhaust tmux's render budget.
    def window(text, state, base):
        bg = '#{@dots-termux-selected-bg}' if state=='active' else '#{E:@dots-window-inactive-bg}'
        if styles.style('window.'+state,app='tmux').get('bg') in ('default','reset'):
            bg = 'default'
        return surround('windows',text,base,bg,'window.surround','window.'+state+'.surround')
    options['@dots-window-normal-format']=choice('window_active',
        window('#{E:@dots-window-styled-label}','active','#{E:@dots-window-selected-style}'),
        window('#{E:@dots-window-styled-label}','inactive','#{E:@dots-window-idle-style}'))+'#[default]'
    normal='#{E:@dots-window-normal-format}'
    if not window_icon:
        # Inactive non-harness windows with a number already have a known
        # base style. Reuse it for the padding, number and optional name.
        plain=style(styles,'window.inactive',
            '#[fg=#{E:@dots-window-inactive-fg},bg=#{E:@dots-window-inactive-bg},nobold,nounderscore,noreverse,nodim]',
            fields=ATTRS)
        number=style(styles,'window.number','#[fg=#{@dots-window-number-inactive-fg}]#[bold nodim]')
        number=style(styles,'window.inactive.number',number)+number_text+plain
        gap=span('window.spacer','#{E:@dots-label-separator}',plain) if fmt.get('windows',{}).get('spacer',' ')==' ' else spacer
        def inactive_window(name,location):
            leaf=gap+'#{E:@dots-window-name-style}'+location+part('windows','name',name,plain)+plain
            body=number+choice('#{!=:'+name+',}',leaf)
            return window(body,'inactive',plain)+'#[default]'
        simple='#{?#{||:#{window_active},#{E:@dots-window-codex}},0,#{e|>:#{session_windows},1}}'
        normal=choice(simple,inactive_window('#{E:@dots-window-name}','#{E:@dots-window-location-style}'),normal)
        if native:
            # The outer native list already validated every index and pane.
            # Render inactive leaves here too, without rechecking that list
            # for the name, its style and the marker's leading space.
            member=('#{?#{||:#{E:@dots-window-codex},#{E:@dots-window-alert}},0,'
                    '#{&&:#{==:#{window-status-format},#{l:#{E:@dots-window-format}}},'
                    '#{E:@dots-location-default}}}')
            regular='#{E:window-status-format}'
            location='#{E:##{E:@dots-workspace-group-style-#{window_index}#}}'
            options['@dots-group-inline-window']=inactive_window('#{E:@dots-inline-label}',location)
            grouped='#{?'+member+',#{E:@dots-group-inline-window},'+regular+'}'
            options['@dots-group-window']=options['@dots-group-window'].replace(
                regular,grouped)
    alert_fmt=fmt.get('windows',{}).get('alert',{})
    alertbase='#{E:@dots-window-alert-style}'
    def alert_edge(side, glyph):
        value = alert_fmt.get(side, glyph)
        if not value:
            return ''
        base = '#{E:@dots-window-alert-edge}' if value == glyph else alertbase
        return state_style('window.surround', base) + lit(value)
    alert=alert_edge('before','▏')+alertbase+alertlabel+alert_edge('after','▕')
    options['@dots-window-format']=choice('#{E:@dots-windows-visible}',choice(
        '#{E:@dots-window-alert}',alert+'#[default]',normal))
    separator = lit(fmt.get('windows',{}).get('separator',''))
    options['window-status-separator'] = ''
    if separator:
        base = '#[fg=#{@dots-separator-fg},bg=#{@dots-separator-bg},nobold,nounderscore,noreverse,nodim]'
        options['window-status-separator'] = state_style('window.spacer',base)+separator+'#[default]'
    sessionbase='#{E:@dots-session-style}'
    options['@dots-session-style']=style(styles,'session.active',style(styles,'session',original.get('@dots-session-style','')))
    session_bg=choice('#{E:@dots-session-project}',heading_bg['project','active'],
                      choice('#{E:@dots-solo}',heading_bg['directory','active'],'#{@dots-termux-current-bg}'))
    session_bg=background('session.active',background('session',session_bg))
    session_fmt=fmt.get('session',{})
    options['@dots-session-before'],options['@dots-session-after']=edges(
        session_fmt,sessionbase,session_bg,'session.surround','session.active.surround')
    # Keep the native width accounting and empty-name suppression.
    options['@dots-session-visible-number']=numeral_format(
        '#{@dots-session-number}',session.get('digits','decimal')) if session.get('show_number',True) else ''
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
    options['@dots-session-icon']=lit(session_icon) if session_icon else original.get('@dots-session-icon', '')
    session_number=part('session','number','#{E:@dots-session-visible-number}',sessionbase)
    text=original.get('@dots-session-full-text','').replace('#{E:@dots-session-number}',session_number)
    badge=stored(repo_style+part('session','icon','#{E:@dots-session-icon}',repo_style)+sessionbase) if session_icon else '#{E:@dots-session-icon}'
    text=text.replace('#{E:@dots-session-icon}',badge,1)
    spacer=span('session.spacer',lit(fmt.get('session',{}).get('spacer',' ')),sessionbase)
    session_name=part('session','name','#{E:@dots-session-name}',repo_style)
    options['@dots-session-name-part']=(choice('#{!=:#{E:@dots-session-icon},}',spacer)
        +repo_style+session_name+sessionbase)
    text=text.replace(', ,}',','+spacer+',}')
    separator=span('session.spacer','#{E:@dots-label-separator}',sessionbase) if fmt.get('session',{}).get('spacer',' ')==' ' else spacer
    text=text.replace('#{E:@dots-label-separator}',separator)
    options['@dots-session-full-text']=text
    # Preserve both style boundaries around an unadorned name, including
    # suppression of the divider when clipping leaves no name at all.
    simple_name=r'#{s/^(.+)$/#{E:@dots-session-style}\1#{E:@dots-session-style}/:#{E:@dots-session-name}}'
    options['@dots-session-simple-text']=original.get('@dots-session-simple-text','').replace(
        '#{E:@dots-session-name}',simple_name)
    if (not session_icon and session_fmt.get('before','▏')=='▏' and session_fmt.get('after','▕')=='▕'
            and repo_style==sessionbase and session_name=='#{E:@dots-session-name}'
            and session_number=='#{E:@dots-session-visible-number}'):
        options['@dots-session-text']=original.get('@dots-session-text','').replace(
            '#{E:@dots-session-number}',session_number)
    else:
        options['@dots-session-text']='#{E:@dots-session-full-text}'
    # A custom row inserts its own separators between visible components.
    divider='#{?#{E:@dots-windows-visible},#{E:@dots-status-separator},}' if native else ''
    options['status-left']=choice('#{E:@dots-session-visible}',
        '#{E:@dots-session-before}#{E:@dots-session-text}#{E:@dots-session-after}#[default]'+divider)
    if session.get('multiple',False):
        options['status-left']=choice('#{E:@dots-session-multi}','', '#(python3 -B "${XDG_CONFIG_HOME:-$HOME/.config}/tmux/session-status.py" --socket #{q:socket_path} --current #{q:session_id} --width #{q:#{E:@dots-session-width}} 2>/dev/null || printf "\\n")')
    visible_sides=['main_left','main_right']
    if selected['facts']['platform']=='termux' and (fmt.get('rows',0) or 2)==2:
        visible_sides+=['termux_left','termux_right']
    # A list of sessions cannot borrow the singleton's marker, and a custom
    # layout can omit the session component altogether.
    if session.get('multiple') or not any('session' in fmt.get(side,[]) for side in visible_sides):
        options['@dots-windows-visible']=choice(options['@dots-windows-visible'],'1',
            '#{!=:#{E:@dots-window-marker},}')
    quota_placed=any('codex_usage' in fmt.get(side,[]) for side in visible_sides)
    options['@dots-codex-usage']=original.get('@dots-codex-usage','') if quota_placed and cfg.get('codex_usage',{}).get('enabled',True) else ''
    adjacent=any(('codex_usage','git') in list(zip(fmt.get(side,[]),fmt.get(side,[])[1:])) for side in visible_sides)
    separator=fmt.get('codex_usage',{}).get('git_separator',' ·')
    options['@dots-codex-git-separator-text']=style(styles,'codex_usage.git_separator','#[default,nobold,nodim]')+lit(separator)+'#[default]'
    options['@dots-codex-git-separator']=original.get('@dots-codex-git-separator','') if adjacent and separator else ''
    options['@dots-gitmux-quota-padding']=original.get('@dots-gitmux-quota-padding','') if adjacent and separator else ''
    gitbase=style(styles,'git')
    options['@dots-remote-icon']=original.get('@dots-remote-icon','') if session.get('repository_icon',True) else ''
    content=surround('git','#{E:@dots-gitmux-clipped}',gitbase or '#[default]',
                     background('git','#{@dots-termux-bg}'),'git.surround')
    git_visible='#{!=:#{E:@dots-gitmux},}'
    git_content=gitbase+'#[push-default]'+content+'#[pop-default]#[default]'
    # The Git presence check also gates the divider. Custom layouts place the
    # divider themselves when the preceding component is quota.
    def native_cell(source):
        text='#{E:@dots-native-'+source+'}'
        cell=surround('git',text,gitbase or '#[default]',
                      background('git','#{@dots-termux-bg}'),'git.surround')
        return choice('#{!=:'+text+',}',gitbase+'#[push-default]'+cell+'#[pop-default]#[default]')
    options['@dots-native-inline']='#[norange default]'+native_cell('git')
    options['@dots-native-row']='#[align=left default]'+native_cell('extra')
    options['@dots-legacy-row']='#[align=left default]'+choice(git_visible,git_content)
    options['@dots-gitmux-segment']='#[nolist align=right norange default]'+choice(
        '@dots-git-visible','',choice(git_visible,'#{E:@dots-codex-git-separator}'+git_content))
    legacy=choice('@dots-git-visible','','#[nolist norange default]'+choice(git_visible,git_content))
    options['@dots-gitmux-content']=choice('#{E:@dots-native-ready}','#{E:@dots-native-inline}',legacy)
    if not any('git' in fmt.get(side,[]) for side in visible_sides):
        options['@dots-git-row']='0'
        options['@dots-git-provider']='off'
    return options


def fragment(root,selected,source,styles=None,*,native=True):
    options=compile_options(root,selected,source,styles,native=native)
    # A visual refresh can upgrade the old provider commands on a running
    # server. Leave explicit snapshot overrides (including empty ones) alone.
    legacy={
        '@dots-codex-snapshot':'#{m:*codex-status.py*,#{@dots-codex-snapshot}}',
        '@dots-git-snapshot':'#{m:*gitmux-status.py*--*,#{@dots-git-snapshot}}',
        '@dots-termux-numbers':'#{m:*termux-status.py*,#{@dots-termux-numbers}}',
        '@dots-termux-battery':'#{m:*battery-status.sh*--slot *,#{@dots-termux-battery}}',
    }
    lines=[]
    for key,value in options.items():
        command='set -g '+key+' '+quote(value)
        if key in legacy:
            command="if-shell -F '"+legacy[key]+"' { "+command+" }"
        lines.append(command)
    return '\n'.join(lines)+'\n'
