import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from recalltrace.database import Base
from recalltrace.decision.stored_memory import StoredMemoryConflict
from recalltrace.decision.task_models import TaskResult, TaskStatus
from recalltrace.memory.proposal_schemas import ProposalCreate, ProposalDecision
from recalltrace.memory.proposal_tables import MemoryProposalRow, RegressionMemoryRow, RegressionTestRow
from recalltrace.memory.proposals import ProposalConflictError, approve_proposal, create_proposal
from recalltrace.memory.regression_schemas import RegressionCapture
from recalltrace.memory.regressions import capture_regression, list_regressions
from recalltrace.memory.store import add_memory, delete_memory, update_memory, get_memory_history


class Provider:
    def __init__(self, callback=None):
        self.requests = []
        self.callback = callback

    def evaluate(self, request):
        self.requests.append(request)
        if self.callback:
            callback, self.callback = self.callback, None
            callback()
        notes = [item for item in request.evidence if item.kind == 'memory']
        if not notes:
            return TaskResult(request.task_id, TaskStatus.NEEDS_INFORMATION, None,
                              'No note.', (), ('note',), 'fixture')
        return TaskResult(request.task_id, TaskStatus.ANSWERED,
                          'Yes' if 'good' in notes[0].content else 'No',
                          'Read note.', (notes[0].evidence_id,), (), 'fixture')


def key(answer='Yes'):
    return {'status': 'answered', 'answer': answer, 'author': 'human', 'source': 'verified fixture'}


def data(content='good confirmed', memory_id='m', version=1, task_id='task'):
    return {'author': 'writer', 'change': {'operation': 'update', 'memory_id': memory_id,
            'expected_version': version, 'content': content, 'source': 'fixture'},
            'cases': [{'task_id': task_id, 'question': 'Is it good?',
                       'memories': [{'memory_id': memory_id, 'version': version}],
                       'expected_baseline': key(), 'expected_candidate': key()}]}


def confirmation(task_id='task', expected=None):
    return RegressionCapture.model_validate({'task_id': task_id, 'name': 'Preserve answer',
            'reviewer': 'human', 'reason': 'Reviewed source and correct answer.',
            'expected': expected or key(), 'confirmed': True})


def save(session, value=None, provider=None):
    return create_proposal(session, payload=ProposalCreate.model_validate(value or data()),
                           provider=provider or Provider())


def seed(session, memory_id='m'):
    add_memory(session, memory_id=memory_id, content='good', memory_type='fact', source='fixture')


def failed(session, task_id='task'):
    return save(session, data('bad', task_id=task_id))


@pytest.fixture
def sessions(tmp_path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'regressions.db').as_posix()}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    yield factory
    engine.dispose()


def test_capture_is_explicit_persistent_and_preserves_lineage_without_inference_or_writes(sessions):
    provider = Provider()
    with sessions() as session:
        seed(session)
        source = save(session, data('bad'), provider)
        captured = capture_regression(session, source.proposal_id, confirmation(expected=key('No')), principal='authenticated-admin')
        assert len(provider.requests) == 3
        assert len(get_memory_history(session, 'm')) == 1
        assert captured.case.expected_baseline == captured.case.expected_candidate
        assert captured.case.expected_candidate.answer == 'No'
        assert source.snapshot['input']['cases'][0]['expected_candidate']['answer'] == 'Yes'
        assert captured.source_snapshot_hash == source.snapshot_hash
        assert captured.source_report_hash == source.report_hash
        assert captured.confirmed_principal == 'authenticated-admin'
    with sessions() as session:
        listed = list_regressions(session)
        assert listed[0].case_hash == captured.case_hash
        assert list_regressions(session, memory_id='unrelated') == []
        assert list_regressions(session, offset=1) == []
        with pytest.raises(ProposalConflictError, match='already'):
            capture_regression(session, source.proposal_id, confirmation())


