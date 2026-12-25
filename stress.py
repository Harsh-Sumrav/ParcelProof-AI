"""Perturb observed inputs while retaining the original reference labels."""
from engine import fixture,investigate
from collections import Counter
from pathlib import Path
import json

def stress():
    results={}
    for scenario in ['clean','buyer_spoof','missing_manifest','misbound_unguarded','misbound_guarded','missing_correction']:
        db,cases,gold=fixture(480,81)
        if scenario=='buyer_spoof':
            db.execute("UPDATE events SET verified=1, body='Signed and delivered' WHERE source='buyer'")
        elif scenario=='missing_manifest':
            db.execute("DELETE FROM links WHERE line='L1'")
        elif scenario.startswith('misbound'):
            # Simulate the accessory parcel being assigned to a single-unit disputed line.
            db.execute("""UPDATE links AS l SET box=(SELECT box FROM links x WHERE
                x.ord=l.ord AND x.shop=l.shop AND x.line='L2')
                WHERE line='L1' AND (SELECT count(*) FROM links y WHERE
                y.ord=l.ord AND y.shop=l.shop AND y.line='L1')=1""")
        elif scenario=='missing_correction':
            db.execute("DELETE FROM events WHERE replaces<>''")
        scores=Counter()
        for c in cases:
            _,label,refs=gold[c['order']]
            r=investigate(db,c,'unguarded' if scenario=='misbound_unguarded' else 'graph')
            scores['exact']+=r['status']==label and r['refs']==refs
            scores['false_support']+=r['status']=='supported' and label!='supported'
            scores['missed_support']+=r['status']!='supported' and label=='supported'
        results[scenario]=dict(scores)
        db.close()
    return results

if __name__=='__main__':
    result=stress()
    print(result)
    Path(__file__).with_name('stress.json').write_text(json.dumps(result,indent=2))
