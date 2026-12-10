"""Workspace/admin boundaries for audited regression transitions."""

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


def headers(role):
    return {'Authorization': f'Bearer {role}-key'}


def key():
    return {'status': 'answered', 'answer': 'Yes', 'author': 'human', 'source': 'fixture'}


class Provider:
    def __init__(self):
        self.calls = 0

    def evaluate(self, request):
        self.calls += 1
        item = request.evidence[0]
        return TaskResult(request.task_id, TaskStatus.ANSWERED,
                          'Yes' if 'good' in item.content else 'No', 'Read note.',
                          (item.evidence_id,), (), 'fixture')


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
            value = {'author': 'writer', 'change': {'operation': 'update', 'memory_id': 'm',
                     'expected_version': 1, 'content': 'bad', 'source': 'fixture'},
                     'cases': [{'task_id': 'task', 'question': 'Is it good?',
                                'memories': [{'memory_id': 'm', 'version': 1}],
                                'expected_baseline': key(), 'expected_candidate': key()}]}
            proposal = connection.post('/memory-proposals', json=value, headers=headers('write'))
            assert proposal.status_code == 201, proposal.text
            captured = connection.post(f"/memory-proposals/{proposal.json()['proposal_id']}/regressions",
                json={'task_id': 'task', 'name': 'Preserve', 'reviewer': 'human', 'reason': 'Reviewed.',
                      'confirmed': True, 'expected': key()}, headers=headers('admin'))
            assert captured.status_code == 201, captured.text
            yield connection, provider, captured.json()['regression_id']
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
        rate_limiter.reset()
        auth_failure_limiter().reset()


def transition(detail, reconfirm=False):
    value = {'expected_revision': detail['test']['revision'],
             'expected_case_hash': detail['test']['case_hash'], 'reviewer': 'human',
             'reason': 'Reviewed current evidence.', 'confirmed': True}
    if reconfirm:
        value.update(expected=key(), expected_dependencies_hash=detail['dependencies_hash'])
    return value


def test_detail_and_mutations_enforce_workspace_admin_boundary(client):
    connection, provider, regression_id = client
    url = f'/regression-tests/{regression_id}'
    assert connection.get(url).status_code == 401
    assert connection.get(url, headers=headers('scoped')).status_code == 403
    for role in ['read', 'write', 'admin']:
        response = connection.get(url, headers=headers(role))
        assert response.status_code == 200, response.text
    detail = response.json()
    calls = provider.calls
    for action in ['retire', 'reconfirm']:
        for role in ['read', 'write', 'scoped']:
            assert connection.post(f'{url}/{action}', json=transition(detail, action == 'reconfirm'),
                                   headers=headers(role)).status_code == 403
    response = connection.post(f'{url}/retire', json=transition(detail), headers=headers('admin'))
    assert response.status_code == 200, response.text
    retired = response.json()
    assert retired['test']['status'] == 'retired'
    assert 'real-admin' in json.dumps(retired['history'])
    assert connection.get('/regression-tests', params={'status': 'active'}, headers=headers('read')).json() == []
    assert connection.get('/regression-tests', params={'status': 'retired'}, headers=headers('read')).json()[0]['regression_id'] == regression_id
    stale = connection.post(f'{url}/reconfirm', json=transition(detail, True), headers=headers('admin'))
    assert stale.status_code == 409
    response = connection.post(f'{url}/reconfirm', json=transition(retired, True), headers=headers('admin'))
    assert response.status_code == 200, response.text
    assert response.json()['test']['revision'] == 3
    assert len(response.json()['history']) == 3
    assert provider.calls == calls
    assert connection.get('/memories/m', headers=headers('admin')).json()['version'] == 1


@pytest.mark.parametrize('action', ['retire', 'reconfirm'])
@pytest.mark.parametrize('invalid', ['missing_confirmed', 'false_confirmed', 'extra_principal'])
def test_lifecycle_requires_confirmation_and_server_principal(client, action, invalid):
    connection, _, regression_id = client
    url = f'/regression-tests/{regression_id}'
    detail = connection.get(url, headers=headers('read')).json()
    value = transition(detail, action == 'reconfirm')
    if invalid == 'missing_confirmed':
        value.pop('confirmed')
    elif invalid == 'false_confirmed':
        value['confirmed'] = False
    else:
        value['confirmed_principal'] = 'forged-admin'
    assert connection.post(f'{url}/{action}', json=value, headers=headers('admin')).status_code == 422
    assert connection.get(url, headers=headers('read')).json()['test']['revision'] == 1


def test_unknown_regression_and_list_filter_validation(client):
    connection, _, _ = client
    assert connection.get('/regression-tests/absent', headers=headers('read')).status_code == 404
    assert connection.get('/regression-tests', params={'status': 'unknown'}, headers=headers('read')).status_code == 422
