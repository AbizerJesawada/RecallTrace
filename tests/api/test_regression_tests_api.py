import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from recalltrace.api.decision import get_task_provider
from recalltrace.database import Base, get_database_session
from recalltrace.decision.task_models import TaskResult, TaskStatus
from recalltrace.main import app, rate_limiter
from recalltrace.memory.store import add_memory
from recalltrace.reliability.security import auth_failure_limiter


class Provider:
    def __init__(self):
        self.calls = 0

    def evaluate(self, request):
        self.calls += 1
        item = request.evidence[0]
        return TaskResult(request.task_id, TaskStatus.ANSWERED,
                          'Yes' if 'good' in item.content else 'No', 'Read note.',
                          (item.evidence_id,), (), 'fixture')


def headers(role):
    return {'Authorization': f'Bearer {role}-key'}


def proposal():
    key = {'status': 'answered', 'answer': 'Yes', 'author': 'human', 'source': 'fixture'}
    return {'author': 'writer', 'change': {'operation': 'update', 'memory_id': 'm',
            'expected_version': 1, 'content': 'bad', 'source': 'fixture'},
            'cases': [{'task_id': 'task', 'question': 'Is it good?',
                       'memories': [{'memory_id': 'm', 'version': 1}],
                       'expected_baseline': key, 'expected_candidate': key}]}


def confirmation():
    return {'task_id': 'task', 'name': 'Preserve answer', 'reviewer': 'human',
            'reason': 'Checked the correct answer.', 'confirmed': True,
            'expected': {'status': 'answered', 'answer': 'Yes', 'author': 'human', 'source': 'fixture'}}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv('RECALLTRACE_API_KEYS', json.dumps({
        'admin-key': {'principal': 'real-admin', 'actions': ['admin']},
        'write-key': {'principal': 'writer', 'actions': ['write']},
        'read-key': {'principal': 'reader', 'actions': ['read']},
        'scoped-key': {'principal': 'scoped-admin', 'actions': ['admin'], 'subjects': ['*']},
    }))
    monkeypatch.delenv('RECALLTRACE_API_KEY', raising=False)
    monkeypatch.setenv('RECALLTRACE_RATE_LIMIT', '0')
    rate_limiter.reset()
    auth_failure_limiter().reset()
    engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    sessions = sessionmaker(engine, expire_on_commit=False)
    with sessions() as session:
        add_memory(session, memory_id='m', content='good', memory_type='fact', source='fixture')
    def database():
        with sessions() as session:
            yield session
    provider = Provider()
    app.dependency_overrides[get_database_session] = database
    app.dependency_overrides[get_task_provider] = lambda: provider
    try:
        with TestClient(app) as connection:
            yield connection, provider
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
        rate_limiter.reset()
        auth_failure_limiter().reset()


def source(client):
    connection, _ = client
    response = connection.post('/memory-proposals', json=proposal(), headers=headers('write'))
    assert response.status_code == 201, response.text
    return response.json()['proposal_id']


def test_capture_admin_only_list_readable_persistent_and_no_inference(client):
    connection, provider = client
    proposal_id = source(client)
    url = f'/memory-proposals/{proposal_id}/regressions'
    for role in ['read', 'write', 'scoped']:
        assert connection.post(url, json=confirmation(), headers=headers(role)).status_code == 403
    calls = provider.calls
    response = connection.post(url, json=confirmation(), headers=headers('admin'))
    assert response.status_code == 201, response.text
    saved = response.json()
    assert saved['confirmed_principal'] == 'real-admin'
    assert saved['reviewer'] == 'human'
    assert provider.calls == calls
    for role in ['read', 'write', 'admin']:
        result = connection.get('/regression-tests', headers=headers(role))
        assert result.status_code == 200
        assert result.json()[0]['regression_id'] == saved['regression_id']
    assert connection.post(url, json=confirmation(), headers=headers('admin')).status_code == 409
    assert connection.get('/memories/m', headers=headers('admin')).json()['version'] == 1
    assert connection.get('/regression-tests', params={'memory_id': 'absent'}, headers=headers('read')).json() == []
    assert connection.get('/regression-tests', params={'offset': 1}, headers=headers('read')).json() == []


@pytest.mark.parametrize('invalid', ['missing_confirmed', 'false_confirmed', 'missing_expected', 'wrong_author'])
def test_capture_requires_confirmation_and_private_human_key(client, invalid):
    connection, _ = client
    proposal_id = source(client)
    value = confirmation()
    if invalid == 'missing_confirmed':
        value.pop('confirmed')
    elif invalid == 'false_confirmed':
        value['confirmed'] = False
    elif invalid == 'missing_expected':
        value.pop('expected')
    else:
        value['expected']['author'] = 'someone-else'
    assert connection.post(f'/memory-proposals/{proposal_id}/regressions', json=value,
                           headers=headers('admin')).status_code == 422
    assert connection.get('/regression-tests', headers=headers('read')).json() == []


@pytest.mark.parametrize('params', [{'limit': 0}, {'limit': 101}, {'offset': -1}, {'memory_id': ''}])
def test_regression_list_paging_bounds(client, params):
    connection, _ = client
    assert connection.get('/regression-tests', params=params, headers=headers('read')).status_code == 422


def test_subject_scoped_admin_cannot_access_proposal_or_regression_documents(client):
    connection, _ = client
    proposal_id = source(client)
    for url in ['/regression-tests', '/memory-proposals', f'/memory-proposals/{proposal_id}']:
        assert connection.get(url, headers=headers('scoped')).status_code == 403
    assert connection.post('/memory-proposals', json=proposal(), headers=headers('scoped')).status_code == 403
    decision = {'reviewer': 'human', 'reason': 'Reviewed.'}
    for action in ['approve', 'reject', 'rollback', 'advisory']:
        assert connection.post(f'/memory-proposals/{proposal_id}/{action}', json=decision,
                               headers=headers('scoped')).status_code == 403


def test_agent_proposals_cannot_bypass_workspace_review_boundary(client, monkeypatch):
    connection, _ = client
    calls = []
    def fake_agent(*args):
        calls.append(args)
        return {'trace': [], 'error': None}
    monkeypatch.setattr('recalltrace.api.agent.run_memory_agent', fake_agent)
    payload = {'question': 'Is it good?', 'subject': 'ORDER-1', 'session_id': 's',
               'as_of': '2026-12-06', 'proposal_cases': proposal()['cases']}
    assert connection.post('/agent/run', json=payload, headers=headers('scoped')).status_code == 403
    assert calls == []
    assert connection.post('/agent/run', json=payload, headers=headers('write')).status_code == 200
    payload['proposal_cases'] = []
    assert connection.post('/agent/run', json=payload, headers=headers('scoped')).status_code == 200
    assert len(calls) == 2


def test_auth_and_preview_permissions(client):
    connection, _ = client
    assert connection.get('/regression-tests').status_code == 401
    assert connection.post('/memory-proposals', json=proposal(), headers=headers('read')).status_code == 403
    assert connection.post('/memory-proposals/absent/regressions', json=confirmation(),
                           headers=headers('admin')).status_code == 404
