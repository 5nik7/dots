"""Human fallback previews for existing Config keys only; no native inventory."""
import os
from pathlib import Path
import re

from resources import read_data
from config_color_names import color_value, palette_names


def fzf_values(text):
    """Read the one literal published assignment, never source its shell file."""
    text=text.replace('\\\n','')
    matches=re.findall(r'^\s*export _FZF_COLORS_=(["\'])(.*?)\1\s*$',text,re.M)
    if len(matches)!=1:return {}
    from fzf_config import validate_color
    result={}
    for part in matches[0][1].split(','):
        key,sep,value=part.partition(':')
        if not sep or not re.fullmatch(r'[a-z][a-z+-]*',key):continue
        try:validate_color(value)
        except ValueError:continue
        result[key]=value
    return result


def fzf_sample(styles,key,value,source='', *, names=None):
    from config_view import Glyph,style_label
    from style_config import ATTRS
    from fzf_config import validate_color
    validate_color(value)
    fields={};flags=[]
    side='bg' if 'bg' in key or key=='gutter' else 'fg'
    for token in value.split(':'):
        if token=='regular':fields.update({attr:False for attr in ATTRS});flags.append(token)
        elif token=='strip':flags.append(token)
        elif token in (*ATTRS,'blink'):fields[token]=True
        elif token.startswith('no') and token[2:] in (*ATTRS,'blink'):fields[token[2:]]=False
        else:fields[side]='default' if token=='-1' else token
    code=[]
    for name,shade in fields.items():
        if name in ('fg','bg'):
            code.append(('48' if name=='bg' else '38')+';5;'+shade if shade.isdigit() else styles.sgr_color(shade,name=='bg'))
        elif name in ATTRS and shade:code.append(str(ATTRS[name]))
    visible={k:v for k,v in fields.items() if v is not False or 'regular' not in flags}
    text=','.join(([style_label(visible, names)] if visible else [])+flags)
    return Glyph(text or value,'0;'+(';'.join(code) or '39'),source)


