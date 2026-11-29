from __future__ import annotations
import json
from pathlib import Path
from typing import Any

class KnowledgeGraphService:
    def __init__(self, data_root: Path, organization_service) -> None:
        self.data_root=data_root; self.organization_service=organization_service
        p=data_root/'organization_relationships.json'
        self.relationships=json.loads(p.read_text(encoding='utf-8')) if p.exists() else []
        cp=data_root/'country_ecosystems.json'
        self.country_profiles=json.loads(cp.read_text(encoding='utf-8')) if cp.exists() else []

    def graph(self, country: str|None=None, relationship: str|None=None, limit:int=250)->dict[str,Any]:
        orgs=self.organization_service.organizations(country=country) if country else self.organization_service.organizations()
        ids={o['id'] for o in orgs}; nodes=[]
        for o in orgs[:limit]:
            nodes.append({'id':o['id'],'label':o['short_name'],'name':o['name'],'type':o['organization_type'],'country':o['country'],'relevance':o.get('space_relevance','direct'),'url':f"/organizations-view/{o['id']}"})
        edges=[]
        for r in self.relationships:
            if relationship and r.get('relationship')!=relationship: continue
            if r.get('source_id') in ids:
                edges.append({'source':r.get('source_id'),'target':r.get('target_id'),'relationship':r.get('relationship'),'target_type':r.get('target_type')})
        return {'nodes':nodes,'edges':edges,'node_count':len(nodes),'edge_count':len(edges)}

    def countries(self)->list[dict[str,Any]]:
        all_orgs=self.organization_service.organizations(); groups={}
        for o in all_orgs:
            c=o.get('country') or 'Unknown'; groups.setdefault(c,[]).append(o)
        profiles=[]
        configured={p['name']:p for p in self.country_profiles}
        for name,records in groups.items():
            p=dict(configured.get(name,{})); p.update({'name':name,'organization_count':len(records),'direct_count':sum(x.get('space_relevance','direct')=='direct' for x in records),'supporting_count':sum(x.get('space_relevance')=='supporting' for x in records),'enabling_count':sum(x.get('space_relevance')=='enabling' for x in records),'types':sorted({x.get('organization_type') for x in records if x.get('organization_type')})})
            profiles.append(p)
        return sorted(profiles,key=lambda x:(-x['organization_count'],x['name']))

    def statistics(self)->dict[str,int]:
        countries=self.countries(); g=self.graph()
        return {'country_count':len(countries),'node_count':g['node_count'],'edge_count':g['edge_count'],'country_pack_count':len(self.country_profiles)}
