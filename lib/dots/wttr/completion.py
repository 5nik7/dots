"""Static weather completion and on-demand, read-only native Config candidates."""
from pathlib import Path
from progress import sequence
from core import ROOT, FIELDS
from metadata import (OPTIONS, BROWSE_OPTIONS, CONFIG_ACTIONS, CONFIG_OPTIONS, SHELLS,
                      STOCK_WORDS, STOCK_DESCRIPTIONS, SHORT_FLAGS, spellings)

FILES = dict(bash='wttr.bash', zsh='_wttr', fish='wttr.fish', powershell='wttr.ps1')

# The standalone scripts can also be installed without loading Dots shell
# integration. In that case only request completion records, never invoke wttr.
CONFIG_WORDS = [*CONFIG_ACTIONS, *(name for flag, _, _ in CONFIG_OPTIONS for name in spellings(flag))]
BASH_CONFIG = r'''  local pos=1
  while (( pos < COMP_CWORD )); do
    case ${COMP_WORDS[pos]} in
      --color|--icons) ((pos+=2)) ;;
      --color=*|--icons=*) ((++pos)) ;;
      *) break ;;
    esac
  done
  if (( pos < COMP_CWORD )) && [[ ${COMP_WORDS[pos]} == @(config|set) ||
        ( ${COMP_WORDS[pos]} == --config && ( pos+1 -eq COMP_CWORD || ${COMP_WORDS[pos+1]%%=*} == @(CONFIG_WORDS) ) ) ]]; then
    if declare -F _dots_complete_bash >/dev/null; then _dots_complete_bash "$@"; return; fi
    local kind value label reply i
    local -a args=("${COMP_WORDS[@]:0:COMP_CWORD+1}") paths
    # Readline leaves backslash quoting on previously completed map keys.
    for ((i=pos+1; i<=COMP_CWORD; ++i)); do
      if [[ ${args[i]} == @(icons|night_icons|icon_colors|night_icon_colors)'\['* ]]; then
        args[i]=${args[i]//\\/}
      fi
    done
    while IFS=$'\t' read -r kind value label; do
      case $kind in
        candidate)
          printf -v reply '%q' "$value"
          COMPREPLY+=("$reply")
          compopt -o noquote 2>/dev/null || :
          if [[ $label == Branch || $value == @(icon_colors|night_icon_colors)@(\[|.)*. ]]; then
            compopt -o nospace 2>/dev/null || :
          fi ;;
        file)
          mapfile -t paths < <(compgen -f -- "$cur")
          COMPREPLY+=("${paths[@]}")
          compopt -o filenames 2>/dev/null || : ;;
      esac
    done < <(command "${DOTS:+$DOTS/bin/}dots" __complete bash "$COMP_CWORD" -- "${args[@]}" 2>/dev/null)
    return
  fi
'''.replace('CONFIG_WORDS', '|'.join(CONFIG_WORDS))

ZSH_CONFIG = r'''  local -i pos=2
  while (( pos < CURRENT )); do
    case $words[pos] in
      --color|--icons) ((pos+=2)) ;;
      --color=*|--icons=*) ((++pos)) ;;
      *) break ;;
    esac
  done
  if (( pos < CURRENT )) && [[ $words[pos] == (config|set) ||
        ( $words[pos] == --config && ( pos+1 -eq CURRENT || ${words[pos+1]%%=*} == (CONFIG_WORDS) ) ) ]]; then
    if (( ${+functions[_dots]} )); then _dots "$@"; return; fi
    local kind value label wttr_map='' wttr_heading=''
    local -i cursor=$CURRENT
    local -a input_words=("${(@Q)words[1,CURRENT]}") descriptions candidates prefixes prefix_descriptions
    if [[ ${IN_FZF_TAB:-0} == 1 ]]; then
      local helper="${DOTS:-${commands[dots]:A:h:h}}/lib/dots/completion/wttr.zsh"
      [[ ! -r $helper ]] || { source "$helper" && _dots_wttr_key_context; }
    fi
    while IFS=$'\t' read -r kind value label; do
      if [[ $kind == file ]]; then _files
      elif [[ $label == Branch || $value == (icon_colors|night_icon_colors)(\[|.)*. ]]; then
        prefixes+=("$value")
        prefix_descriptions+=("$value${label:+ -- $label}")
      elif [[ $kind == candidate ]]; then
        candidates+=("$value")
        descriptions+=("$value${label:+ -- $label}")
      fi
    done < <(command "${DOTS:+$DOTS/bin/}dots" __complete zsh "$((cursor-1))" -- "${input_words[@]}" 2>/dev/null)
    if [[ -n $wttr_map ]]; then _dots_wttr_map_matches; return; fi
    (( ! ${#candidates} )) || compadd -U -d descriptions -a candidates
    (( ! ${#prefixes} )) || compadd -U -S '' -d prefix_descriptions -a prefixes
    return 0
  fi
'''.replace('CONFIG_WORDS', '|'.join(CONFIG_WORDS))

