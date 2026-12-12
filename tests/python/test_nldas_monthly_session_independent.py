"""Independent lifecycle checks; fictional credentials and HTTP bytes only."""
import hashlib
import http.client
import io
import json
from pathlib import Path
import socket
import sys
import time

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import nldas_monthly_session as m
import inventory_shared_history_acquisition as inventory
from test_audit_nldas_monthly_campaign import native_csv


@pytest.fixture(autouse=True)
def prohibit_real_private_io(monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *a, **k: pytest.fail('Independent session fixture forbids real sockets'))
    import netrc
    monkeypatch.setattr(netrc, 'netrc', lambda *a, **k: pytest.fail('Independent session fixture forbids credential lookup'))


class Clock:
    def __init__(self): self.value = time.monotonic()
    def __call__(self): return self.value


class Fixture:
    def __init__(self, root):
        self.root = root; self.clock = Clock(); self.credentials_calls = 0
        self.publications = []; self.factory_calls = 0; self.connect_calls = 0; self.requests = []
        self.connections = []; self.streams = []; self.gate_contexts = []
        self.source = lambda phase, context: True
        self.resource = lambda phase, context: True
        self.after_credentials = lambda: None
        self.after_connect = lambda: None
        self.status_for = lambda role: 200
        self.token = 'independent-fixture-token'

    def gate(self, phase, context):
        self.gate_contexts.append((phase, context))
        return self.source(phase, context)

    def guard(self, phase, context):
        self.gate_contexts.append((phase, context))
        return self.resource(phase, context)

    def credentials(self):
        self.credentials_calls += 1; self.after_credentials()
        return 'independent-fixture-user', 'independent-fixture-password'

    def publish(self, event, category):
        self.publications.append(category)
        if event['kind'] == 'nldas_monthly_campaign_intent_v1':
            month = inventory.monthly_chunks()[event['index'] // 3][0]
            path = self.root / ('month=' + month) / event['expected']['task_id'] / 'intent.json'
        elif event['kind'] == 'nldas_monthly_campaign_month_v1':
            month = inventory.monthly_chunks()[event['month_index']][0]
            path = self.root / ('month=' + month) / 'manifest.json'
        else:
            path = self.root / 'session.receipt.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = (json.dumps(event, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
        with path.open('xb') as stream: stream.write(raw)
        return dict(identity=dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()), durable=True)

    def factory(self, *a, **k):
        self.factory_calls += 1
        owner = self
        class Connection:
            def __init__(self): self.closed = False; self.raw = None
            def connect(self):
                owner.connect_calls += 1; owner.after_connect()
            def request(self, method, path, body=None, headers=None):
                role = 'earthdata_auth' if method == 'POST' else ('precipitation' if 'Rainf' in path else 'soil')
                owner.requests.append(role)
                if role == 'earthdata_auth':
                    assert headers['Authorization'].startswith('Basic ')
                    raw = json.dumps(dict(access_token=owner.token)).encode()
                else:
                    assert headers['Authorization'] == 'Bearer ' + owner.token
                    raw = native_csv(role)[0]
                status = owner.status_for(role)
                self.raw = b'HTTP/1.1 ' + str(status).encode() + b' Fixture\r\nContent-Length: ' + str(len(raw)).encode() + b'\r\nContent-Type: text/csv\r\n\r\n' + raw
            def getresponse(self):
                class Sock:
                    def makefile(inner, *a, **k):
                        stream = io.BytesIO(self.raw); owner.streams.append(stream); return stream
                    def settimeout(inner, *a, **k): pass
                response = self.response_class(Sock()); response.begin(); return response
            def close(self): self.closed = True
        connection = Connection(); self.connections.append(connection); return connection

    def session(self, **changes):
        options = dict(artifact_root=self.root, selected_months=(0,), fixed_control_bytes=0,
            qualification_gate=self.gate, resource_guard=self.guard, publisher=self.publish,
            credential_loader=self.credentials, connection_factory=self.factory,
            monotonic=self.clock, review_deadline=self.clock.value + 600, closeout_deadline=self.clock.value + 630)
        options.update(changes)
        return m.Session(**options)


def status(session):
    return session.report()['status']


def persisted(root):
    return b''.join(path.read_bytes() for path in root.rglob('*') if path.is_file())


def test_held_source_callback_stops_before_credentials_files_and_factory(tmp_path):
    fixture = Fixture(tmp_path); fixture.source = lambda *a: False
    session = fixture.session(); session.step()
    assert status(session) == 'HOLD'
    assert fixture.credentials_calls == fixture.factory_calls == 0 and not fixture.publications
    assert not list(tmp_path.iterdir())


def test_expired_initial_deadline_has_no_private_or_public_side_effect(tmp_path):
    fixture = Fixture(tmp_path)
    session = fixture.session(review_deadline=fixture.clock.value - 1, closeout_deadline=fixture.clock.value + 30)
    session.step()
    assert status(session) == 'HOLD'
    assert fixture.credentials_calls == fixture.factory_calls == 0 and not fixture.publications
    assert not list(tmp_path.iterdir())


def test_slow_credentials_cannot_create_a_late_connection(tmp_path):
    fixture = Fixture(tmp_path)
    fixture.after_credentials = lambda: setattr(fixture.clock, 'value', fixture.clock.value + 601)
    session = fixture.session(); session.step()
    assert status(session) == 'HOLD' and fixture.credentials_calls == 1
    assert fixture.factory_calls == 0 and not fixture.requests
    assert session.report()['private_state_present'] is False


