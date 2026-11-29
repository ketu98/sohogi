from pathlib import Path
from app.services.organizations import OrganizationService
from app.services.knowledge_graph import KnowledgeGraphService
ROOT=Path(__file__).resolve().parents[1]
def services():
 o=OrganizationService(ROOT/'app/data'); return o,KnowledgeGraphService(ROOT/'app/data',o)
def test_global_country_packs_exist():
 o,g=services(); names={c['name'] for c in g.countries()}; assert {'India','United States','Japan','China','Russia','Canada','South Korea','United Kingdom','France','Germany','Italy','United Arab Emirates','Australia','Brazil'}.issubset(names)
def test_major_centres_exist():
 o,g=services(); ids={x['id'] for x in o.organizations()}; assert {'nasa-johnson','esa-estec','jaxa-tsukuba','cast','rsc-energia','inpe','ral-space'}.issubset(ids)
def test_graph_has_nodes_and_relationships():
 o,g=services(); graph=g.graph(); assert graph['node_count']>=150; assert graph['edge_count']>=20
def test_country_filter_works():
 o,g=services(); graph=g.graph(country='Japan'); assert graph['node_count']>=5; assert all(n['country']=='Japan' for n in graph['nodes'])
