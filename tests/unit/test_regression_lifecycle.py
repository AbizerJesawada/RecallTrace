"""Lifecycle transitions preserve audited cases and invalidate stale proposal runs."""

import json

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from recalltrace.database import Base
from recalltrace.decision.stored_memory import StoredMemoryConflict, canonical_json, digest
from recalltrace.decision.task_models import TaskResult, TaskStatus
from recalltrace.memory.proposal_schemas import ProposalCreate, ProposalDecision
from recalltrace.memory.proposal_tables import (
    MemoryProposalRow, MemoryProposalAuditRow, RegressionTestRow, RegressionLifecycleRow,
)
from recalltrace.memory.proposals import ProposalConflictError, approve_proposal, create_proposal
from recalltrace.memory.regression_lifecycle import (
    get_regression_detail, retire_regression, reconfirm_regression,
)
from recalltrace.memory.regression_schemas import RegressionCapture, RegressionRetire, RegressionReconfirm
from recalltrace.memory.regressions import capture_regression, list_regressions
from recalltrace.memory.store import add_memory, update_memory, delete_memory, get_memory_history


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
        return TaskResult(request.task_id, TaskStatus.ANSWERED,
                          'Yes' if notes and 'good' in notes[0].content else 'No',
                          'Read note.', tuple(item.evidence_id for item in notes), (), 'fixture')


def key(answer='Yes'):
    return {'status': 'answered', 'answer': answer, 'author': 'human', 'source': 'verified fixture'}


def data(content='good', version=1, task_id='task'):
    return {'author': 'writer', 'change': {'operation': 'update', 'memory_id': 'm',
            'expected_version': version, 'content': content, 'source': 'fixture'},
            'cases': [{'task_id': task_id, 'question': 'Is it good?',
                       'memories': [{'memory_id': 'm', 'version': version}],
                       'expected_baseline': key(), 'expected_candidate': key()}]}


def save(session, value=None, provider=None):
    return create_proposal(session, payload=ProposalCreate.model_validate(value or data()),
                           provider=provider or Provider())


def capture(session, *, subject=None, secondary=False):
    add_memory(session, memory_id='m', content='good', memory_type='fact', source='fixture',
               metadata={'subject': subject})
    value = data('bad')
    value['cases'][0]['memories'][0].update(subject=subject, evidence_id='primary-note')
    value['cases'][0]['facts'] = [{'evidence_id': 'fixed-context', 'content': 'Reviewed context', 'kind': 'context'}]
    if secondary:
        add_memory(session, memory_id='secondary', content='good secondary', memory_type='fact', source='fixture')
        value['cases'][0]['memories'].append({'memory_id': 'secondary', 'version': 1,
                                            'visible': False, 'evidence_id': 'hidden-note'})
    source = save(session, value)
    result = capture_regression(session, source.proposal_id, RegressionCapture.model_validate({
        'task_id': 'task', 'name': 'Preserve answer', 'reviewer': 'human',
        'reason': 'Checked the correct answer.', 'confirmed': True, 'expected': key(),
    }), principal='capture-admin')
    return result.regression_id


def payload(detail, *, reconfirm=False, expected=None):
    value = {'expected_revision': detail.test.revision, 'expected_case_hash': detail.test.case_hash,
             'reviewer': 'human', 'reason': 'Reviewed current evidence.', 'confirmed': True}
    if reconfirm:
        value.update(expected=expected or key(), expected_dependencies_hash=detail.dependencies_hash)
        return RegressionReconfirm.model_validate(value)
    return RegressionRetire.model_validate(value)


@pytest.fixture
def sessions(tmp_path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'lifecycle.db').as_posix()}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    yield factory
    engine.dispose()