def test_gate_changes_during_connect_prevent_the_http_request_and_close_owner(tmp_path):
    fixture = Fixture(tmp_path)
    fixture.after_connect = lambda: setattr(fixture, 'source', lambda *a: False)
    session = fixture.session(); session.step()
    assert status(session) == 'HOLD'
    assert fixture.factory_calls == fixture.connect_calls == 1 and not fixture.requests
    assert all(connection.closed for connection in fixture.connections)


def test_expiration_inside_factory_still_closes_unreturned_connection(tmp_path):
    fixture = Fixture(tmp_path)
    original = fixture.factory
    def slow_factory(*args, **kwargs):
        connection = original(*args, **kwargs)
        fixture.clock.value += 601
        return connection
    fixture.factory = slow_factory
    session = fixture.session(); session.step()
    assert status(session) == 'HOLD' and fixture.factory_calls == 1
    assert fixture.connect_calls == 0 and not fixture.requests
    assert all(connection.closed for connection in fixture.connections)
    assert session.report()['private_state_present'] is False


def test_fresh_derivation_gate_refusal_preserves_captured_response_and_costs(tmp_path):
    fixture = Fixture(tmp_path)
    fixture.source = lambda phase, context: phase != 'BEFORE_DERIVATION'
    session = fixture.session(); session.step(); session.step()
    assert status(session) == 'HOLD' and fixture.requests == ['earthdata_auth', 'precipitation']
    bodies = list(tmp_path.glob('month=1993-01/precipitation/*.gz'))
    assert len(bodies) == 1
    text = persisted(tmp_path)
    assert b'PASS_PUBLIC_CAPTURE' not in text
    assert b'"request_settled"' in text
    assert all(connection.closed for connection in fixture.connections)
    assert all(stream.closed for stream in fixture.streams)


def test_soil_401_stops_without_authentication_refresh_or_repeated_rain(tmp_path):
    fixture = Fixture(tmp_path); fixture.status_for = lambda role: 401 if role == 'soil' else 200
    session = fixture.session(); session.step(); session.step()
    rain = next(tmp_path.glob('month=1993-01/precipitation/*.gz')); before = rain.read_bytes()
    session.step()
    assert status(session) == 'HOLD' and fixture.requests == ['earthdata_auth', 'precipitation', 'soil']
    assert rain.read_bytes() == before and fixture.credentials_calls == 1
    assert session.report()['private_state_present'] is False
    try: session.step()
    except ValueError: pass
    assert fixture.requests == ['earthdata_auth', 'precipitation', 'soil']


def test_positive_injected_gates_are_not_authority_and_exports_remain_private_free(tmp_path):
    fixture = Fixture(tmp_path); session = fixture.session(); session.run()
    report = session.report(); raw = persisted(tmp_path) + json.dumps(report, sort_keys=True).encode()
    assert fixture.requests == ['earthdata_auth', 'precipitation', 'soil']
    assert all(connection.closed for connection in fixture.connections)
    assert all(stream.closed for stream in fixture.streams)
    assert all(secret not in raw for secret in (b'independent-fixture-user', b'independent-fixture-password',
        fixture.token.encode(), b'Bearer ', b'Basic '))
    # Callback truth exercises control flow. It must not become a positive
    # scientific decision, network grant or live-production claim.
    assert report['source_adopted'] is False and report['acquisition_authorized'] is False
    assert report['fitting_authorized'] is False and report['model_fits_started'] == 0
    assert report['production_executor_ready'] is False
    assert report['private_state_present'] is False
    contexts = json.dumps(fixture.gate_contexts, sort_keys=True).encode()
    assert b'independent-fixture-password' not in contexts and fixture.token.encode() not in contexts


def test_closeout_can_publish_after_review_without_more_source_or_http_work(tmp_path):
    fixture = Fixture(tmp_path); session = fixture.session()
    for _ in range(3): session.step()
    calls = len(fixture.requests)
    fixture.clock.value += 601
    fixture.source = lambda *a: pytest.fail('Closeout must not request new source eligibility')
    result = session.close()
    assert result['receipt_identity'] is not None and result['closed']
    assert len(fixture.requests) == calls and fixture.publications[-1] == 'fixed_control'
    assert result['source_adopted'] is False


def test_closeout_hard_deadline_blocks_publication_but_clears_private_state(tmp_path):
    fixture = Fixture(tmp_path); session = fixture.session()
    for _ in range(3): session.step()
    before = list(fixture.publications)
    fixture.clock.value += 631
    result = session.close()
    assert result['status'] == 'HOLD' and result['receipt_identity'] is None
    assert fixture.publications == before and result['private_state_present'] is False
    assert fixture.requests == ['earthdata_auth', 'precipitation', 'soil']


def test_mutating_gate_context_cannot_rewrite_month_selection_or_later_gate_context(tmp_path):
    fixture = Fixture(tmp_path)
    def mutate(phase, context):
        assert context['selected_month_indices'] == [0]
        context['selected_month_indices'][:] = [332]
        return True
    fixture.source = mutate
    fixture.resource = lambda phase, context: context['selected_month_indices'] == [0]
    session = fixture.session(); result = session.run()
    assert result['status'] == 'OFFLINE_SELECTED_SCOPE_COMPLETE'
    assert result['selected_month_indices'] == [0]
    assert fixture.requests == ['earthdata_auth', 'precipitation', 'soil']
