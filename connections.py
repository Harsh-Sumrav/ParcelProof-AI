"""Relationship leads for reviewers. Shared identifiers never count as delivery evidence."""
import networkx as nx
def leads(rows,case,cutoff):
    mine=[r for r in rows if r['shop']=='Atlas' and r['day']<=cutoff]
    g=nx.Graph()
    for row in mine:
        root=('dispute',row['case'])
        for key in ['payment','buyer','device','shipment','refund']:
            if row.get(key):g.add_edge(root,(key,row[key]))
    root=('dispute',case)
    if root not in g:return []
    # Highly shared devices such as a public kiosk are excluded from inference.
    g.remove_nodes_from([n for n in g if n[0]=='device' and g.degree[n]>4])
    paths=nx.single_source_shortest_path(g,root,cutoff=4)
    return [path for node,path in paths.items() if node[0]=='dispute' and node!=root]
if __name__=='__main__':
    import json
    from pathlib import Path
    rows=json.loads(Path(__file__).with_name('relationships.json').read_text())
    print(json.dumps(leads(rows,'C1',10),indent=2))
