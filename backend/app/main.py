import os, secrets, hashlib, calendar, csv, io, smtplib
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from email.message import EmailMessage
from typing import Literal, Optional
from fastapi import FastAPI, Depends, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, EmailStr, field_validator
from sqlalchemy import create_engine, select, delete, func
from sqlalchemy.engine import URL
from sqlalchemy.orm import sessionmaker, Session as DB
from sqlalchemy.exc import IntegrityError
from pwdlib import PasswordHash
from .models import Base, User, Session, Reset, Category, Transaction, EMI, Payment, Budget, IncomeGoal, MiniGoal

database_url = URL.create('postgresql+psycopg', username=os.getenv('DB_USER','finance'), password=os.environ['DB_PASSWORD'], host=os.getenv('DB_HOST','db'), port=int(os.getenv('DB_PORT','5432')), database=os.getenv('DB_NAME','finance')) if 'DB_PASSWORD' in os.environ else os.getenv('DATABASE_URL','postgresql+psycopg://finance:finance@localhost:5432/finance')
engine = create_engine(database_url)
Factory = sessionmaker(engine, expire_on_commit=False)
app = FastAPI(title='Pennywise API')
hasher = PasswordHash.recommended()
ORIGIN = os.getenv('APP_URL','http://localhost:3000').rstrip('/')
SECURE = os.getenv('COOKIE_SECURE','false').lower() == 'true'
def db():
    with Factory() as s: yield s
def digest(value): return hashlib.sha256(value.encode()).hexdigest()
@app.middleware('http')
async def guard(request: Request, call_next):
    if request.method not in ('GET','HEAD','OPTIONS') and request.headers.get('origin') not in (None, ORIGIN):
        return Response('Invalid origin',status_code=403)
    response = await call_next(request)
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Cache-Control']='no-store'
    return response
def current(request: Request, s: DB = Depends(db)):
    token = request.cookies.get('session','')
    session = s.get(Session,digest(token))
    if not session or session.expires < datetime.utcnow(): raise HTTPException(401,'Please sign in')
    return s.get(User,session.user_id)
def owned(s, model, id, user):
    item = s.scalar(select(model).where(model.id==id, model.user_id==user.id))
    if item is None: raise HTTPException(404,'Record not found')
    return item
def rows(s, model, user): return s.scalars(select(model).where(model.user_id==user.id)).all()
def public(user): return {k:getattr(user,k) for k in ('id','email','name','currency','timezone','essential','planned','savings','buffer','warning')}
def login_session(s,user,response):
    raw=secrets.token_urlsafe(32)
    s.add(Session(token=digest(raw),user_id=user.id,expires=datetime.utcnow()+timedelta(days=7))); s.commit()
    response.set_cookie('session',raw,httponly=True,secure=SECURE,samesite='lax',max_age=604800,path='/')
class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10,max_length=128)
class Signup(Credentials):
    name: str = Field(min_length=1,max_length=100)
    timezone: str = 'Asia/Kolkata'
    @field_validator('timezone')
    @classmethod
    def tz(cls,v):
        try: ZoneInfo(v)
        except (ZoneInfoNotFoundError,ValueError): raise ValueError('Invalid time zone')
        return v
# Small in-memory throttle; use a shared reverse-proxy limiter for multiple workers.
_attempts={}
def throttle(request):
    key=request.client.host; now=datetime.utcnow(); recent=[t for t in _attempts.get(key,[]) if now-t<timedelta(minutes=15)]
    if len(recent)>=30: raise HTTPException(429,'Too many attempts. Try again in 15 minutes.')
    _attempts[key]=recent+[now]
@app.post('/api/auth/signup')
def signup(data: Signup, request: Request,response: Response,s: DB=Depends(db)):
    throttle(request)
    user=User(email=str(data.email).lower(),password=hasher.hash(data.password),name=data.name.strip(),timezone=data.timezone)
    s.add(user)
    try: s.flush()
    except IntegrityError: s.rollback(); raise HTTPException(409,'An account with this email already exists')
    for name in ['Salary','Freelance','Food & groceries','Housing','Transport','Health','Shopping','Entertainment','Other']:
        s.add(Category(user_id=user.id,name=name))
    login_session(s,user,response); return public(user)