def test_retire_reconfirm_preserves_root_and_audit_without_model_or_memory_writes(sessions):
    with sessions() as session:
        regression_id = capture(session)
        root = session.get(RegressionTestRow, regression_id)
        frozen = (root.document_json, root.case_hash)
        initial = get_regression_detail(session, regression_id)
        assert initial.test.status == 'active' and initial.test.revision == 1
        retired = retire_regression(session, regression_id, payload(initial), principal='retiring-admin')
        assert retired.test.status == 'retired' and retired.test.revision == 2
        assert retired.test.lifecycle_hash != initial.test.lifecycle_hash
        with pytest.raises(ProposalConflictError):
            retire_regression(session, regression_id, payload(retired))
        restored = reconfirm_regression(session, regression_id, payload(retired, reconfirm=True), principal='confirming-admin')
        assert restored.test.status == 'active' and restored.test.revision == 3
        assert restored.test.lifecycle_hash != initial.test.lifecycle_hash
        assert restored.test.case.expected_baseline == restored.test.case.expected_candidate
        events = [item.model_dump(mode='json') for item in restored.history]
        assert [item['revision'] for item in events] == [1, 2, 3]
        assert [item['action'] for item in events] == ['captured', 'retired', 'reconfirmed']
        assert 'retiring-admin' in str(events) and 'confirming-admin' in str(events)
        assert (root.document_json, root.case_hash) == frozen
        assert len(get_memory_history(session, 'm')) == 1
    with sessions() as session:
        assert get_regression_detail(session, regression_id).test.revision == 3


@pytest.mark.parametrize('field', ['expected_revision', 'expected_case_hash'])
def test_stale_cas_does_not_append_event(sessions, field):
    with sessions() as session:
        regression_id = capture(session)
        detail = get_regression_detail(session, regression_id)
        value = payload(detail).model_dump(mode='json')
        value[field] = 99 if field == 'expected_revision' else '0' * 64
        with pytest.raises(ProposalConflictError):
            retire_regression(session, regression_id, RegressionRetire.model_validate(value))
        assert len(get_regression_detail(session, regression_id).history) == 1


@pytest.mark.parametrize('transition', ['retire', 'reconfirm', 'aba', 'capture_retire'])
@pytest.mark.parametrize('during_inference', [False, True])
def test_relevant_lifecycle_changes_invalidate_save_and_approve(sessions, transition, during_inference):
    with sessions() as session:
        regression_id = capture(session)
        if transition == 'capture_retire':
            # A new root is captured and retired while the active suite stays unchanged.
            source = save(session, data('bad', task_id='second'))
        def mutate():
            with sessions() as another:
                target = regression_id
                if transition == 'capture_retire':
                    target = capture_regression(another, source.proposal_id, RegressionCapture.model_validate({
                        'task_id': 'second', 'name': 'Second', 'reviewer': 'human',
                        'reason': 'Reviewed.', 'confirmed': True, 'expected': key(),
                    })).regression_id
                detail = get_regression_detail(another, target)
                if transition in {'retire', 'aba', 'capture_retire'}:
                    detail = retire_regression(another, target, payload(detail))
                if transition in {'reconfirm', 'aba'}:
                    reconfirm_regression(another, target, payload(detail, reconfirm=True))
        if during_inference:
            before = len(session.scalars(select(MemoryProposalRow)).all())
            with pytest.raises(ProposalConflictError):
                save(session, provider=Provider(mutate))
            assert len(session.scalars(select(MemoryProposalRow)).all()) == before
        else:
            preview = save(session)
            mutate()
            with pytest.raises(ProposalConflictError):
                approve_proposal(session, preview.proposal_id, ProposalDecision(reviewer='human', reason='Reviewed.'))
        assert len(get_memory_history(session, 'm')) == 1


def test_retired_cases_are_guarded_but_do_not_consume_inference_budget(sessions):
    with sessions() as session:
        regression_id = capture(session)
        detail = get_regression_detail(session, regression_id)
        retire_regression(session, regression_id, payload(detail))
        value = data()
        value['cases'] = [{**value['cases'][0], 'task_id': f'case-{i}'} for i in range(20)]
        provider = Provider()
        preview = save(session, value, provider)
        assert len(provider.requests) == 60
        assert preview.snapshot['regressions'] == []
        assert preview.snapshot['regression_registry']
        assert list_regressions(session, status='active') == []
        assert list_regressions(session, status='retired')[0].regression_id == regression_id


