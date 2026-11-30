import asyncio
from uuid import uuid4
from datetime import datetime,timedelta,timezone
from types import SimpleNamespace
import pytest
from fastapi import HTTPException
from sqlalchemy import select
from apps.api.modules.push_notifications import Subscription,validate_subscription,send_pending
from apps.api.db.models import PushSubscription
from apps.api.db.session import AsyncSessionLocal
from apps.api.db.init_db import init_db
from apps.api.modules.intake_service import process_one_event
from tests.test_agent_architecture import configure,payload,signed_post,client


def test_push_subscription_requires_staff_and_trusted_service(monkeypatch):
    asyncio.run(init_db())
    monkeypatch.setenv('ALLOW_TEST_AUTH','true')
    monkeypatch.setenv('PUSH_ENABLED','true')
    monkeypatch.setenv('PUSH_VAPID_SUBJECT','https://workspace.example.test')
    sender='923'+str(uuid4().int)[:9]
    settings=configure(monkeypatch,sender=sender)
    settings.push_vapid_private_key='synthetic-private'
    endpoint='https://fcm.googleapis.com/fcm/send/'+uuid4().hex
    sub={'endpoint':endpoint,'keys':{'auth':'a'*22,'p256dh':'b'*87}}
    for bad in ['http://fcm.googleapis.com/x','https://localhost/x','https://fcm.googleapis.com.attacker.test/x']:
        with pytest.raises(HTTPException):validate_subscription(Subscription(**{**sub,'endpoint':bad}))
    route='/api/notifications/subscription'
    assert client.post(route,json=sub).status_code in {401,403}
    headers={'X-User-ID':'usr-test-manager-001'}
    assert client.post(route,json=sub,headers=headers).status_code==200
    mid='wamid.'+uuid4().hex
    assert signed_post(payload(mid,sender=sender)).status_code==200
    asyncio.run(process_one_event(settings,mid))
    sent=[]
    import pywebpush
    monkeypatch.setattr(pywebpush,'webpush',lambda **kwargs:sent.append(kwargs))
    asyncio.run(send_pending(settings))
    assert len(sent)==1 and 'Open Counsel Standard' in sent[0]['data']
    assert sender not in sent[0]['data']
    asyncio.run(send_pending(settings))
    assert len(sent)==1
    assert client.request("DELETE",route,json=sub,headers=headers).status_code==200
