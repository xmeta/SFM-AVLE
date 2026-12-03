"""Descriptive analysis of the fixed axis-isolation pilot."""
from collections import defaultdict

AXES = ('predicate', 'direction', 'scope', 'negation')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def summarize(rows, plan):
    """Analyze planned rows, including explicit MISSING rows; never fill missing scores."""
    decode, world = plan['decode_cells'], plan['world_cells']
    require(len(decode) == 2 and len(world) > 1, 'cell census')
    require(len(rows) == 144 and len({r['sequence'] for r in rows}) == 144, 'request census')
    groups = defaultdict(list)
    details = []
    def describe(r):
        task = r['task']
        require(task in ('decode', 'world'), 'task')
        cells = decode if task == 'decode' else world
        indices = r['cell_indices']
        axes = r['axis_indices']
        require(indices and len(indices) == len(set(indices)) and all(type(i) is int and 0 <= i < len(cells) for i in indices), 'indices')
        require(axes in ([2], [0,1,2,3]) if task == 'decode' else axes == [], 'axes')
        require(r['mode'] in ('single','batch','batch-permuted') and r['constraint'] in ('free','grammar'), 'condition')
        if r['mode']=='single':
            require(len(indices)==1 and (task=='world' or axes==[2]), 'single coverage')
        else:
            require(set(indices)==set(range(len(cells))) and (task=='world' or axes==[0,1,2,3]), 'batch coverage')
            if r['mode']=='batch':
                require(indices==list(range(len(cells))), 'batch order')
        keys = [(i,a) for i in indices for a in axes] if task == 'decode' else [(i,None) for i in indices]
        gold = ''.join(cells[i]['gold'][a] if a is not None else cells[i]['gold'] for i,a in keys)
        require(len(gold) == r['decision_denominator'], 'denominator')
        observed = r['status'] == 'OBSERVED'
        require(observed or r['status'] == 'MISSING', 'status')
        valid = observed and r['format_valid'] is True
        if valid:
            d = r['decisions']
            require(isinstance(d,list) and len(d)==len(keys) and all(x in (('A','B') if task=='decode' else ('T','F')) for x in d), 'valid decisions')
            pred = dict(zip(keys,d))
        else:
            pred = {}
        correct = sum(pred.get(k)==g for k,g in zip(keys,gold)) if observed else None
        require(correct == r['correct'], 'score mismatch')
        axis_totals = {AXES[a]: {'correct':sum(pred.get(k)==g for k,g in zip(keys,gold) if k[1]==a) if observed else None,'denominator':len(indices)} for a in axes}
        structure = (sum(all(pred.get((i,a))==cells[i]['gold'][a] for a in range(4)) for i in indices) if observed else None) if axes==[0,1,2,3] else None
        pairs=[]
        if task=='world' and len(indices)==len(world):
            for p in plan['world_pairs']:
                i,j=p['indices']; a,b=pred.get((i,None)),pred.get((j,None)); g,h=world[i]['gold'],world[j]['gold']
                pairs.append({**p,'both_correct':a==g and b==h if observed else None,'relation_correct':(a!=b)==(g!=h) if a is not None and b is not None else None})
        usage=r['server_reported_usage']
        tokens=usage.get('total_tokens') if observed and isinstance(usage,dict) else None
        if type(tokens) is not int or tokens<0:
            tokens=None
        if isinstance(usage,dict) and ('prompt_tokens' in usage or 'completion_tokens' in usage):
            counts=[usage.get(k) for k in ('prompt_tokens','completion_tokens')]
            if not all(type(x) is int and x>=0 for x in counts) or sum(counts)!=tokens:
                tokens=None
        out={**r,'gold':gold,'observed':observed,'axis_totals':axis_totals,'structure_correct':structure,'structure_denominator':len(indices) if axes==[0,1,2,3] else None,'world_pairs':pairs,'raw_position_pattern':''.join(pred[k] for k in keys) if valid else None,'label_semantics':[{'cell_index':i,'axis_index':a,'gold':g,'prediction':pred.get((i,a)), 'decoded_value':cells[i]['options'][a]['AB'.index(pred[(i,a)])] if a is not None and (i,a) in pred else (pred.get((i,a)) if a is None else None)} for (i,a),g in zip(keys,gold)],'total_tokens':tokens}
        return out,pred
    for r in sorted(rows,key=lambda r:r['sequence']):
        out,pred=describe(r)
        details.append(out)
        groups[r['arm']].append((out,pred))
    require(len(groups)==9,'arm census')
    primary=[]; controls=[]; conditions=[]
    def match(a,b):
        x,px=a; y,py=b
        common=set(px)&set(py)
        xgold={(v['cell_index'],v['axis_index']):v['gold'] for v in x['label_semantics']}
        ygold={(v['cell_index'],v['axis_index']):v['gold'] for v in y['label_semantics']}
        shared=set(xgold)&set(ygold)
        return {'sequence':y['sequence'],'observed':y['observed'],'format_valid':y['format_valid'],'correct':y['correct'],'denominator':y['decision_denominator'],'matched_denominator':len(shared),'matched_correct':sum(py.get(k)==ygold[k] for k in shared) if y['observed'] else None,'both_valid_decisions':len(common),'cell_agreement':sum(px[k]==py[k] for k in common),'same_raw_position_string':x['raw_position_pattern']==y['raw_position_pattern'] if x['raw_position_pattern'] is not None and y['raw_position_pattern'] is not None and len(xgold)==len(ygold) else None}
    scope_pair=next((p['indices'] for p in plan['world_pairs'] if p['axis']=='scope' and world[p['indices'][0]]['gold']!=world[p['indices'][1]]['gold']),None)
    require(scope_pair is not None and len(scope_pair)==2,'scope flip pair')
    single_world_reference={(i,) for i in scope_pair}
    for arm, entries in groups.items():
        require(len(entries)==16,'arm request census')
        lookup={ (r['task'],r['mode'],r['constraint'],tuple(r['cell_indices']),tuple(r['axis_indices'])):(r,p) for r,p in entries}
        require(len(lookup)==16,'duplicate condition')
        single_world={tuple(r['cell_indices']) for r,p in entries if r['task']=='world' and r['mode']=='single' and r['constraint']=='free'}
        require(single_world==single_world_reference and len(single_world)==2,'common single-world coverage')
        require({tuple(r['cell_indices']) for r,p in entries if r['task']=='decode' and r['mode']=='single' and r['constraint']=='free'}=={(0,),(1,)},'single decode coverage')
        base=[(r,p) for r,p in entries if r['mode']=='batch' and r['constraint']=='free']
        require(len(base)==2 and {r['task'] for r,p in base}=={'decode','world'},'primary census')
        d=next(r for r,p in base if r['task']=='decode'); w=next(r for r,p in base if r['task']=='world')
        require(d['cell_indices']==[0,1] and d['axis_indices']==[0,1,2,3] and w['cell_indices']==list(range(len(world))),'primary coverage')
        obs=all(r['observed'] for r,p in base); valid=obs and all(r['format_valid'] is True for r,p in base)
        costs={k:sum(r[k] for r,p in base) for k in ('surface_utf8_bytes','rule_utf8_bytes','wire_utf8_bytes')}
        tokens=sum(r['total_tokens'] for r,p in base) if obs and all(r['total_tokens'] is not None for r,p in base) else None
        primary.append({'arm':arm,'all_observed':obs,'all_format_valid':valid if obs else None,'decode_correct':d['correct'],'world_correct':w['correct'],'decode_denominator':8,'world_denominator':len(world),'axis_totals':d['axis_totals'],'structure_correct':d['structure_correct'],'world_pairs':w['world_pairs'],'fidelity_qualified':valid and d['correct']==8 and w['correct']==len(world) if obs else None,**costs,'total_tokens':tokens,'planned_reuse':[{'episodes':n,'repeat_wire':n*costs['wire_utf8_bytes'],'rule_once_per_task':n*(costs['wire_utf8_bytes']-costs['rule_utf8_bytes'])+costs['rule_utf8_bytes']} for n in (1,10,100)]})
        for (task,mode,constraint,indices,axes), entry in lookup.items():
            r,p=entry
            if mode=='batch' and constraint=='free': continue
            original=next(e for e in base if e[0]['task']==task)
            record={**r,'coverage':'PARTIAL' if mode=='single' else 'FULL','matched_free_batch':match(entry,original)}
            if constraint=='grammar':
                free=lookup.get((task,mode,'free',indices,axes)); require(free is not None,'unmatched grammar')
                record['matched_free']=match(entry,free)
            if mode=='batch-permuted':
                expected=tuple(reversed(range(2))) if task=='decode' else tuple(plan['permutation'])
                require(indices==expected,'permutation')
                ordinary=next(e for e in entries if e[0]['task']==task and e[0]['mode']=='batch' and e[0]['constraint']==constraint)
                record['matched_original_order']=match(entry,ordinary)
            controls.append(record)
        for task in ('decode','world'):
            for mode in ('single','batch','batch-permuted'):
                for constraint in ('free','grammar'):
                    rr=[r for r,p in entries if (r['task'],r['mode'],r['constraint'])==(task,mode,constraint)]
                    require(len(rr)==(2 if mode=='single' else 1),'condition census')
                    conditions.append({'arm':arm,'task':task,'mode':mode,'constraint':constraint,'coverage':'PARTIAL' if mode=='single' else 'FULL','observed':sum(r['observed'] for r in rr),'requests':len(rr),'valid':sum(r['format_valid'] is True for r in rr),'correct':sum(r['correct'] for r in rr) if all(r['observed'] for r in rr) else None,'denominator':sum(r['decision_denominator'] for r in rr)})
    complete=all(a['all_observed'] and a['total_tokens'] is not None for a in primary)
    feasible=[a for a in primary if a['fidelity_qualified']]; eligible=[a for a in primary if a['all_format_valid']]
    def front(pool, accuracy=False):
        def vector(a):
            return ((-a['decode_correct'],-a['world_correct']) if accuracy else ()) + tuple(a[k] for k in ('surface_utf8_bytes','wire_utf8_bytes','total_tokens'))
        return [a['arm'] for a in pool if not any(all(x<=y for x,y in zip(vector(b),vector(a))) and vector(b)!=vector(a) for b in pool)]
    return {'primary':primary,'controls':controls,'rows':details,'conditions':conditions,'frontier_status':'INCOMPLETE' if not complete else 'COMPUTED' if feasible else 'NO-FEASIBLE-ARM','fidelity_constrained_front':front(feasible) if complete else None,'descriptive_front':front(eligible,True) if complete else None}