@app.post('/api/auth/login')
def login(data: Credentials,request: Request,response: Response,s: DB=Depends(db)):
    throttle(request); user=s.scalar(select(User).where(User.email==str(data.email).lower()))
    if not user or not hasher.verify(data.password,user.password): raise HTTPException(401,'Invalid email or password')
    login_session(s,user,response); return public(user)
@app.post('/api/auth/logout')
def logout(request: Request,response: Response,s: DB=Depends(db),user=Depends(current)):
    s.execute(delete(Session).where(Session.token==digest(request.cookies.get('session','')))); s.commit(); response.delete_cookie('session'); return {'ok':True}
class EmailInput(BaseModel): email: EmailStr
@app.post('/api/auth/forgot')
def forgot(data: EmailInput,request: Request,s: DB=Depends(db)):
    throttle(request); user=s.scalar(select(User).where(User.email==str(data.email).lower()))
    if user and os.getenv('SMTP_HOST'):
        raw=secrets.token_urlsafe(32); s.execute(delete(Reset).where(Reset.user_id==user.id)); s.add(Reset(token=digest(raw),user_id=user.id,expires=datetime.utcnow()+timedelta(minutes=30))); s.commit()
        message=EmailMessage(); message['Subject']='Reset your Pennywise password'; message['From']=os.getenv('SMTP_FROM',''); message['To']=user.email
        message.set_content(f'Reset your password within 30 minutes: {ORIGIN}/?reset={raw}')
        try:
            with smtplib.SMTP(os.environ['SMTP_HOST'],int(os.getenv('SMTP_PORT','587')),timeout=10) as smtp:
                smtp.starttls()
                if os.getenv('SMTP_USER'): smtp.login(os.environ['SMTP_USER'],os.environ['SMTP_PASSWORD'])
                smtp.send_message(message)
        except Exception: pass # Never disclose account existence or log the reset credential.
    return {'message':'If an account exists, a reset link will be emailed. Contact the administrator if it does not arrive.'}
class ResetInput(BaseModel):
    token: str
    password: str = Field(min_length=10,max_length=128)
@app.post('/api/auth/reset')
def reset(data: ResetInput,request: Request,s: DB=Depends(db)):
    throttle(request); item=s.get(Reset,digest(data.token))
    if not item or item.expires<datetime.utcnow(): raise HTTPException(400,'Reset link is invalid or expired')
    user=s.get(User,item.user_id); user.password=hasher.hash(data.password)
    s.execute(delete(Session).where(Session.user_id==user.id)); s.execute(delete(Reset).where(Reset.user_id==user.id)); s.commit(); return {'message':'Password updated. Please sign in.'}
class Profile(BaseModel):
    name: str=Field(min_length=1,max_length=100)
    currency: Literal['INR','USD','EUR','GBP','AUD','CAD','JPY']
    timezone: str
    essential: Decimal=Field(ge=0,le=999999999999)
    planned: Decimal=Field(ge=0,le=999999999999)
    savings: Decimal=Field(ge=0,le=999999999999)
    buffer: Decimal=Field(ge=0,le=999999999999)
    warning: int=Field(ge=1,le=100)
    @field_validator('timezone')
    @classmethod
    def tz(cls,v): return Signup.tz(v)
@app.get('/api/me')
def me(user=Depends(current)): return public(user)
@app.put('/api/me')
def profile(data: Profile,s: DB=Depends(db),user=Depends(current)):
    for k,v in data.model_dump().items(): setattr(user,k,v)
    s.commit(); return public(user)
class TxInput(BaseModel):
    type: Literal['income','expense']
    amount: Decimal=Field(gt=0,le=999999999999,decimal_places=2)
    date: date
    category: str=Field(min_length=1,max_length=80)
    note: str=Field(default='',max_length=500)
    recurring: Literal['none','daily','weekly','monthly']='none'
class EMIInput(BaseModel):
    name: str=Field(min_length=1,max_length=100)
    amount: Decimal=Field(gt=0,le=999999999999,decimal_places=2)
    due_day: int=Field(ge=1,le=31)
    start_date: date
    total: Optional[Decimal]=Field(default=None,ge=0,le=999999999999)
    outstanding: Optional[Decimal]=Field(default=None,ge=0,le=999999999999)
    interest: Optional[Decimal]=Field(default=None,ge=0,le=100)
    remaining: Optional[int]=Field(default=None,ge=0,le=1200)
    active: bool=True
