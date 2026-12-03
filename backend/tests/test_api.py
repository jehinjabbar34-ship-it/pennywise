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
    from zoneinfo import ZoneInfo
    today=datetime.now(ZoneInfo(user["timezone"])).date()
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

def test_monthly_income_goal_validation_and_ownership(clients):
    a,b=clients
    payload={'month':'2026-12','amount':'2000.00'}
    response=a.post('/api/income_goals',json=payload)
    assert response.status_code==200
    goal=response.json();url=f'/api/income_goals/{goal["id"]}'
    assert len(a.get('/api/data').json()['income_goals'])==1
    assert b.get('/api/data').json()['income_goals']==[]
    assert b.put(url,json=payload).status_code==404
    assert b.delete(url).status_code==404
    assert a.post('/api/income_goals',json=payload).status_code==409
    assert a.post('/api/income_goals',json={**payload,'amount':0}).status_code==422
    assert a.post('/api/income_goals',json={**payload,'month':'2026-13'}).status_code==422
    assert a.put(url,json={**payload,'amount':'3000.50'}).status_code==200
    assert float(a.get('/api/data').json()['income_goals'][0]['amount'])==3000.50
    assert a.post('/api/income_goals',json={**payload,'month':'2027-01'}).status_code==200
    assert a.delete(url).status_code==200
    assert len(a.get('/api/data').json()['income_goals'])==1

def test_goal_counts_only_activity_created_after_start(clients):
    a,b=clients
    tx={'type':'income','amount':1000,'date':'2026-12-01','category':'Salary'}
    old=a.post('/api/transactions',json=tx).json()
    loan=a.post('/api/emis',json={'name':'Loan','amount':50,'due_day':1,'start_date':'2026-01-01'}).json()
    a.post(f'/api/emis/{loan["id"]}/pay',json={'month':'2026-12','date':'2026-12-01'})
    goal=a.post('/api/income_goals',json={'month':'2026-12','amount':2000}).json()
    def net(): return float(a.get('/api/data').json()['income_goals'][0]['net_since_creation'])
    assert net()==0
    a.put(f'/api/transactions/{old["id"]}',json={**tx,'amount':5000})
    assert net()==0
    a.post('/api/transactions',json={**tx,'amount':500})
    expense=a.post('/api/transactions',json={**tx,'type':'expense','amount':100}).json()
    assert net()==400
    loan2=a.post('/api/emis',json={'name':'New Loan','amount':50,'due_day':1,'start_date':'2026-01-01'}).json()
    payment=a.post(f'/api/emis/{loan2["id"]}/pay',json={'month':'2026-12','date':'2026-12-01'}).json()
    assert net()==400
    assert a.put(f'/api/emis/{loan2["id"]}',json={'name':'Updated Loan','amount':500,'due_day':3,'start_date':'2026-01-01','active':False}).status_code==200
    assert net()==400
    assert a.delete(f'/api/payments/{payment["id"]}').status_code==200
    assert net()==400
    assert a.delete(f'/api/emis/{loan["id"]}').status_code==200
    assert net()==400
    assert a.delete(f'/api/emis/{loan2["id"]}').status_code==200
    assert net()==400
    a.put(f'/api/income_goals/{goal["id"]}',json={'month':'2026-12','amount':3000})
    assert net()==400
    a.delete(f'/api/transactions/{expense["id"]}')
    assert net()==500
    a.post('/api/transactions',json={**tx,'date':'2027-01-01','amount':900})
    assert net()==500
    a.post('/api/transactions',json={**tx,'type':'expense','amount':1000})
    assert net()==-500

def test_custom_spend_limit_category(clients):
    a,b=clients
    payload={'month':'2026-12','amount':2000,'category':'  Weekend plans  '}
    response=a.post('/api/budgets',json=payload)
    assert response.status_code==200
    assert response.json()['category']=='Weekend plans'
    assert 'Weekend plans' in [c['name'] for c in a.get('/api/data').json()['categories']]
    assert 'Weekend plans' not in [c['name'] for c in b.get('/api/data').json()['categories']]
    assert a.post('/api/budgets',json={**payload,'category':'   '}).status_code==422
    assert a.put('/api/budgets/'+str(response.json()['id']),json={**payload,'category':'Travel fund'}).status_code==200
    assert 'Travel fund' in [c['name'] for c in a.get('/api/data').json()['categories']]

def test_mini_goals_are_owned_and_fit_parent(clients):
    a,b=clients
    parent=a.post('/api/income_goals',json={'month':'2026-12','amount':1000}).json()
    payload={'goal_id':parent['id'],'name':'First milestone','amount':600}
    assert b.post('/api/mini_goals',json=payload).status_code==404
    mini=a.post('/api/mini_goals',json=payload)
    assert mini.status_code==200
    url='/api/mini_goals/'+str(mini.json()['id'])
    assert b.put(url,json=payload).status_code==404
    assert b.delete(url).status_code==404
    assert b.get('/api/data').json()['mini_goals']==[]
    assert a.post('/api/mini_goals',json={**payload,'name':'Too much','amount':500}).status_code==422
    assert a.post('/api/mini_goals',json={**payload,'name':'   ','amount':100}).status_code==422
    assert a.put('/api/income_goals/'+str(parent['id']),json={'month':'2026-12','amount':500}).status_code==422
    assert a.put(url,json={**payload,'amount':500}).status_code==200
    assert len(a.get('/api/data').json()['mini_goals'])==1
    assert a.delete('/api/income_goals/'+str(parent['id'])).status_code==200
    assert a.get('/api/data').json()['mini_goals']==[]