@pytest.mark.parametrize(('old_subject', 'new_subject'), [(None, 'B'), ('A', 'B'), ('A', None)])
def test_reconfirm_rebinds_subjects_versions_and_preserves_context(sessions, old_subject, new_subject):
    with sessions() as session:
        regression_id = capture(session, subject=old_subject, secondary=True)
        initial = get_regression_detail(session, regression_id)
        update_memory(session, memory_id='m', content='bad current', source='changed', metadata={'subject': new_subject})
        current = get_regression_detail(session, regression_id)
        restored = reconfirm_regression(session, regression_id, payload(current, reconfirm=True, expected=key('No')))
        before, after = initial.test.case, restored.test.case
        assert before.question == after.question and before.facts == after.facts
        assert [(r.memory_id, r.evidence_id, r.visible) for r in before.memories] == [
            (r.memory_id, r.evidence_id, r.visible) for r in after.memories]
        assert after.memories[0].version == 2 and after.memories[0].subject == new_subject
        assert restored.test.memory_subjects['m'] == new_subject
        assert after.expected_baseline == after.expected_candidate
        assert after.expected_candidate.answer == 'No'
        preview = save(session, data('bad candidate', version=2))
        replay = preview.snapshot['input']['cases'][-1]
        assert replay['expected_candidate']['answer'] == 'No'
        evidence = preview.snapshot['tasks'][-1]['baseline']['evidence']
        assert next(item for item in evidence if item['evidence_id'] == 'primary-note')['subject'] == new_subject


def test_hidden_dependency_changes_invalidate_reconfirmation_hash(sessions):
    with sessions() as session:
        regression_id = capture(session, secondary=True)
        stale = get_regression_detail(session, regression_id)
        update_memory(session, memory_id='secondary', content='changed hidden evidence', source='new')
        fresh = get_regression_detail(session, regression_id)
        assert stale.dependencies_hash != fresh.dependencies_hash
        with pytest.raises((ProposalConflictError, StoredMemoryConflict)):
            reconfirm_regression(session, regression_id, payload(stale, reconfirm=True))
        assert len(get_regression_detail(session, regression_id).history) == 1
        assert reconfirm_regression(session, regression_id, payload(fresh, reconfirm=True)).test.revision == 2


def test_missing_dependency_prevents_reconfirmation_but_allows_retirement(sessions):
    with sessions() as session:
        regression_id = capture(session, secondary=True)
        delete_memory(session, memory_id='secondary', source='removed')
        detail = get_regression_detail(session, regression_id)
        with pytest.raises((ProposalConflictError, StoredMemoryConflict)):
            reconfirm_regression(session, regression_id, payload(detail, reconfirm=True))
        retired = retire_regression(session, regression_id, payload(detail))
        assert retired.test.status == 'retired'
        assert len(retired.history) == 2


def test_history_cap_rejects_without_pruning_or_modifying_root(sessions):
    from recalltrace.memory.regression_lifecycle import MAX_LIFECYCLE_EVENTS

    with sessions() as session:
        regression_id = capture(session)
        detail = get_regression_detail(session, regression_id)
        root_hash = detail.test.case_hash
        for _ in range(MAX_LIFECYCLE_EVENTS):
            detail = reconfirm_regression(session, regression_id, payload(detail, reconfirm=True))
        assert len(detail.history) == MAX_LIFECYCLE_EVENTS + 1
        heads = [item.lifecycle_hash for item in detail.history]
        for operation, request in [(reconfirm_regression, payload(detail, reconfirm=True)),
                                   (retire_regression, payload(detail))]:
            with pytest.raises(ProposalConflictError, match='history'):
                operation(session, regression_id, request)
        final = get_regression_detail(session, regression_id)
        assert [item.lifecycle_hash for item in final.history] == heads
        assert session.get(RegressionTestRow, regression_id).case_hash == root_hash


