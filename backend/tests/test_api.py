import os
os.environ['DATABASE_URL']='sqlite://'
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient
from app.main import app,db
from app.models import Base
import pytest
@pytest.fixture()
def clients():
    engine=create_engine('sqlite://',connect_args={'check_same_thread':False},poolclass=StaticPool)
    Base.metadata.create_all(engine); factory=sessionmaker(engine)
    def override():
        with factory() as session: yield session
    app.dependency_overrides[db]=override
    a,b=TestClient(app),TestClient(app)
    for c,email in [(a,'a@example.com'),(b,'b@example.com')]:
        assert c.post('/api/auth/signup',json={'name':'Test','email':email,'password':'long-password-123'}).status_code==200
    yield a,b
    app.dependency_overrides.clear()
def test_ownership_and_export(clients):
    a,b=clients
    payload={'type':'expense','amount':'100.25','date':'2026-12-01','category':'Food','note':'=SUM(A1)'}
    row=a.post('/api/transactions',json=payload).json()
    assert b.get('/api/data').json()['transactions']==[]
    assert b.put('/api/transactions/'+str(row['id']),json=payload).status_code==404
    assert b.delete('/api/transactions/'+str(row['id'])).status_code==404
    assert "'=SUM(A1)" in a.get('/api/transactions/export').text
    assert '=SUM(A1)' not in b.get('/api/transactions/export').text
    assert TestClient(app).get('/api/data').status_code==401
    assert a.post('/api/transactions',json={**payload,'amount':-1}).status_code==422
def test_payments_and_other_resource_isolation(clients):
    a,b=clients
    loan={'name':'Car','amount':5000,'due_day':31,'start_date':'2026-01-01'}
    row=a.post('/api/emis',json=loan).json(); id=row['id']
    payment={'month':'2026-12','date':'2026-12-01'}
    assert b.post(f'/api/emis/{id}/pay',json=payment).status_code==404
    assert b.put(f'/api/emis/{id}',json=loan).status_code==404
    assert b.delete(f'/api/emis/{id}').status_code==404
    p=a.post(f'/api/emis/{id}/pay',json=payment); assert p.status_code==200
    assert a.post(f'/api/emis/{id}/pay',json=payment).status_code==409
    assert b.delete('/api/payments/'+str(p.json()['id'])).status_code==404
    for resource,body in [('budgets',{'month':'2026-12','category':'Food','amount':1000}),('categories',{'name':'Custom'})]:
        item=a.post('/api/'+resource,json=body).json()
        assert b.put(f'/api/{resource}/{item["id"]}',json=body).status_code==404
        assert b.delete(f'/api/{resource}/{item["id"]}').status_code==404
    assert a.post('/api/auth/logout').status_code==200
    assert a.get('/api/data').status_code==401
def test_reset_and_recurrence(clients):
    from app.main import digest
    from app.models import Reset
    from datetime import datetime,timedelta,date
    a,b=clients
    user=a.get('/api/me').json()
    generator=app.dependency_overrides[db](); session=next(generator)
    session.add(Reset(token=digest('test-reset-token'),user_id=user['id'],expires=datetime.utcnow()+timedelta(minutes=30)));session.commit();generator.close()
    assert b.post('/api/auth/reset',json={'token':'wrong','password':'new-long-password'}).status_code==400
    assert a.post('/api/auth/reset',json={'token':'test-reset-token','password':'new-long-password'}).status_code==200
    assert a.get('/api/me').status_code==401
    assert a.post('/api/auth/reset',json={'token':'test-reset-token','password':'new-long-password'}).status_code==400
    assert a.post('/api/auth/login',json={'email':'a@example.com','password':'new-long-password'}).status_code==200
    today=date.today()
    a.post('/api/transactions',json={'type':'income','amount':10,'date':(today-timedelta(days=2)).isoformat(),'category':'Other','recurring':'daily'})
    first=a.get('/api/data').json()['transactions'];second=a.get('/api/data').json()['transactions']
    assert len(first)==len(second)==3
@pytest.mark.parametrize('timezone',['Asia/Calcutta','Asia/Kolkata','America/New_York','Europe/London'])
def test_signup_with_packaged_timezone_data(clients, timezone):
    import zoneinfo
    from app.main import Signup
    original=zoneinfo.TZPATH
    try:
        # Slim containers may omit backward-compatibility aliases from OS data.
        zoneinfo.reset_tzpath([]); zoneinfo.ZoneInfo.clear_cache()
        client=TestClient(app)
        response=client.post('/api/auth/signup',json={'name':'Timezone check','email':'timezone@example.com','password':'long-password-123','timezone':timezone})
        assert response.status_code==200,response.text
        assert client.get('/api/data').status_code==200
        profile=client.get('/api/me').json();profile.pop('id');profile.pop('email')
        assert client.put('/api/me',json=profile).status_code==200
        assert client.put('/api/me',json={**profile,'timezone':'Invalid/Zone'}).status_code==422
    finally:
        zoneinfo.reset_tzpath(original); zoneinfo.ZoneInfo.clear_cache()