@pytest.mark.parametrize('mutation', ['missing_confirmation', 'false_confirmation', 'missing_key', 'wrong_author'])
def test_confirmation_requires_human_owned_explicit_key(mutation):
    value = confirmation().model_dump(mode='json')
    if mutation == 'missing_confirmation':
        value.pop('confirmed')
    elif mutation == 'false_confirmation':
        value['confirmed'] = False
    elif mutation == 'missing_key':
        value.pop('expected')
    else:
        value['expected']['author'] = 'someone-else'
    with pytest.raises(ValueError):
        RegressionCapture.model_validate(value)


def test_passing_task_and_missing_task_cannot_be_captured(sessions):
    with sessions() as session:
        seed(session)
        source = save(session)
        with pytest.raises(ValueError, match='changed, failed'):
            capture_regression(session, source.proposal_id, confirmation())
        with pytest.raises(ValueError, match='must exist'):
            capture_regression(session, source.proposal_id, confirmation('absent'))


@pytest.mark.parametrize('target', ['source_report', 'document', 'lineage', 'index'])
def test_capture_and_read_reject_tampering(sessions, target):
    with sessions() as session:
        seed(session)
        source = failed(session)
        if target == 'source_report':
            session.get(MemoryProposalRow, source.proposal_id).report_json = '{}'
            session.commit()
            with pytest.raises(ProposalConflictError, match='integrity'):
                capture_regression(session, source.proposal_id, confirmation())
            return
        captured = capture_regression(session, source.proposal_id, confirmation())
        row = session.get(RegressionTestRow, captured.regression_id)
        if target == 'document':
            row.document_json = '{}'
        elif target == 'lineage':
            row.source_task_id = 'forged'
        else:
            session.delete(session.get(RegressionMemoryRow, (captured.regression_id, 'm')))
        session.commit()
        with pytest.raises(ProposalConflictError):
            list_regressions(session)


def test_auto_replay_rebinds_versions_and_unrelated_changes_skip(sessions):
    with sessions() as session:
        seed(session)
        seed(session, 'other')
        source = failed(session)
        captured = capture_regression(session, source.proposal_id, confirmation())
        update_memory(session, memory_id='m', content='good newer', source='new')
        provider = Provider()
        preview = save(session, data(version=2), provider)
        assert len(provider.requests) == 6
        assert preview.snapshot['regressions'][0]['regression_id'] == captured.regression_id
        replay = preview.snapshot['input']['cases'][1]
        assert replay['memories'][0]['version'] == 2
        assert preview.snapshot['tasks'][1]['baseline']['evidence'][0]['content'] == 'good newer'
        assert captured.case.memories[0].version == 1
        assert not hasattr(provider.requests[3], 'expected_candidate')
        unrelated = Provider()
        assert save(session, data(memory_id='other'), unrelated).snapshot['regressions'] == []
        assert len(unrelated.requests) == 3


def test_regression_failure_blocks_otherwise_passing_caller_case(sessions):
    with sessions() as session:
        seed(session)
        source = failed(session)
        capture_regression(session, source.proposal_id, confirmation())
        value = data('bad')
        value['cases'][0]['expected_candidate'] = key('No')
        preview = save(session, value)
        assert preview.report['reports'][0]['candidate_matches_expected'] is True
        assert preview.report['reports'][1]['candidate_matches_expected'] is False
        with pytest.raises(ProposalConflictError, match='cannot be applied'):
            approve_proposal(session, preview.proposal_id, ProposalDecision(reviewer='human', reason='reviewed'))
        assert len(get_memory_history(session, 'm')) == 1


@pytest.mark.parametrize('during_inference', [False, True])
def test_new_relevant_regression_invalidates_preview_or_inflight_run(sessions, during_inference):
    with sessions() as session:
        seed(session)
        source = failed(session)
        def capture():
            with sessions() as another:
                capture_regression(another, source.proposal_id, confirmation())
        if during_inference:
            with pytest.raises(ProposalConflictError, match='regression tests changed'):
                save(session, provider=Provider(capture))
            assert len(session.scalars(select(MemoryProposalRow)).all()) == 1
        else:
            preview = save(session)
            capture()
            with pytest.raises(ProposalConflictError, match='regression tests changed'):
                approve_proposal(session, preview.proposal_id, ProposalDecision(reviewer='human', reason='reviewed'))


