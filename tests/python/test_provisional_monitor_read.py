"""A monitor can observe an exclusive-created file before its writer finishes."""
import json
from pathlib import Path
import sys
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
import monitor_provisional_history_r02 as monitor


def test_short_publication_window_is_read_without_provider_work():
    values=iter(['', '{', '{"status":"complete"}']);sleeps=[]
    result=monitor.read_stable('/public/record',reader=lambda p:json.loads(next(values)),pause=sleeps.append)
    assert result==dict(status='complete') and sleeps==[.02,.02]


def test_torn_record_remains_a_finite_failure():
    calls=[];sleeps=[]
    def reader(path):calls.append(path);return json.loads('')
    with pytest.raises(json.JSONDecodeError):
        monitor.read_stable('/public/record',reader=reader,pause=sleeps.append)
    assert len(calls)==6 and len(sleeps)==5


def test_other_failures_are_not_relabelled_as_a_publication_race():
    def reader(path):raise PermissionError('fixture')
    with pytest.raises(PermissionError):
        monitor.read_stable('/public/record',reader=reader,pause=lambda _:pytest.fail('unexpected delay'))