class BudgetInput(BaseModel):
    month: str=Field(pattern=r'^\d{4}-(0[1-9]|1[0-2])$')
    category: str=Field(min_length=1,max_length=80)
    amount: Decimal=Field(gt=0,le=999999999999,decimal_places=2)
    @field_validator('category')
    @classmethod
    def category_name(cls,v):
        v=v.strip()
        if not v: raise ValueError('Enter a category name')
        return v
class IncomeGoalInput(BaseModel):
    month: str=Field(pattern=r'^\d{4}-(0[1-9]|1[0-2])$')
    amount: Decimal=Field(gt=0,le=999999999999,decimal_places=2)
class MiniGoalInput(BaseModel):
    goal_id: int=Field(gt=0)
    name: str=Field(min_length=1,max_length=80)
    amount: Decimal=Field(gt=0,le=999999999999,decimal_places=2)
    @field_validator('name')
    @classmethod
    def clean_name(cls,v):
        v=v.strip()
        if not v: raise ValueError('Enter a mini goal name')
        return v
class CategoryInput(BaseModel): name: str=Field(min_length=1,max_length=80)
RESOURCES={'mini_goals':(MiniGoal,MiniGoalInput),'income_goals':(IncomeGoal,IncomeGoalInput),'transactions':(Transaction,TxInput),'emis':(EMI,EMIInput),'budgets':(Budget,BudgetInput),'categories':(Category,CategoryInput)}
def validate_mini(s,user,data,exclude_id=None):
    parent=s.scalar(select(IncomeGoal).where(IncomeGoal.id==data.goal_id,IncomeGoal.user_id==user.id).with_for_update())
    if parent is None: raise HTTPException(404,'Income goal not found')
    total=s.scalar(select(func.sum(MiniGoal.amount)).where(MiniGoal.goal_id==parent.id,MiniGoal.user_id==user.id,MiniGoal.id!=exclude_id)) if exclude_id is not None else s.scalar(select(func.sum(MiniGoal.amount)).where(MiniGoal.goal_id==parent.id,MiniGoal.user_id==user.id))
    if (total or Decimal(0))+data.amount>parent.amount: raise HTTPException(422,'Mini goal targets cannot exceed the main income goal')
def register(resource,model,schema):
    def create(data: schema,s: DB=Depends(db),user=Depends(current)):
        if model==MiniGoal: validate_mini(s,user,data)
        item=model(user_id=user.id,**data.model_dump())
        if model==IncomeGoal:
            materialize(s,user)
            item.transaction_cutoff=s.scalar(select(func.max(Transaction.id)).where(Transaction.user_id==user.id)) or 0
            item.payment_cutoff=s.scalar(select(func.max(Payment.id)).where(Payment.user_id==user.id)) or 0
        if model==Budget and not s.scalar(select(Category).where(Category.user_id==user.id,Category.name==item.category)):
            s.add(Category(user_id=user.id,name=item.category))
        s.add(item)
        try: s.commit()
        except IntegrityError: s.rollback(); raise HTTPException(409,'This record already exists')
        s.refresh(item); return item
    def update(id:int,data:schema,s:DB=Depends(db),user=Depends(current)):
        item=owned(s,model,id,user)
        if model==MiniGoal:
            if item.goal_id!=data.goal_id: raise HTTPException(422,'A mini goal cannot move to another parent')
            validate_mini(s,user,data,id)
        if model==IncomeGoal:
            s.scalar(select(IncomeGoal).where(IncomeGoal.id==id,IncomeGoal.user_id==user.id).with_for_update())
            total=s.scalar(select(func.sum(MiniGoal.amount)).where(MiniGoal.goal_id==id,MiniGoal.user_id==user.id)) or Decimal(0)
            if data.amount<total: raise HTTPException(422,'Main target cannot be smaller than its mini goal targets')
        for k,v in data.model_dump().items(): setattr(item,k,v)
        if model==Budget and not s.scalar(select(Category).where(Category.user_id==user.id,Category.name==item.category)):
            s.add(Category(user_id=user.id,name=item.category))
        try: s.commit()
        except IntegrityError: s.rollback(); raise HTTPException(409,'This record already exists')
        s.refresh(item); return item
    def remove(id:int,s:DB=Depends(db),user=Depends(current)):
        item=owned(s,model,id,user)
        if model==IncomeGoal: s.execute(delete(MiniGoal).where(MiniGoal.goal_id==id,MiniGoal.user_id==user.id))
        if model==EMI: s.execute(delete(Payment).where(Payment.emi_id==id,Payment.user_id==user.id))
        if model==Transaction: s.execute(delete(Transaction).where(Transaction.source_id==id,Transaction.user_id==user.id,Transaction.date>date.today()))
        s.delete(item); s.commit(); return {'ok':True}
    app.post('/api/'+resource)(create); app.put('/api/'+resource+'/{id}')(update); app.delete('/api/'+resource+'/{id}')(remove)