class Fallbacks:
    def __init__(self,styles,config):
        from profile_config import context
        self.styles=styles;self.config=config
        self.active=not styles.defaults and styles.selected['layers']==context(styles.root)['layers']
        self.names = palette_names(styles) if self.active else {}
        self._fzf=None
        self._native={}

    def fzf(self):
        if self._fzf is None:
            self._fzf=({},'')
            if self.active:
                from themes.inspection import Inspection
                inspected=Inspection()
                path=(inspected.generation or inspected.active)/'fzf.sh'
                origin=inspected.source('fzf.sh').get('path') if inspected.identity else None
                self._fzf=(fzf_values(read_data(path)),str(origin or path)+' (published; current source)')
        return self._fzf

    def weather_code(self, value):
        from wttr.styling import Colors
        colors=Colors()
        colors.palette=self.styles.palette
        return '0;'+(colors.sgr(value) or '39')

    def nvim_icon_code(self, path):
        from nvim_catalog import mini_highlight, sign_group
        group = sign_group('.'.join(path)) if len(path) == 2 else None
        if not group and len(path) == 3 and path[0] == 'mini':
            group = mini_highlight(path[1], path[2])
        if not group:
            return '0;39'
        prefs = self.config.get('apps', {}).get('nvim', {})
        highlights = prefs.get('highlights', {})
        fields = {}
        seen = set()
        while group in highlights and group not in seen:
            seen.add(group)
            style = highlights[group]
            for key, value in style.items():
                if key != 'link' and value is not None:
                    fields.setdefault(key, value)
            group = style.get('link')
        return '0;' + self.styles.sgr_fields(fields) if fields else '0;39'

    def leaf(self,path,value):
        from config_keys import identity_internal
        from config_view import AnnotatedValue,Glyph,icon_sample,scalar
        key='.'.join(path)
        shown = color_value(self.names, path, value)
        identity_key = identity_internal(key)
        if identity_key:
            if identity_key.startswith('icons.') and isinstance(value, str):
                return icon_sample(self.styles, identity_key[6:], value)
            return shown
        if path[:3]==('apps','nvim','icons') and isinstance(value,str):
            return Glyph(value,self.nvim_icon_code(path[3:]),'')
        if path[:3] == ('apps', 'nvim', 'highlights') and len(path) == 5 and value is None:
            return AnnotatedValue(None, 'Neovim colorscheme at runtime', 'inherited')
        if path[:2]==('apps','nvim') and len(path)==5 and path[2] in ('highlights','icon_styles') and path[-1] in ('fg','bg','sp') and isinstance(value,str):
            return Glyph(shown,'0;'+self.styles.sgr_color(value,path[-1]=='bg'),'')
        if path[:3]==('apps','fzf','colors'):
            if value is not None:return fzf_sample(self.styles,path[-1],value,names=self.names)
            colors,source=self.fzf()
            if path[-1] in colors:return fzf_sample(self.styles,path[-1],colors[path[-1]],source,names=self.names)
            return AnnotatedValue(None, '', 'FZF default or caller color')
        if self.active and path[:2]==('apps','codex'):
            from codex_toast import color
            from codex_notifications import GROUPS, split
            if 'codex' not in self._native:
                from config_codex import Native
                self._native['codex']=Native(self.styles.root,self.styles.selected)
            native=self._native['codex']
            resolved=native.resolve(key)
            source=resolved['source']
            kind,group,field=split(key)
            if resolved.get('inherited_from'):kind='finished'
            table='termux' if kind=='regular' else 'termux.'+kind
            annotation=(source+' · '+table+'.'+GROUPS[group].FIELDS[field]
                        if source==str(native.path) else source+' (default)')
            if resolved.get('inherited_from'):annotation+=' (inherited)'
            if field in ('fg','bg'):
                palette=dict(colors=self.styles.palette,palette=self.styles.native_palette)
                shade=color(value,palette,self.styles.root,'#000000' if field=='bg' else '#ffff00')
                return Glyph(scalar(shown),'0;'+self.styles.sgr_color(shade,field=='bg'),annotation)
            return AnnotatedValue(shown,annotation)
        if self.active and path[:2] in (('apps','wttr'),('apps','pkgs')):
            app=path[1]
            if app not in self._native:
                try:
                    from importlib import import_module
                    native=import_module('config_'+app).Native(self.styles.root,self.styles.selected)
                    self._native[app]=str(native.original)
                except (OSError,ValueError,ImportError):self._native[app]=''
            if self._native[app]:
                if path==('apps','wttr','temperature_scale','colors') and isinstance(value,list):
                    codes=tuple(self.weather_code(item) for item in value)
                    return AnnotatedValue(shown,self._native[app],item_codes=codes)
                if app=='wttr' and path[2:3] in (('icon_colors',),('night_icon_colors',)) and value is not None:
                    if len(path)==4 or len(path)==5 and path[-1] in ('fg','bg'):
                        shade=value if len(path)==4 else {path[-1]:value}
                        return Glyph(scalar(shown),self.weather_code(shade),self._native[app])
                return AnnotatedValue(shown,self._native[app])
        if value is not None:return shown
        if key=='icons.apps.tmux.codex_usage':
            sample=icon_sample(self.styles,'apps.tmux.codex_usage',self.styles.icon('applications.codex',app='tmux'))
            return Glyph(sample.text,sample.code,'codex.icon (inherited quota icon)')
        if len(path)==5 and (path[:4]==('icons','apps','tmux','status') or
                (path[:3]==('apps','tmux','indicators') and path[-1]=='text')):
            state=path[-2] if path[-1]=='text' else path[-1]
            if state in ('thinking','plan','plan_idle','plan_ready'):
                # Show the actual lower-row fallback. A Plan overlay may also
                # inherit a more specific Thinking icon during a detailed action.
                indicators=self.config.get('apps',{}).get('tmux',{}).get('indicators',{})
                base='open' if state in ('plan_idle','plan_ready') else 'working'
                inherited_text=(base,)
                if state=='plan_ready':
                    if indicators.get(state,{}).get('icon_mode')=='question':
                        base='question'
                        inherited_text=('attention',)
                    else:
                        inherited_text=('attention','open')
                glyph=self.styles.icon('status.'+state,None,app='tmux')
                source='icons.tmux.status.'+state
                if glyph is None:
                    for name in inherited_text:
                        glyph=indicators.get(name,{}).get('text')
                        source='tmux.indicators.'+name+'.text'
                        if glyph is not None:break
                if glyph is None:
                    source='icons.tmux.status.'+base
                    glyph=self.styles.icon('status.'+base,app='tmux')
                sample=icon_sample(self.styles,'apps.tmux.status.'+state,glyph)
                return Glyph(sample.text,sample.code,source+' (window fallback)')
        if path[:3]==('formatting','apps','tmux') and path[-1] in ('main_row','termux_row'):
            from tmux_config import row_positions
            cfg=self.config.get('formatting',{}).get('apps',{}).get('tmux',{})
            _,main,upper=row_positions(cfg,self.styles.selected['facts']['platform'])
            return AnnotatedValue(main if path[-1]=='main_row' else upper,'lib/dots/tmux_config.py (automatic row)')
        if key in ('apps.tmux.indicators.open.text','apps.tmux.indicators.working.text','apps.tmux.indicators.waiting.text','apps.tmux.indicators.question.text'):
            state=path[-2]
            mode=self.config.get('apps',{}).get('tmux',{}).get('indicators',{}).get(state,{}).get('icon_mode')
            if mode == 'harness':
                return AnnotatedValue(None,'tmux.indicators.'+state+'.icon_mode','harness icon')
            if state == 'question' and mode == 'suffix':
                state = 'question_suffix'
            resolved=self.styles.resolve('icons','status.'+state,'tmux')
            sample=icon_sample(self.styles,'apps.tmux.status.'+state,self.styles.icon('status.'+state,app='tmux'))
            from config_namespace import public_key
            source=public_key(resolved['declarations'][-1]['key'], type_first=True) if resolved['declarations'] else 'lib/dots/tmux_controls.py'
            return Glyph(sample.text,sample.code,source+' (fallback text)')
        if key=='apps.tmux.indicators.attention.text':
            return AnnotatedValue(None,'lib/dots/tmux_controls.py (inherits activity text)','activity icon')
        if path[:3]==('apps','tmux','battery') and path[-1] in ('critical','low'):
            if not self.active:
                return AnnotatedValue(None,'Battery provider (not inspected in this scope)','inherited')
            config=Path(os.environ.get('BATTERY_CONFIG') or Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')/'battery/config')
            tool=Path.home()/'repos/battery/battery'
            variable='BATTERY_'+path[-1].upper()
            if config.exists():return AnnotatedValue(None,str(config)+' (battery configuration; not evaluated)','inherited')
            value=os.environ.get(variable)
            if value and value.isdecimal():
                digits=value.lstrip('0') or '0'
                if len(digits)<=3 and int(digits)<=100:
                    return AnnotatedValue(int(digits),variable+' (environment)',value)
            match=re.search(r'\$\{'+variable+r':-([0-9]+)\}',read_data(tool))
            if match:
                digits=match[1].lstrip('0') or '0'
                # Percentages fit in three digits. Preserve any other provider literal verbatim.
                number=int(digits) if len(digits)<=3 else match[1]
                return AnnotatedValue(number,str(tool)+' (provider default)',match[1])
            return AnnotatedValue(None,'config/tmux/battery-status.py → battery provider','inherited')
        if path[:3] in (('apps','nvim','options'),('apps','nvim','diagnostics')):
            return AnnotatedValue(None,'config/nvim/lua/util/dots_config.lua (preserves Neovim '+path[2]+')','runtime value')
        if path[:4]==('formatting','apps','nvim','lualine'):
            return AnnotatedValue(None,'config/nvim/lua/util/dots_config.lua (existing Lualine component)','component padding')
        if key=='apps.fzf.preview':return AnnotatedValue(None,'lib/dots/fzf_config.py (no Config override)','caller preview')
        return value

    def tree(self,values,path=()):
        # Transform leaves only: the report must never gain additional keys.
        return {key:self.tree(value,(*path,key)) if isinstance(value,dict) else self.leaf((*path,key),value)
                for key,value in values.items()}
