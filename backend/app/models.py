from datetime import datetime, date as DateType
from typing import Optional
from decimal import Decimal
from sqlalchemy import String, ForeignKey, Numeric, Date, DateTime, UniqueConstraint, Boolean, Integer
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

class Base(DeclarativeBase): pass
class User(Base):
    __tablename__ = 'users'
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password: Mapped[str] = mapped_column(String(255))
    name: Mapped[str] = mapped_column(String(100))
    currency: Mapped[str] = mapped_column(String(3), default='INR')
    timezone: Mapped[str] = mapped_column(String(100), default='Asia/Kolkata')
    essential: Mapped[Decimal] = mapped_column(Numeric(14,2), default=0)
    planned: Mapped[Decimal] = mapped_column(Numeric(14,2), default=0)
    savings: Mapped[Decimal] = mapped_column(Numeric(14,2), default=0)
    buffer: Mapped[Decimal] = mapped_column(Numeric(14,2), default=0)
    warning: Mapped[int] = mapped_column(default=80)
class Session(Base):
    __tablename__ = 'sessions'
    token: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), index=True)
    expires: Mapped[datetime] = mapped_column(DateTime)
class Reset(Base):
    __tablename__ = 'resets'
    token: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), index=True)
    expires: Mapped[datetime] = mapped_column(DateTime)
class Category(Base):
    __tablename__ = 'categories'
    __table_args__ = (UniqueConstraint('user_id','name'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), index=True)
    name: Mapped[str] = mapped_column(String(80))
class Transaction(Base):
    __tablename__ = 'transactions'
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), index=True)
    type: Mapped[str] = mapped_column(String(10))
    amount: Mapped[Decimal] = mapped_column(Numeric(14,2))
    date: Mapped[DateType] = mapped_column(Date, index=True)
    category: Mapped[str] = mapped_column(String(80))
    note: Mapped[str] = mapped_column(String(500), default='')
    recurring: Mapped[str] = mapped_column(String(10), default='none')
    source_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    __table_args__ = (UniqueConstraint('source_id','date'),)
class EMI(Base):
    __tablename__ = 'emis'
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), index=True)
    name: Mapped[str] = mapped_column(String(100))
    amount: Mapped[Decimal] = mapped_column(Numeric(14,2))
    due_day: Mapped[int] = mapped_column(Integer)
    start_date: Mapped[DateType] = mapped_column(Date)
    total: Mapped[Optional[Decimal]] = mapped_column(Numeric(14,2), nullable=True)
    outstanding: Mapped[Optional[Decimal]] = mapped_column(Numeric(14,2), nullable=True)
    interest: Mapped[Optional[Decimal]] = mapped_column(Numeric(7,3), nullable=True)
    remaining: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
class Payment(Base):
    __tablename__ = 'payments'
    __table_args__ = (UniqueConstraint('emi_id','month'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), index=True)
    emi_id: Mapped[int] = mapped_column(ForeignKey('emis.id', ondelete='CASCADE'))
    month: Mapped[str] = mapped_column(String(7))
    date: Mapped[DateType] = mapped_column(Date)
    amount: Mapped[Decimal] = mapped_column(Numeric(14,2))
class Budget(Base):
    __tablename__ = 'budgets'
    __table_args__ = (UniqueConstraint('user_id','month','category'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), index=True)
    month: Mapped[str] = mapped_column(String(7))
    category: Mapped[str] = mapped_column(String(80))
    amount: Mapped[Decimal] = mapped_column(Numeric(14,2))

class IncomeGoal(Base):
    __tablename__ = 'income_goals'
    __table_args__ = (UniqueConstraint('user_id', 'month'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), index=True)
    month: Mapped[str] = mapped_column(String(7))
    amount: Mapped[Decimal] = mapped_column(Numeric(14,2))
    transaction_cutoff: Mapped[int] = mapped_column(Integer, default=0)
    payment_cutoff: Mapped[int] = mapped_column(Integer, default=0)

class MiniGoal(Base):
    __tablename__ = 'mini_goals'
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), index=True)
    goal_id: Mapped[int] = mapped_column(ForeignKey('income_goals.id', ondelete='CASCADE'), index=True)
    name: Mapped[str] = mapped_column(String(80))
    amount: Mapped[Decimal] = mapped_column(Numeric(14,2))