for resource,(model,schema) in RESOURCES.items(): register(resource,model,schema)
class PaymentInput(BaseModel):
    month: str=Field(pattern=r'^\d{4}-(0[1-9]|1[0-2])$')
    date: date
@app.post('/api/emis/{id}/pay')
def pay(id:int,data:PaymentInput,s:DB=Depends(db),user=Depends(current)):
    emi=owned(s,EMI,id,user)
    if data.month<emi.start_date.strftime('%Y-%m') or not emi.active: raise HTTPException(400,'EMI is not active for that month')
    payment=Payment(user_id=user.id,emi_id=id,amount=emi.amount,**data.model_dump()); s.add(payment)
    try: s.flush()
    except IntegrityError: s.rollback(); raise HTTPException(409,'This EMI is already paid for that month')
    s.commit(); s.refresh(payment); return payment
@app.delete('/api/payments/{id}')
def undo(id:int,s:DB=Depends(db),user=Depends(current)):
    s.delete(owned(s,Payment,id,user)); s.commit(); return {'ok':True}
def materialize(s,user):
    today=datetime.now(ZoneInfo(user.timezone)).date()
    for tx in s.scalars(select(Transaction).where(Transaction.user_id==user.id,Transaction.recurring!='none',Transaction.source_id==None)).all():
        existing=set(s.scalars(select(Transaction.date).where(Transaction.source_id==tx.id,Transaction.user_id==user.id)).all()); cursor=tx.date; count=0
        while count<10000:
            count+=1
            if tx.recurring=='daily': cursor+=timedelta(days=1)
            elif tx.recurring=='weekly': cursor+=timedelta(days=7)
            else:
                month=cursor.month%12+1; year=cursor.year+(cursor.month==12); cursor=date(year,month,min(tx.date.day,calendar.monthrange(year,month)[1]))
            if cursor>today: break
            if cursor not in existing: s.add(Transaction(user_id=user.id,type=tx.type,amount=tx.amount,date=cursor,category=tx.category,note=tx.note,source_id=tx.id,recurring='none'))
    try: s.commit()
    except IntegrityError: s.rollback() # A concurrent request already generated this occurrence.
@app.get('/api/data')
def data(s:DB=Depends(db),user=Depends(current)):
    materialize(s,user)
    result={**{key:rows(s,model,user) for key,(model,_) in RESOURCES.items()},'payments':rows(s,Payment,user),'user':public(user)}
    result['income_goals']=[{
        'id':goal.id,'month':goal.month,'amount':goal.amount,
        'net_since_creation':sum((tx.amount if tx.type=='income' else -tx.amount for tx in result['transactions'] if tx.id>goal.transaction_cutoff and tx.date.strftime('%Y-%m')==goal.month),Decimal(0))-sum((p.amount for p in result['payments'] if p.id>goal.payment_cutoff and p.month==goal.month),Decimal(0))
    } for goal in result['income_goals']]
    return result
@app.get('/api/transactions/export')
def export(start:Optional[date]=None,end:Optional[date]=None,s:DB=Depends(db),user=Depends(current)):
    materialize(s,user); output=io.StringIO(); writer=csv.writer(output); writer.writerow(['Type','Amount','Date','Category','Note','Recurring'])
    def safe(v):
        v=str(v); return "'"+v if v.startswith(('=','+','-','@','\t','\r')) else v
    for tx in rows(s,Transaction,user):
        if (not start or tx.date>=start) and (not end or tx.date<=end): writer.writerow([safe(getattr(tx,k)) for k in ('type','amount','date','category','note','recurring')])
    return StreamingResponse(iter([output.getvalue()]),media_type='text/csv',headers={'Content-Disposition':'attachment; filename="transactions.csv"'})
