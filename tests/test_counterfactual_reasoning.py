from pathlib import Path
from app.services.advanced_learning import AdvancedLearningService
from app.services.knowledge import SpaceKnowledgeService
from app.services.launch_systems import LaunchSystemsService
from app.services.learning import LearningService
from app.services.organizations import OrganizationService
from app.services.space_questions import SpaceQuestionService
from app.services.spacecraft import SpacecraftService

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'app/data'
def service():
    return SpaceQuestionService(
        advanced_learning_service=AdvancedLearningService(DATA/'advanced_learning_modules.json'),
        learning_service=LearningService(DATA/'learning_topics.json'),
        knowledge_service=SpaceKnowledgeService(DATA/'space_knowledge.json'),
        launch_systems_service=LaunchSystemsService(DATA),
        spacecraft_service=SpacecraftService(DATA),
        organization_service=OrganizationService(DATA),
    )

def test_earth_circular_orbit_scenario_answers_directly():
    result=service().answer(
        "What will happen if the earth's orbit changes shape to round instead of elliptical?",
        use_ai=False,
    )
    assert result['answer_mode']=='verified Sohogi fact record'
    answer=result['answer'].lower()
    assert 'already very close to circular' in answer
    assert 'seasons would still occur' in answer
    assert 'axial tilt' in answer
    assert 'same semi-major axis' in answer
    assert result['confidence']=='high'

def test_circular_orbit_does_not_return_random_transfer_sentences():
    result=service().answer(
        "What if Earth had a perfectly circular orbit?",
        use_ai=False,
    )
    answer=result['answer'].lower()
    assert 'first burn enters an elliptical transfer orbit' not in answer
    assert 'moon\'s orbit is tilted' not in answer

def test_unverified_counterfactual_is_blocked():
    result=service().answer(
        "What would happen if Saturn suddenly became cube shaped?",
        use_ai=False,
    )
    assert result['answer_mode']=='unverified counterfactual blocked'
    assert result['confidence']=='low'

def test_local_similarity_cannot_be_high_confidence():
    result=service().answer(
        "Explain an obscure orbital idea not in the verified facts",
        use_ai=False,
    )
    if result['answer_mode']=='local knowledge retrieval':
        assert result['confidence'] != 'high'

def test_entities_include_earth_orbit_and_sun():
    entities=service()._detect_entities(
        "What if Earth's orbit around the Sun became circular?"
    )
    assert {'earth','orbit','sun'}.issubset(entities)