FISH_CONFIG = r'''function __wttr_config_context
    set -l args (commandline -opc)[2..]
    while set -q args[1]
        switch "$args[1]"
            case --color --icons
                set -e args[1..2]
            case '--color=*' '--icons=*'
                set -e args[1]
            case config set
                return 0
            case --config
                not set -q args[2]; or contains -- (string split -m1 = -- "$args[2]")[1] CONFIG_WORDS
                return $status
            case '*'
                return 1
        end
    end
    return 1
end
function __wttr_config_complete
    if functions -q __dots_complete_fish
        __dots_complete_fish
        return
    end
    set -l words (commandline -opc)
    set -l current (commandline -ct)
    if set -q __wttr_branch_retry
        set current "$__wttr_branch_retry"
        set -e __wttr_branch_retry
    else if status is-interactive; and contains -- "$words[-1]" get set; and string match -q '*..' -- "$current"
        set -g __wttr_branch_retry "$current"
        commandline --current-token --replace -- (string replace -r '\.\.$' '' -- "$current")
        commandline --function complete
        return
    end
    set -l cli dots
    if test -n "$DOTS"
        set cli "$DOTS/bin/dots"
    end
    for record in (command "$cli" __complete fish (count $words) -- $words "$current" 2>/dev/null)
        set -l fields (string split \t -- "$record")
        if test "$fields[1]" = candidate
            printf '%s\t%s\n' "$fields[2]" "$fields[3]"
        else if test "$fields[1]" = file
            __fish_complete_path "$current"
        end
    end
end
complete -c wttr -f -n __wttr_config_context -a '(__wttr_config_complete)' '''.replace('CONFIG_WORDS', ' '.join(CONFIG_WORDS)).rstrip()

POWERSHELL_CONFIG = r'''    $pos = 1
    while ($pos -le $index -and $parts[$pos] -cmatch '^--(color|icons)(=|$)') {
        if ($parts[$pos].Contains('=')) { $pos++ } else { $pos += 2 }
    }
    if ($pos -le $index -and ($parts[$pos] -cin @('config','set') -or
        ($parts[$pos] -ceq '--config' -and ($pos -eq $index -or $parts[$pos+1].Split('=')[0] -cin @('CONFIG_WORDS'))))) {
        $cli = if ($env:DOTS) { Join-Path $env:DOTS 'bin/dots.ps1' } else { 'dots.ps1' }
        $words = @('wttr') + $parts[1..$index] + @([string]$wordToComplete)
        $savedExit = $global:LASTEXITCODE
        try {
            foreach ($row in (& $cli __complete --display-types @words 2>$null)) {
                $fields = $row -split "`t", 4
                if ($fields[0] -eq 'file') {
                    [System.Management.Automation.CompletionCompleters]::CompleteFilename($wordToComplete)
                } elseif ($fields[0] -eq 'candidate') {
                    $value = $fields[1]
                    $insert = if ($value -cmatch '^[a-zA-Z0-9_./:=+-]+$') { $value } else {
                        "'" + [System.Management.Automation.Language.CodeGeneration]::EscapeSingleQuotedStringContent($value) + "'"
                    }
                    $tip = if ($fields[2]) { $fields[2] } else { $value }
                    $kind = if ($fields[3] -eq 'command') { 'Command' } elseif ($fields[3] -eq 'option') { 'ParameterName' }
                            elseif ($fields[2] -eq 'Branch' -or $value -cmatch '^(night_)?icon_colors(\[|\.).*\.$') { 'Namespace' }
                            else { 'ParameterValue' }
                    [System.Management.Automation.CompletionResult]::new($insert, $value, $kind, $tip)
                }
            }
        } finally { $global:LASTEXITCODE = $savedExit }
        return
    }
'''.replace('CONFIG_WORDS', "','".join(CONFIG_WORDS))


