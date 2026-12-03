"""Reviewed Neovim color families, expressed in native highlight names.

Members have the same role, full symbolic style, and Mocha behavior. Listing
them explicitly keeps a plugin update from silently changing a setting's scope.
"""

# A linked target is included only when all its catalogued dependents also
# belong to the family. For example, Function colors MiniIconsAzure, and
# FloatBorder has a personal definition. Set their syntax/UI leaves directly.
FAMILIES = {
    'borders': (
        'BlinkCmpDocBorder', 'BlinkCmpMenuBorder', 'BlinkCmpSignatureHelpBorder',
        'LazyBorder', 'LspInfoBorder', 'MasonBorder', 'NoiceCmdlinePopupBorder',
        'NoiceConfirmBorder', 'NoicePopupBorder', 'SnacksInputBorder',
        'SnacksPickerBorder', 'SnacksPickerInputBorder', 'SnacksPickerListBorder',
        'SnacksPickerPreviewBorder', 'TelescopePreviewBorder', 'TelescopePromptBorder',
        'TelescopeResultsBorder', 'WhichKeyBorder',
    ),
    'titles': (
        'SnacksInputTitle', 'SnacksPickerTitle', 'TelescopePreviewTitle',
        'TelescopePromptTitle', 'TelescopeResultsTitle', 'TelescopeTitle', 'WhichKeyTitle',
    ),
    'separators': ('WinSeparator', 'MsgSeparator', 'VertSplit'),
    'indent_guides': ('IblIndent', 'IndentBlanklineChar', 'SnacksIndent'),
    'indent_scopes': ('IblScope', 'IndentBlanklineContextChar', 'MiniIndentscopeSymbol'),
    'git_added': (
        'Added', '@diff.plus', 'diffAdded', 'GitSignsAddNr', 'MiniDiffSignAdd',
        'SnacksPickerGitStatusAdded',
    ),
    'git_changed': (
        'Changed', '@diff.delta', 'diffChanged', 'GitSignsChangeNr', 'MiniDiffSignChange',
        'SnacksPickerGitStatusModified',
    ),
    'git_deleted': (
        'Removed', '@diff.minus', 'diffRemoved', 'GitSignsDeleteNr', 'GitSignsTopdeleteNr',
        'MiniDiffSignDelete', 'SnacksPickerGitStatusDeleted',
    ),
    'git_untracked': ('GitSignsUntrackedNr', 'SnacksPickerGitStatusUntracked'),
    'functions': (
        '@function', '@function.builtin', '@function.call', '@function.method',
        '@function.method.call', '@lsp.type.function', '@lsp.type.method',
    ),
    'keywords': (
        'Keyword', '@keyword', '@keyword.function', '@keyword.return', '@lsp.type.keyword',
        'Conditional', '@keyword.conditional', 'Exception', '@keyword.exception',
        'Repeat', '@keyword.repeat',
    ),
    'types': (
        'Type', '@constructor', '@lsp.type.class', '@lsp.type.enum', '@lsp.type.interface',
        '@lsp.type.type', '@lsp.type.typeParameter', '@type', '@type.builtin',
        'StorageClass', 'Structure', '@lsp.type.struct', 'Typedef', '@type.definition',
    ),
    'strings': ('@string', '@string.documentation', '@lsp.type.string'),
    'characters': ('Character', '@character'),
    'constants': ('@constant', '@lsp.type.enumMember'),
    'numbers': ('@number', '@lsp.type.number', 'Float', '@number.float'),
    'booleans': ('Boolean', '@boolean'),
    'operators': ('Operator', '@operator', '@keyword.operator', '@lsp.type.operator'),
    'delimiters': ('Delimiter', '@punctuation.bracket', '@punctuation.delimiter', '@tag.delimiter'),
    'variables': ('@variable', '@lsp.type.variable'),
    'parameters': ('@variable.parameter', '@lsp.type.parameter'),
    'properties': ('@variable.member', '@lsp.type.property', '@property'),
    # Diagnostic{Error,Warn,...} also colors Mini icons, and the four personal
    # virtual-text styles stay individual even when they match the sign color.
    **{
        'diagnostic_' + severity.lower(): tuple(
            'Diagnostic' + kind + severity for kind in ('Floating', 'Sign', 'VirtualLines')
        ) + (('DiagnosticVirtualTextOk',) if severity == 'Ok' else ())
        for severity in ('Error', 'Warn', 'Info', 'Hint', 'Ok')
    },
}


# Personal assignments in config/nvim/lua/config/highlights/{anodize,catppuccin}.lua,
# including conditional Mocha styles and plugin-owned buffer/statusline surfaces.
# Keep the complete Snacks dashboard individually addressable in the compact view.
PROTECTED = frozenset({
    'Comment', 'CursorLine', 'CursorLineNr', 'FloatBorder', 'FloatFooter', 'FloatTitle',
    'GitSignsAdd', 'GitSignsChange', 'GitSignsDelete', 'LazyNormal', 'LineNr',
    'MasonNormal', 'NonText', 'NormalFloat', 'NormalNC', 'NotifyBackground',
    'Pmenu', 'PmenuMatch', 'PmenuSbar', 'SnacksBackdrop', 'SnacksIndentChunk',
    'SnacksIndentScope', 'SnacksNormal', 'SnacksNormalNC', 'SnacksWinBar', 'SnacksWinBarNC',
    'TelescopeBorder', 'Visual', 'lualinedir',
    'illuminatedWord', 'illuminatedCurWord', 'illuminatedWordRead', 'illuminatedWordText',
    'IlluminatedWordWrite', 'LspReferenceRead', 'LspReferenceText', 'LspReferenceWrite',
    *('DiagnosticVirtualText' + kind for kind in ('Error', 'Warn', 'Info', 'Hint')),
    *('SnacksDashboard' + slot for slot in (
        'Desc', 'Dir', 'File', 'Footer', 'Header', 'Icon', 'Key', 'Normal', 'Special', 'Title',
    )),
    *('SnacksPicker' + slot for slot in (
        'CursorLine', 'ListCursorLine', 'PreviewCursorLine', 'Prompt', 'Dir', 'Dimmed', 'Totals', 'Match',
    )),
    *('BufferLine' + slot for slot in ('Background', 'BufferSelected', 'BufferVisible', 'Diagnostic', 'Fill', 'Modified')),
    *('lualine_a_' + mode for mode in ('command', 'insert', 'normal', 'replace', 'terminal', 'visual')),
    *('Notify' + level + slot for level in ('DEBUG', 'ERROR', 'INFO', 'TRACE', 'WARN')
      for slot in ('Body', 'Border', 'Icon', 'Title')),
    *('SnacksNotifier' + slot + level for level in ('Debug', 'Error', 'Info', 'Trace', 'Warn')
      for slot in ('', 'Border', 'Icon', 'Title')),
})


def simple_native_groups(native):
    """Include each protected style and each native group the user has set."""
    return PROTECTED.union(name for name, style in native.get('highlights', {}).items()
                           if any(value is not None for value in style.values()))
