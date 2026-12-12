#!/usr/bin/env python3
"""Offline-qualified single-attempt journal and frozen NLDAS transport adapter.

There is no network/credential default, CLI, history coordinator or acquisition
authority. The caller must inject its test connection factory. Scientific
responses, response headers and authentication payloads remain memory-only here.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
import json
import math
import os
from pathlib import Path
import re
import stat
import time
import types
from urllib.parse import parse_qs, urlparse

import qualify_nldas_giovanni_pilot as frozen

MAX_BYTES, MAX_EVENT_BYTES, MAX_EVENTS = 8192, 1024, 64
EXPECTED_KEYS = {'attempt_id','task_id','method','url','body_reservation','header_reservation','private_response'}


def require(ok, reason):
    if not ok: raise ValueError(reason)


def integer(value):
    require(type(value) is int and value >= 0, 'Typed nonnegative count required')
    return value


def expected_request(value):
    """Only the existing public prefix-month route or exact private auth URL."""
    require(type(value) is dict and set(value) == EXPECTED_KEYS, 'Exact request contract required')
    require(type(value['attempt_id']) is str and re.fullmatch(r'[A-Za-z0-9_.:-]{1,64}',value['attempt_id']),
        'Bounded nonprivate attempt identity required')
    require(value['task_id'] in ('earthdata_auth','precipitation','soil')
        and type(value['private_response']) is bool, 'Known role and privacy flag required')
    require(type(value['url']) is str and 0<len(value['url'])<=1024 and value['url'].isascii()
        and all(32<ord(c)<127 for c in value['url']), 'Bounded public URL without whitespace/control characters required')
    require(integer(value['header_reservation']) == 16384, 'Inherited header ceiling required')
    if value['task_id'] == 'earthdata_auth':
        require(value['method'] == 'POST' and value['url'] == frozen.AUTH_URL
            and value['private_response'] is True and integer(value['body_reservation']) == 16384,
            'Exact authentication endpoint and ceiling required')
    else:
        require(value['method'] == 'GET' and value['private_response'] is False
            and integer(value['body_reservation']) == 65536 and type(value['url']) is str,
            'Exact scientific method/privacy/ceiling required')
        url=urlparse(value['url']); query=parse_qs(url.query,strict_parsing=True,keep_blank_values=True)
        require(url.scheme == 'https' and url.netloc == 'api.giovanni.earthdata.nasa.gov'
            and url.path == '/timeseries' and not url.params and not url.fragment and set(query) == {'data','location','time'}
            and all(len(v) == 1 for v in query.values()) and query['location'] == ['[37.0625,-122.0625]'],
            'Fixed public point/time-series route required')
        role=value['task_id']; product='NLDAS_FORA0125_H_2_0_Rainf' if role=='precipitation' else 'NLDAS_NOAH0125_H_2_0_SoilM_0_10cm'
        require(query['data'] == [product], 'Exact prefix quantity required')
        interval=query['time'][0].split('/')
        require(len(interval) == 2 and len(interval[0]) == len(interval[1]) == 19,
            'Exact monthly UTC interval required')
        first=datetime.fromisoformat(interval[0]); end=datetime.fromisoformat(interval[1])
        target=date(first.year,first.month,1)
        closing=date(2020,9,26) if target == date(2020,9,1) else (
            date(first.year+1,1,1) if first.month==12 else date(first.year,first.month+1,1))
        hour=1 if role=='precipitation' else 6
        require(date(1993,1,1) <= target <= date(2020,9,1)
            and interval == [target.isoformat()+f'T{hour:02d}:00:00',closing.isoformat()+'T00:00:00']
            and first.tzinfo is None and end.tzinfo is None,
            'Only original older-prefix monthly support is permitted')
    return dict(value)


class AttemptJournal:
    """Three durable records; wire fragments update fixed-size counters only.

    A durable reservation precedes connection construction. Any failed write or
    malformed callback poisons this object; a missing settlement is reconciled
    conservatively by the independent auditor. The path must be a fresh regular
    file in an already existing caller-owned fixture directory.
    """
    def __init__(self,path,expected,*,deadline,clock=time.monotonic,sync=os.fsync):
        self._expected=types.MappingProxyType(expected_request(expected)); self.path=Path(path)
        require(self.path.is_absolute() and self.path.parent.is_dir() and not self.path.parent.is_symlink()
            and self.path.parent.resolve()==self.path.parent
            and not self.path.exists() and not self.path.is_symlink(), 'Fresh absolute journal path required')
        require(type(deadline) in (int,float) and math.isfinite(deadline), 'Finite monotonic deadline required')
        self.deadline=deadline; self.clock=clock; self.sync=sync
        self.phase='NEW'; self.poisoned=False; self.identity=None; self.bytes=0; self.events=0
        self.counters=dict(body=0,header=0,uncertain_body=0,uncertain_header=0)

    @property
    def expected(self):
        return dict(self._expected)

    def _append(self,event,fields):
        row=dict(schema_version=1,event=event,at_utc=datetime.now(timezone.utc).isoformat(),
            attempt_id=self.expected['attempt_id'],task_id=self.expected['task_id'],**fields)
        raw=(json.dumps(row,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
        reserve=0 if event=='request_settled' else MAX_EVENT_BYTES
        require(len(raw) <= MAX_EVENT_BYTES and self.bytes+len(raw)+reserve <= MAX_BYTES
            and self.events+1 <= MAX_EVENTS, 'Per-attempt journal and settlement reserve reached')
        flags=os.O_WRONLY|os.O_NOFOLLOW|(os.O_CREAT|os.O_EXCL if self.identity is None else os.O_APPEND)
        fd=os.open(self.path,flags,0o600)
        try:
            before=os.fstat(fd)
            require(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_uid==os.geteuid()
                and before.st_size==self.bytes and stat.S_IMODE(before.st_mode)==0o600,
                'Owned unaliased journal identity required')
            identity=(before.st_dev,before.st_ino)
            require(self.identity is None or identity==self.identity, 'Journal identity changed')
            with os.fdopen(fd,'wb',closefd=False) as stream:
                require(stream.write(raw)==len(raw), 'Incomplete journal write')
                stream.flush(); self.sync(fd)
            if self.identity is None:
                directory=os.open(self.path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
                try: self.sync(directory)
                finally: os.close(directory)
            require(os.fstat(fd).st_size==self.bytes+len(raw), 'Journal append size differs')
            self.identity=identity; self.bytes+=len(raw); self.events+=1
        finally: os.close(fd)

    def event(self,event,**fields):
        require(not self.poisoned, 'Prior journal failure prevents continuation')
        try:
            require(fields.get('name') == self.expected['task_id'], 'Bound task callback required')
            if event=='request':
                require(self.phase=='NEW' and self.clock()<self.deadline, 'Fresh unexpired attempt required')
                wanted={k:self.expected[k] for k in ('method','url','body_reservation','header_reservation','private_response')}
                require(set(fields)==set(wanted)|{'name'} and all(type(fields[k]) is type(v) and fields[k]==v for k,v in wanted.items()),
                    'Reservation differs from independent request contract')
                self._append(event,wanted); self.phase='OPEN'
            elif event=='wire_charge':
                require(self.phase in ('OPEN','HEADERS') and set(fields)=={'name','part','observed_bytes','uncertain_bytes'}
                    and fields['part'] in ('body','header'), 'Known finite wire callback required')
                part=fields['part']; observed=integer(fields['observed_bytes']); uncertain=integer(fields['uncertain_bytes'])
                total=self.counters[part]+observed+uncertain
                require(total <= self.expected[part+'_reservation'], 'Wire exposure exceeds request reservation')
                self.counters[part]=total; self.counters['uncertain_'+part]+=uncertain
            elif event=='response_headers':
                require(self.phase=='OPEN' and set(fields)=={'name','status','headers'}
                    and type(fields['status']) is int and 100<=fields['status']<=599
                    and type(fields['headers']) is dict, 'Single bounded HTTP status witness required')
                # Do not serialize, hash or inspect arbitrary provider values.
                self._append(event,dict(status=fields['status'],headers={})); self.phase='HEADERS'
            elif event=='request_settled':
                require(self.phase in ('OPEN','HEADERS') and set(fields)=={'name','clean','body_wire_bytes',
                    'header_bytes','uncertain_body_bytes','uncertain_header_bytes'} and type(fields['clean']) is bool,
                    'Single complete settlement required')
                for k,v in (('body_wire_bytes','body'),('header_bytes','header'),
                        ('uncertain_body_bytes','uncertain_body'),('uncertain_header_bytes','uncertain_header')):
                    require(integer(fields[k])==self.counters[v], 'Settlement differs from coalesced wire counters')
                if fields['clean']:
                    require(self.phase=='HEADERS' and self.counters['body']>0 and self.counters['header']>0
                        and self.counters['uncertain_body']==self.counters['uncertain_header']==0,
                        'Clean settlement requires complete status and wire witnesses')
                else:
                    require(self.counters['body']==self.expected['body_reservation']
                        and (self.phase=='HEADERS' or self.counters['header']==self.expected['header_reservation']),
                        'Unclean attempt must preserve all unobserved exposure')
                self._append(event,{k:v for k,v in fields.items() if k!='name'}); self.phase='SETTLED'
            else: raise ValueError('Unknown transport callback')
        except BaseException:
            self.poisoned=True
            raise


@dataclass(repr=False)
class AttemptOutcome:
    """Use report() for persistence; payload/headers are deliberately memory-only."""
    completed: bool
    error_category: str | None
    cleanup_failed: bool
    attempt_marked: bool
    status: int | None = None
    headers: dict = field(default_factory=dict,repr=False)
    body: bytes | None = field(default=None,repr=False)

    def report(self):
        return dict(kind='nldas_offline_single_attempt_exercise_v1',completed=self.completed,
            error_category=self.error_category,cleanup_failed=self.cleanup_failed,
            transport_attempt_marked=self.attempt_marked,status=self.status,
            returned_entity_bytes=None if self.body is None else len(self.body),
            native_response_retained=False,partial_response_retained=False,source_adopted=False,
            acquisition_authorized=False,full_history_executor_implemented=False,model_fits_started=0)


def exercise_attempt(journal,authorization,*,connection_factory):
    """Exercise unchanged private transport with an explicitly injected factory.

    No real factory is selected and no .netrc is read. Track responses as soon
    as response_class constructs them, including getresponse()/begin() failures.
    Cleanup happens independently of every transport/journal callback. Errors
    become fixed categories, never provider exception text or partial payloads.
    """
    require(isinstance(journal,AttemptJournal) and callable(connection_factory), 'Explicit journal and test factory required')
    require(journal.phase=='NEW' and not journal.poisoned, 'Attempt object is single-use')
    expected=expected_request(journal.expected)
    task=dict(name=expected['task_id'],method=expected['method'],url=expected['url'],
        max_body_bytes=expected['body_reservation'],private_response=expected['private_response'])
    responses=[]; connections=[]
    class TrackedConnection:
        def __init__(self,inner): object.__setattr__(self,'inner',inner)
        def __getattr__(self,key): return getattr(self.inner,key)
        def __setattr__(self,key,value):
            if key=='response_class':
                constructor=value
                def tracked(*args,**kwargs):
                    response=constructor(*args,**kwargs); responses.append(response); return response
                setattr(self.inner,key,tracked)
            else: setattr(self.inner,key,value)
        def getresponse(self):
            response=self.inner.getresponse()
            if not any(response is r for r in responses): responses.append(response)
            return response
    def factory(*args,**kwargs):
        connection=connection_factory(*args,**kwargs); connections.append(connection)
        return TrackedConnection(connection)
    budget=dict(deadline=journal.deadline,attempted=set(),event=journal.event)
    env=dict(vars(frozen)); env.update(tasks=lambda:[task],LIMITS=dict(frozen.LIMITS,request_seconds=120))
    worker=types.FunctionType(frozen.request_once.__code__,env,frozen.request_once.__name__,
        frozen.request_once.__defaults__,frozen.request_once.__closure__)
    payload=None; failed=False; cleanup_failed=False
    try:
        payload=worker(task,budget,authorization,factory)
    except BaseException:
        # Deliberately discard exception.args, traceback and IncompleteRead.partial.
        failed=True
    finally:
        for obj in [*responses,*connections]:
            try: obj.close()
            except BaseException: cleanup_failed=True
    error='TRANSPORT_OR_JOURNAL_FAILURE' if failed else None
    if cleanup_failed: error='CLEANUP_FAILURE' if error is None else 'TRANSPORT_OR_JOURNAL_AND_CLEANUP_FAILURE'
    outcome=AttemptOutcome(not failed and not cleanup_failed,error,cleanup_failed,bool(budget['attempted']))
    if payload is not None and not failed:
        outcome.status,outcome.headers,outcome.body=payload
    return outcome
