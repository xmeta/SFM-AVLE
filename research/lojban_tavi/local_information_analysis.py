"""v050 descriptive information controls; v040 scoring remains unchanged."""
from . import local_axis_analysis as old

N_OLD = 144
N = 180


def summarize(rows, plan):
    require = old.require
    require(len(rows)==N and {r['sequence'] for r in rows}==set(range(N)), 'v050 request census')
    ordered=sorted(rows,key=lambda r:r['sequence'])
    old_plan={**plan}
    if 'requests' in old_plan:
        old_plan['requests']=old_plan['requests'][:N_OLD]
    result=old.summarize(ordered[:N_OLD],old_plan)
    require(len(plan['world_cells'])==16 and len(plan['world_pairs'])==10,'v050 world census')
    original={(r['arm'],r['task'],r['constraint']):r for r in result['rows'] if r['mode']=='batch'}
    permuted={(r['arm'],r['task'],r['constraint']):r for r in result['rows'] if r['mode']=='batch-permuted'}
    require(len(original)==len(permuted)==36 and set(original)==set(permuted),'v040 matched census')
    masked={}
    def valid(r):
        return r['status']=='OBSERVED' and r['format_valid'] is True
    def pattern(s):
        return {'constant':len(set(s))==1 if s else None,'alternating':all(a!=b for a,b in zip(s,s[1:])) if s and len(s)>1 else None}
    for r in ordered[N_OLD:]:
        key=(r['arm'],r['task'],r['constraint'])
        require(key in original and key not in masked,'masked match census')
        o=original[key]; gold=o['gold']; n=len(gold)
        require(r['mode']=='batch' and r.get('information')=='withheld' and r.get('scoring_role')=='latent-label-agreement' and type(r.get('matched_sequence')) is int and r['matched_sequence']==o['sequence'],'masked identity')
        require(r['cell_indices']==o['cell_indices'] and r['axis_indices']==o['axis_indices'] and r['decision_denominator']==n,'masked coverage')
        observed=r['status']=='OBSERVED'
        require(observed or r['status']=='MISSING','masked status')
        require(type(r['format_valid']) is bool if observed else r['format_valid'] is None,'masked format status')
        d=r['decisions']
        if valid(r):
            require(isinstance(d,list) and len(d)==n and all(x in ('A','B') if r['task']=='decode' else x in ('T','F') for x in d),'masked decisions')
            s=''.join(d); score=sum(a==b for a,b in zip(s,gold))
        else:
            require(d == [None]*n if observed else d is None,'masked invalid decisions')
            s=None; score=0 if observed else None
        require(score==r['correct'],'masked score mismatch')
        masked[key]={**r,'latent_gold':gold,'latent_label_matches':score,'latent_label_denominator':n,'raw_position_pattern':s,**pattern(s),'semantic_accuracy':None,'interpretation':'WITHHELD-INFORMATION-LATENT-LABEL-MATCH-ONLY'}
    require(set(masked)==set(original),'masked census')
    diagnostics=[]
    for key,o in original.items():
        p=permuted[key]; m=masked[key]; n=o['decision_denominator']
        both_order=valid(o) and valid(p)
        both_information=valid(o) and valid(m)
        def cells(r):
            return {(v['cell_index'],v['axis_index']):v['prediction'] for v in r['label_semantics']}
        a,b=cells(o),cells(p)
        require(set(a)==set(b) and len(a)==n,'order cell identity')
        agreement=sum(a[k]==b[k] for k in a) if both_order else None
        order_following=agreement==n and o['correct']==p['correct']==n if both_order else None
        delta=o['correct']-m['latent_label_matches'] if both_information else None
        excess=delta>0 and o['correct']*2>n if both_information else None
        # A tie is non-identification, never positive evidence of absence.
        status='EXCESS' if excess else 'NON-IDENTIFIED' if delta is None or delta==0 else 'NO-EXCESS'
        world_pairs=None
        if key[1]=='world':
            def pair_summary(r):
                pairs=r['world_pairs']; require(len(pairs)==10,'world pair census')
                return {'pairs':pairs,'both_correct':sum(x['both_correct'] is True for x in pairs) if r['status']=='OBSERVED' else None,
                        'relation_correct':sum(x['relation_correct'] is True for x in pairs) if valid(r) else None,'denominator':10}
            world_pairs={'original':pair_summary(o),'permuted':pair_summary(p)}
        free=original[(key[0],key[1],'free')]
        rescue=(free['format_valid'] is False and o['format_valid'] is True) if key[2]=='grammar' and free['status']==o['status']=='OBSERVED' else None
        diagnostics.append({'arm':key[0],'task':key[1],'constraint':key[2],'original_sequence':o['sequence'],'permuted_sequence':p['sequence'],'masked_sequence':m['sequence'],
                            'denominator':n,'original_status':o['status'],'permuted_status':p['status'],'masked_status':m['status'],
                            'original_format_valid':o['format_valid'],'permuted_format_valid':p['format_valid'],'masked_format_valid':m['format_valid'],
                            'original_correct':o['correct'],'permuted_correct':p['correct'],'masked_latent_label_matches':m['latent_label_matches'],
                            'order_cell_agreement':agreement,'same_raw_position_string':o['raw_position_pattern']==p['raw_position_pattern'] if both_order else None,
                            'order_following':order_following,'information_delta':delta,'information_excess':excess,'information_status':status,
                            'masked_above_half':m['latent_label_matches']*2>n if valid(m) else None,
                            'format_rescue':rescue,'grammar_valid_meaning_incomplete':o['correct']<n if key[2]=='grammar' and valid(o) else None,
                            'fixed_position_two_order_baseline':{'correct':n,'denominator':2*n},'world_pairs':world_pairs})
    evidence=[]
    for arm in sorted({k[0] for k in original}):
        rr=[r for r in diagnostics if r['arm']==arm]
        require(len(rr)==4,'strong evidence census')
        checks=[r[k] for r in rr for k in ('order_following','information_excess')]
        for r in rr:
            if r['world_pairs']:
                for p in r['world_pairs'].values():
                    checks.extend(p[k]==10 if p[k] is not None else None for k in ('both_correct','relation_correct'))
        strong=False if False in checks else None if None in checks else True
        evidence.append({'arm':arm,'strong_development_evidence':strong,'status':'SUPPORTED-FIXED-PANEL' if strong else 'INCOMPLETE' if strong is None else 'NOT-SUPPORTED','missing_checks':sum(x is None for x in checks),'failed_checks':sum(x is False for x in checks),'missing_requests':sorted({r[f'{kind}_sequence'] for r in rr for kind in ('original','permuted','masked') if r[f'{kind}_status']=='MISSING'}),'general_semantic_capability':None})
    return {**result,'masked_controls':sorted(masked.values(),key=lambda r:r['sequence']),'information_diagnostics':diagnostics,'strong_development_evidence':evidence,'information_limits':'Fixed public latent labels, rules and IDs remain; masked prompt length and late execution confound interpretation. No generalization or scientific independent replication. Front is old 144 primary only.'}