def test_summary_replay_preserves_partial_context_without_injecting_target(sessions):
    with sessions() as session:
        seed(session)
        seed(session, 'other')
        source = failed(session)
        capture_regression(session, source.proposal_id, confirmation())
        value = data(memory_id='other')
        value['change']['operation'] = 'summarize'
        value['change']['summary_sources'] = [{'memory_id': 'm', 'version': 1}]
        value['cases'][0]['memories'].append({'memory_id': 'm', 'version': 1})
        preview = save(session, value)
        task = preview.snapshot['tasks'][1]
        assert [item['evidence_id'] for item in task['baseline']['evidence']] == ['m']
        assert task['candidate']['evidence'] == []
        assert preview.report['review']['status'] == 'harmful'


def test_hidden_retrieve_dependency_stays_hidden_on_update_and_is_retrieved_once(sessions):
    missing = {'status': 'needs_information', 'answer': None, 'missing_information': ['note'],
               'author': 'human', 'source': 'fixture'}
    with sessions() as session:
        seed(session)
        value = data()
        value['change'] = {'operation': 'retrieve', 'memory_id': 'm', 'expected_version': 1, 'source': 'fixture'}
        value['cases'][0]['memories'][0]['visible'] = False
        value['cases'][0]['expected_baseline'] = missing
        source = save(session, value)
        capture_regression(session, source.proposal_id, confirmation(expected=missing))
        updated = save(session)
        replay = updated.snapshot['tasks'][1]
        assert replay['baseline']['evidence'] == replay['candidate']['evidence'] == []
        retrieved = save(session, value)
        replay = retrieved.snapshot['tasks'][1]
        assert replay['baseline']['evidence'] == []
        assert len(replay['candidate']['evidence']) == 1


def test_deleted_secondary_regression_dependency_blocks_before_inference(sessions):
    with sessions() as session:
        seed(session)
        seed(session, 'secondary')
        value = data('bad')
        value['cases'][0]['memories'].append({'memory_id': 'secondary', 'version': 1, 'visible': False})
        source = save(session, value)
        capture_regression(session, source.proposal_id, confirmation())
        delete_memory(session, memory_id='secondary', source='removed')
        provider = Provider()
        with pytest.raises(StoredMemoryConflict, match='dependency is unavailable'):
            save(session, provider=provider)
        assert provider.requests == []


def test_reserved_namespace_cannot_be_supplied_or_recaptured(sessions):
    with sessions() as session:
        seed(session)
        provider = Provider()
        with pytest.raises(ValueError, match='namespace is reserved'):
            save(session, data(task_id='regression:forged'), provider)
        assert provider.requests == []
        source = failed(session)
        capture_regression(session, source.proposal_id, confirmation())
        value = data('bad')
        value['cases'][0]['expected_candidate'] = key('No')
        replay = save(session, value)
        generated_id = replay.snapshot['input']['cases'][1]['task_id']
        with pytest.raises(ValueError, match='cannot be captured again'):
            capture_regression(session, replay.proposal_id, confirmation(generated_id))


def test_custom_checker_failures_cannot_be_captured_without_registry(sessions):
    class ClaimCheck:
        def check(self, request, result):
            return ('Unsupported claim.',) if 'confirmed' in request.evidence[0].content else ()

    with sessions() as session:
        seed(session)
        source = create_proposal(
            session, payload=ProposalCreate.model_validate(data()), provider=Provider(),
            checks_by_task={'task': (ClaimCheck(),)},
        )
        assert source.report['reports'][0]['candidate_matches_expected'] is True
        assert source.report['reports'][0]['candidate_checks']['status'] == 'failed'
        with pytest.raises(ValueError, match='Custom-check cases require a reproducible checker registry before capture'):
            capture_regression(session, source.proposal_id, confirmation())
        assert list_regressions(session) == []
        assert len(get_memory_history(session, 'm')) == 1