@pytest.mark.parametrize('mutation', [
    'hash', 'parent', 'root', 'gap', 'question', 'facts', 'alias', 'visibility',
    'key', 'lineage', 'snapshot_subject', 'snapshot_hash',
])
def test_lifecycle_integrity_rejects_even_rehashed_semantic_changes(sessions, mutation):
    with sessions() as session:
        regression_id = capture(session, secondary=True)
        detail = get_regression_detail(session, regression_id)
        reconfirm_regression(session, regression_id, payload(detail, reconfirm=True))
        stored = session.get(RegressionLifecycleRow, (regression_id, 2))
        event = json.loads(stored.event_json)
        if mutation == 'hash':
            stored.event_hash = '0' * 64
        else:
            if mutation == 'parent':
                event['previous_hash'] = '0' * 64
            elif mutation == 'root':
                event['regression_id'] = 'another-root'
            elif mutation == 'gap':
                stored.revision = event['revision'] = 3
            elif mutation == 'question':
                event['document']['case']['question'] = 'Forged question?'
            elif mutation == 'facts':
                event['document']['case']['facts'][0]['content'] = 'Forged context'
            elif mutation == 'alias':
                event['document']['case']['memories'][0]['evidence_id'] = 'forged-alias'
            elif mutation == 'visibility':
                event['document']['case']['memories'][1]['visible'] = True
            elif mutation == 'key':
                event['document']['case']['expected_candidate']['answer'] = 'different'
            elif mutation == 'lineage':
                event['document']['source_task_id'] = 'forged-task'
            elif mutation == 'snapshot_subject':
                event['dependency_snapshots']['m']['metadata'] = {'subject': 'forged-subject'}
                event['dependencies_hash'] = digest(canonical_json(event['dependency_snapshots']))
            elif mutation == 'snapshot_hash':
                event['dependency_snapshots']['m']['content'] = 'Changed reviewed evidence'
            event['case_hash'] = digest(canonical_json(event['document']))
            stored.event_json = canonical_json(event)
            stored.event_hash = digest(stored.event_json)
        session.commit()
        for read in [lambda: get_regression_detail(session, regression_id),
                     lambda: list_regressions(session),
                     lambda: save(session)]:
            with pytest.raises(ProposalConflictError, match='integrity'):
                read()
            session.rollback()


@pytest.mark.parametrize('mutation', [
    'sole_retirement', 'last_reconfirmation', 'missing_audit', 'audit_actor', 'audit_head',
])
def test_lifecycle_suffix_loss_or_audit_corruption_cannot_restore_an_older_state(sessions, mutation):
    with sessions() as session:
        regression_id = capture(session)
        detail = get_regression_detail(session, regression_id)
        retired = retire_regression(session, regression_id, payload(detail))
        if mutation == 'last_reconfirmation':
            reconfirm_regression(session, regression_id, payload(retired, reconfirm=True))
            session.delete(session.get(RegressionLifecycleRow, (regression_id, 3)))
        elif mutation == 'sole_retirement':
            session.delete(session.get(RegressionLifecycleRow, (regression_id, 2)))
        else:
            audit = session.scalar(select(MemoryProposalAuditRow).where(
                MemoryProposalAuditRow.action == 'regression_retired',
            ))
            if mutation == 'missing_audit':
                session.delete(audit)
            elif mutation == 'audit_actor':
                audit.actor = 'forged-reviewer'
            else:
                changes = json.loads(audit.version_changes_json)
                changes['lifecycle_hash'] = '0' * 64
                audit.version_changes_json = canonical_json(changes)
        session.commit()
        for read in [lambda: get_regression_detail(session, regression_id),
                     lambda: list_regressions(session), lambda: save(session)]:
            with pytest.raises(ProposalConflictError, match='integrity'):
                read()
            session.rollback()
        assert len(get_memory_history(session, 'm')) == 1


@pytest.mark.parametrize('mutation', ['missing_confirmed', 'false_confirmed', 'wrong_author', 'missing_expected'])
def test_reconfirmation_requires_explicit_human_key(mutation):
    value = {'expected_revision': 1, 'expected_case_hash': 'a' * 64,
             'expected_dependencies_hash': 'b' * 64, 'reviewer': 'human',
             'reason': 'Reviewed.', 'confirmed': True, 'expected': key()}
    if mutation == 'missing_confirmed':
        value.pop('confirmed')
    elif mutation == 'false_confirmed':
        value['confirmed'] = False
    elif mutation == 'wrong_author':
        value['expected']['author'] = 'someone-else'
    else:
        value.pop('expected')
    with pytest.raises(ValueError):
        RegressionReconfirm.model_validate(value)
