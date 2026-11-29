from pathlib import Path
from app.services.organizations import OrganizationService
ROOT=Path(__file__).resolve().parents[1]
def service(): return OrganizationService(ROOT/'app'/'data')
def test_cdac_exists_and_is_enabling():
 r=service().organization('cdac'); assert r; assert r['space_relevance']=='enabling'; assert 'high_performance_computing' in r['roles']
def test_isro_centres_are_individually_registered():
 ids={x['id'] for x in service().organizations(country='India')}
 assert {'vssc','lpsc','ursc','sac','nrsc','istrac','sdsc-shar','iprc','iisu','leos'}.issubset(ids)
def test_indian_private_space_ecosystem_exists():
 ids={x['id'] for x in service().organizations(country='India')}
 assert {'skyroot','agnikul','bellatrix-aerospace','pixxel','dhruva-space','digantara'}.issubset(ids)
def test_relevance_filters_work():
 assert service().organizations(space_relevance='enabling')
 assert service().organizations(space_relevance='supporting')
 assert service().organizations(space_relevance='direct')
def test_registry_is_substantially_expanded():
 assert service().statistics()['organization_count'] >= 100
 assert service().statistics()['india_count'] >= 40