def choices():
    return {name: (list(FIELDS) if flag == '--get' else value.split('|') if value and '|' in value else [])
            for flag, value, _ in [*OPTIONS, *BROWSE_OPTIONS] if value for name in spellings(flag)}


def generate(shell):
    options = ' '.join(name for flag, _, _ in OPTIONS for name in spellings(flag))
    browse_options = ' '.join(name for flag, _, _ in BROWSE_OPTIONS for name in spellings(flag))
    stock_words = ' '.join(STOCK_WORDS)
    values = choices()
    file_flags = (*spellings('--config'), '--dir')
    help_flags = spellings('--help')
    if shell == 'bash':
        cases = '\n'.join(f"    {flag}) COMPREPLY=( $(compgen -W '{' '.join(items)}' -- \"$cur\") ); return ;;" for flag, items in values.items() if items)
        return '''# Generated by wttr completion bash; no weather calls.
_wttr() {
  local cur=${COMP_WORDS[COMP_CWORD]} prev=${COMP_WORDS[COMP_CWORD-1]}
  COMPREPLY=()
''' + BASH_CONFIG + '''  # Readline splits :translation at ':' with its default word breaks.
  if [[ $prev == : ]]; then
    case "${COMP_WORDS[COMP_CWORD-2]}" in
      VALUE_FLAGS|--dir|get) return ;;
    esac
    COMPREPLY=( $(compgen -W 'PAGES' -- "$cur") )
    return
  fi
  case "$prev" in
'''.replace('PAGES', ' '.join(w[1:] for w in STOCK_WORDS if w.startswith(':'))).replace('VALUE_FLAGS', '|'.join(values)) + cases + '''
    get) COMPREPLY=( $(compgen -W 'FIELDS' -- "$cur") ); return ;;
    FILE_FLAGS) compopt -o filenames 2>/dev/null; mapfile -t COMPREPLY < <(compgen -f -- "$cur"); return ;;
    VALUE_FLAGS) return ;;
  esac
  if [[ ${COMP_WORDS[1]} == completion ]]; then
    COMPREPLY=( $(compgen -W 'bash zsh fish powershell --all --install --dir HELP_FLAGS' -- "$cur") )
  elif [[ ${COMP_WORDS[1]} == browse ]]; then
    COMPREPLY=( $(compgen -W 'BROWSE_OPTIONS' -- "$cur") )
  else
    COMPREPLY=( $(compgen -W 'OPTIONS get completion browse config set STOCK' -- "$cur") )
  fi
  if [[ $cur == :* && $COMP_WORDBREAKS == *:* ]]; then
    COMPREPLY=( "${COMPREPLY[@]#:}" )
  fi
}
complete -F _wttr wttr
'''.replace('FIELDS', ' '.join(FIELDS)).replace('BROWSE_OPTIONS', browse_options).replace('OPTIONS', options).replace('STOCK', stock_words).replace('FILE_FLAGS', '|'.join(file_flags)).replace('VALUE_FLAGS', '|'.join(values)).replace('HELP_FLAGS', ' '.join(help_flags))
    if shell == 'zsh':
        descriptions = {**STOCK_DESCRIPTIONS, 'get': 'Query a weather field', 'completion': 'Generate or install completions',
                        'browse': 'Browse weather and session controls', 'config': 'Browse weather settings', 'set': 'Edit a weather setting'}
        described = ' '.join("'" + word.replace(':', '\\:') + ':' + description.replace(':', '\\:') + "'" for word, description in descriptions.items())
        specs, browse_specs = [], []
        for flag, value, description in [*OPTIONS, *[row for row in BROWSE_OPTIONS if row not in OPTIONS]]:
            action = ''
            if value:
                action = ':value:' + ('(' + ' '.join(values[flag]) + ')' if values[flag] else '_files' if flag == '--config' else '')
            names = spellings(flag)
            exclusion = '(' + ' '.join(names) + ')' if len(names) > 1 else ''
            for name in names:
                spec = "  '" + exclusion + name + '[' + description.replace("'", '') + ']' + action + "'"
                if (flag, value, description) in OPTIONS: specs.append(spec)
                if (flag, value, description) in BROWSE_OPTIONS: browse_specs.append(spec)
        return '#compdef wttr\n# Generated by wttr; no weather calls.\n_wttr() {\n  local context state state_descr line\n  typeset -A opt_args\n' + ZSH_CONFIG + '''  if [[ $words[2] == completion ]]; then
    _arguments '--all[All shells]' '--install[Install with backup]' '--dir[Destination]:directory:_files -/' HELP_FLAGS '*:shell:(bash zsh fish powershell)'
  elif [[ $words[2] == browse ]]; then
    _arguments -s BROWSE_SPECS '*:location:'
  else
    _arguments -s \\
'''.replace('BROWSE_SPECS', ' '.join(browse_specs)).replace('HELP_FLAGS', ' '.join("'(" + ' '.join(help_flags) + ')' + flag + "[Show help]'" for flag in help_flags)) + ' \\\n'.join(specs) + " \\\n  '*:argument:->argument'\n    if [[ $state == argument ]]; then\n      if [[ $words[2] == get ]]; then\n        compadd -- FIELDS\n      else\n        local -a stock_options\n        stock_options=(DESCRIBED)\n        _describe -t wttr-stock-options 'wttr.in options' stock_options\n      fi\n    fi\n  fi\n}\n_wttr \"$@\"\n".replace('FIELDS', ' '.join(FIELDS)).replace('STOCK', stock_words).replace('DESCRIBED', described)
    if shell == 'fish':
        rows = ["complete -c wttr -n '__fish_use_subcommand' -a 'get completion browse config set'",
                "complete -c wttr -n '__fish_prev_arg_in get' -a '" + ' '.join(FIELDS) + "'",
                "complete -c wttr -n '__fish_seen_subcommand_from completion' -a 'bash zsh fish powershell'",
                "complete -c wttr -n '__fish_seen_subcommand_from completion' -l all -d 'All shells'",
                "complete -c wttr -n '__fish_seen_subcommand_from completion' -l install -d 'Install with backup'",
                "complete -c wttr -n '__fish_seen_subcommand_from completion' -l dir -r -F -d 'Destination directory'",
                "complete -c wttr -n '__fish_seen_subcommand_from completion' -l help -s " + SHORT_FLAGS['--help'][1:] + " -d 'Show help'"]
        for word, description in STOCK_DESCRIPTIONS.items():
            rows.append("complete -c wttr -n 'not __fish_seen_subcommand_from get completion browse; and not __fish_prev_arg_in " + " ".join(values) + "' -a '" + word + "' -d '" + description + "'")
        for flag, value, description in [*OPTIONS, *[row for row in BROWSE_OPTIONS if row not in OPTIONS]]:
            condition = ('not __fish_seen_subcommand_from completion' if (flag, value, description) in BROWSE_OPTIONS and (flag, value, description) in OPTIONS else
                         '__fish_seen_subcommand_from browse' if (flag, value, description) in BROWSE_OPTIONS else
                         'not __fish_seen_subcommand_from completion browse')
            row = f"complete -c wttr -n '{condition}' -l {flag[2:]} -d '{description}'"
            if flag in SHORT_FLAGS:
                row += ' -s ' + SHORT_FLAGS[flag][1:]
            if value:
                row += ' -r'
                if flag == '--config': row += ' -F'
                if values[flag]: row += " -a '" + ' '.join(values[flag]) + "'"
            rows.append(row)
        static = [row.replace("-n '", "-n 'not __wttr_config_context; and ", 1) for row in rows]
        return '\n'.join(['# Generated by wttr; no weather calls.', 'complete -c wttr -f', FISH_CONFIG, *static]) + '\n'
    if shell == 'powershell':
        descriptions = {**STOCK_DESCRIPTIONS, **{name: desc for flag, _, desc in [*OPTIONS, *BROWSE_OPTIONS] for name in spellings(flag)}}
        tooltips = "\n".join("    $descriptions.Add('" + word.replace("'", "''") + "', '" + desc.replace("'", "''") + "')" for word, desc in descriptions.items())
        # Literal AST values only; do not evaluate a command line to complete it.
        cases = '\n'.join("        '" + k + "' { $items = @(" + ','.join("'" + v + "'" for v in vs) + "); break }" for k, vs in {**values, 'get': list(FIELDS)}.items())
        return '''# Generated by wttr; no weather calls.
Register-ArgumentCompleter -Native -CommandName wttr,wttr.ps1 -ScriptBlock {
    param($wordToComplete, $commandAst, $cursorPosition)
    $parts = @($commandAst.CommandElements | Where-Object { $_.Extent.EndOffset -le $cursorPosition } | ForEach-Object {
        if ($_ -is [System.Management.Automation.Language.StringConstantExpressionAst]) { $_.Value } else { $_.Extent.Text }
    })
    $index = $parts.Count - 1
    if ($wordToComplete -and $index -ge 0 -and $commandAst.CommandElements[$index].Extent.EndOffset -eq $cursorPosition) { $index-- }
    $prev = if ($index -ge 0) { $parts[$index] } else { '' }
''' + POWERSHELL_CONFIG + '''    $items = @('OPTIONS','get','completion','browse','config','set','STOCK')
    if ($parts.Count -gt 1 -and $parts[1] -eq 'completion') { $items = @('bash','zsh','fish','powershell','--all','--install','--dir','HELP_FLAGS') }
    if ($parts.Count -gt 1 -and $parts[1] -eq 'browse') { $items = @('BROWSE_OPTIONS') }
    switch -CaseSensitive ($prev) {
CASES
    }
    if ($prev -cin @('FILE_FLAGS')) {
        [System.Management.Automation.CompletionCompleters]::CompleteFilename($wordToComplete)
        return
    }
    $descriptions = [System.Collections.Generic.Dictionary[string,string]]::new([StringComparer]::Ordinal)
TOOLTIPS
    $items | Where-Object { $_.StartsWith($wordToComplete, [StringComparison]::Ordinal) } | ForEach-Object {
        $tip = if ($descriptions.ContainsKey($_)) { $descriptions[$_] } else { $_ }
        [System.Management.Automation.CompletionResult]::new($_, $_, 'ParameterValue', $tip)
    }
}
'''.replace('BROWSE_OPTIONS', "','".join(browse_options.split())).replace('OPTIONS', "','".join(options.split())).replace('CASES', cases).replace('STOCK', "','".join(STOCK_WORDS)).replace('TOOLTIPS', tooltips).replace('FILE_FLAGS', "','".join(file_flags)).replace('HELP_FLAGS', "','".join(help_flags))
    raise ValueError('unknown completion shell')


def install(shells, directory=None):
    with sequence('Install weather completions', 2) as phases:
        from file_platform import state_root
        from transactions import Store, digest, parents_safe
        operations, guards, targets = [], {}, []
        with phases.step('Generate completions'), sequence('Generate shell completions', len(shells), unit='shell') as generated:
            for shell in shells:
                with generated.step(shell):
                    parent = Path(directory).absolute() if directory else ROOT / 'shells' / shell / 'completions'
                    path = parent / FILES[shell]
                    parents_safe(path)
                    if path.is_symlink() or (path.exists() and not path.is_file()):
                        raise ValueError('completion target must be a regular file: ' + str(path))
                    text = generate(shell)
                    targets.append(path)
                    before = digest(path)
                    guards[str(path)] = before
                    if path.exists() and path.read_text(encoding='utf-8') == text:
                        continue
                    operations.append({'path': str(path), 'text': text})
        with phases.step('Install completions'):
            result = Store(state_root()).apply('wttr-completion', operations, guards, retain=True)
        return result, targets
