"""Pure goal hierarchy projection and inert FZF snapshot filtering; never opens a goal store."""
import json
import os
from pathlib import Path
import subprocess
import sys


def rank(goal):
    return ({'high':0,'normal':1,'low':2}[goal['priority']],goal['due'] or '9999-99-99',goal['created'],goal['id'])


def tree(matches,goals):
    by_id={goal['id']:goal for goal in goals};matched={g['id'] for g in matches};visible=set(matched)
    for goal in matches:
        current=goal;seen=set()
        while current.get('parent') in by_id and current['parent'] not in seen:
            seen.add(current['parent']);visible.add(current['parent']);current=by_id[current['parent']]
    children={}
    for identity in visible:
        goal=by_id[identity];parent=goal.get('parent') if goal.get('parent') in visible else None
        children.setdefault(parent,[]).append(goal)
    result=[];seen=set()
    def visit(parent,depth):
        for goal in sorted(children.get(parent,[]),key=rank):
            if goal['id'] in seen:continue
            seen.add(goal['id']);result.append((goal,depth,goal['id'] not in matched));visit(goal['id'],depth+1)
    visit(None,0)
    return result


def ranked_indices(snapshot,query):
    eligible=snapshot['eligible']
    if not query:return eligible
    data=b''.join((str(i)+'\t'+snapshot['search'][i]+'\0').encode() for i in eligible)
    environment=dict(os.environ,FZF_DEFAULT_OPTS='',FZF_DEFAULT_OPTS_FILE='',FZF_DEFAULT_COMMAND='',BASH_ENV='',ENV='')
    result=subprocess.run(['fzf','--read0','--print0','--ansi','--delimiter=\t','--with-nth=2..','--filter='+query],input=data,capture_output=True,env=environment,timeout=5)
    if result.returncode not in (0,1):raise ValueError('goal search failed')
    matches=[]
    valid=set(eligible)
    for record in result.stdout.split(b'\0'):
        if not record:continue
        token=record.partition(b'\t')[0]
        if not token.isdigit() or int(token) not in valid:raise ValueError('invalid search identity')
        matches.append(int(token))
    return matches


def match_indices(snapshot,query):
    return set(ranked_indices(snapshot,query))


def selection(snapshot, query):
    """Use the same row order for initial focus and subsequent query reloads."""
    indices = ranked_indices(snapshot, query)
    matches = set(indices)
    if 'goals' not in snapshot:
        return None, matches, indices
    goals = snapshot['goals']
    positions = {goal['id']: i for i, goal in enumerate(goals)}
    rows = tree([goals[i] for i in indices], goals)
    header = f'header\t{len(matches)} matching goals'
    if len(rows) > len(matches):
        header += ' · ancestors are read-only'
    return header, matches, [positions[g['id']] for g, _, _ in rows]


def filtered(snapshot, query):
    header, matches, indices = selection(snapshot, query)
    records = [header] if header is not None else []
    for i in indices:
        text = snapshot['labels' if i in matches else 'context'][i]
        records.append(str(i) + '\t' + text)
    return b''.join((r + '\0').encode() for r in records), matches, indices


def main():
    # The owning browser creates a private bounded JSON transport. This helper
    # only reads it and emits inert records; there are no store/controller imports.
    path=Path(os.environ['DOTS_TODO_TREE_DATA'])
    if not path.is_file() or path.is_symlink() or path.stat().st_size>16*1024*1024:raise ValueError('unsafe tree snapshot')
    snapshot=json.loads(path.read_text())
    if snapshot.get('schema')!=1:raise ValueError('invalid tree snapshot')
    query=sys.argv[1] if len(sys.argv)==2 else ''
    sys.stdout.buffer.write(filtered(snapshot,query)[0])

if __name__=='__main__':
    try:main()
    except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError):sys.exit(1)