@pytest.mark.parametrize(('original_subject', 'new_subject'), [(None, 'ORDER-2'), ('ORDER-1', 'ORDER-2'), ('ORDER-1', None)])
def test_reassigned_current_subject_requires_reconfirmation_before_inference(sessions, original_subject, new_subject):
    with sessions() as session:
        add_memory(session, memory_id='m', content='good', memory_type='fact', source='fixture',
                   metadata={'subject': original_subject})
        source = failed(session)
        capture_regression(session, source.proposal_id, confirmation())
        update_memory(session, memory_id='m', content='good', source='new owner',
                      metadata={'subject': new_subject})
        provider = Provider()
        with pytest.raises(StoredMemoryConflict, match='Regression memory subject changed; reconfirmation is required'):
            save(session, data(version=2), provider)
        assert provider.requests == []


@pytest.mark.parametrize(('original_subject', 'new_subject'), [(None, 'ORDER-2'), ('ORDER-1', 'ORDER-2'), ('ORDER-1', None)])
def test_proposed_subject_reassignment_requires_reconfirmation_before_inference(sessions, original_subject, new_subject):
    with sessions() as session:
        add_memory(session, memory_id='m', content='good', memory_type='fact', source='fixture',
                   metadata={'subject': original_subject})
        source = failed(session)
        capture_regression(session, source.proposal_id, confirmation())
        value = data()
        value['change']['metadata'] = {'subject': new_subject}
        provider = Provider()
        with pytest.raises(StoredMemoryConflict, match='Regression memory subject changed; reconfirmation is required'):
            save(session, value, provider)
        assert provider.requests == []
        assert len(get_memory_history(session, 'm')) == 1


def test_unchanged_subject_metadata_remains_testable(sessions):
    with sessions() as session:
        add_memory(session, memory_id='m', content='good', memory_type='fact', source='fixture',
                   metadata={'subject': 'ORDER-1'})
        source = failed(session)
        capture_regression(session, source.proposal_id, confirmation())
        value = data()
        value['change']['metadata'] = {'subject': 'ORDER-1', 'source_available': True}
        provider = Provider()
        preview = save(session, value, provider)
        assert preview.report['review']['status'] == 'ready_for_review'
        assert len(provider.requests) == 6


def test_list_validates_each_saved_lifecycle_once(sessions, monkeypatch):
    from recalltrace.memory import regression_lifecycle

    with sessions() as session:
        seed(session)
        source = failed(session)
        capture_regression(session, source.proposal_id, confirmation())
        original = regression_lifecycle.read_state
        calls = []

        def counted(*args, **kwargs):
            calls.append(args[1].regression_id)
            return original(*args, **kwargs)

        monkeypatch.setattr(regression_lifecycle, "read_state", counted)
        assert len(list_regressions(session)) == 1
        assert len(calls) == 1


def test_dropped_only_matching_index_entry_cannot_silently_skip_regression(sessions):
    with sessions() as session:
        seed(session)
        source = failed(session)
        captured = capture_regression(session, source.proposal_id, confirmation())
        session.delete(session.get(RegressionMemoryRow, (captured.regression_id, 'm')))
        session.commit()
        provider = Provider()
        with pytest.raises(ProposalConflictError, match='dependency index failed its integrity check'):
            save(session, provider=provider)
        assert provider.requests == []


def test_combined_case_budget_fails_before_inference_without_skipping(sessions):
    with sessions() as session:
        seed(session)
        source = failed(session)
        capture_regression(session, source.proposal_id, confirmation())
        value = data()
        value['cases'] = [{**value['cases'][0], 'task_id': f'task-{i}'} for i in range(20)]
        provider = Provider()
        with pytest.raises(ProposalConflictError, match='budget'):
            save(session, value, provider)
        assert provider.requests == []
