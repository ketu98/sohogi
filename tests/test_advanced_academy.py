from pathlib import Path
from app.services.advanced_learning import AdvancedLearningService
ROOT=Path(__file__).resolve().parents[1]
def svc(): return AdvancedLearningService(ROOT/'app/data/advanced_learning_modules.json')
def test_core_tracks():
 ids={x['id'] for x in svc().modules()}
 assert {'celestial-bodies','orbital-mechanics','propellants','engine-cycles','space-travel'}.issubset(ids)
def test_levels(): assert svc().levels()==['Foundation','Engineering','Advanced']
def test_content_layers():
 for x in svc().modules():
  assert x['objectives'] and x['concepts'] and x['case_study'] and x['links']
