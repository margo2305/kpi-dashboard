from sqlalchemy import Column, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import relationship

from db.database import base


class Department(base):
    __tablename__ = "department"

    id = Column(Integer, primary_key=True)
    name = Column(String(128), nullable=False, unique=True)

    employees = relationship("Employee", back_populates="department")
    plans = relationship("Plan", back_populates="department")


class Employee(base):
    __tablename__ = "employee"

    id = Column(Integer, primary_key=True)
    full_name = Column(String(128), nullable=False)
    department_id = Column(Integer, ForeignKey("department.id"), nullable=False)

    department = relationship("Department", back_populates="employees")
    metrics = relationship("Metric", back_populates="employee", cascade="all, delete-orphan")


class Metric(base):
    __tablename__ = "metric"
    __table_args__ = (UniqueConstraint("employee_id", "year"),)

    id = Column(Integer, primary_key=True)
    employee_id = Column(Integer, ForeignKey("employee.id"), nullable=False)
    year = Column(Integer, nullable=False)
    publications = Column(Integer, nullable=False, default=0)
    citations = Column(Integer, nullable=False, default=0)
    grants = Column(Float, nullable=False, default=0)
    defenses = Column(Integer, nullable=False, default=0)
    patents = Column(Integer, nullable=False, default=0)

    employee = relationship("Employee", back_populates="metrics")


class Plan(base):
    __tablename__ = "plan"
    __table_args__ = (UniqueConstraint("department_id", "year"),)

    id = Column(Integer, primary_key=True)
    department_id = Column(Integer, ForeignKey("department.id"), nullable=False)
    year = Column(Integer, nullable=False)
    publications = Column(Integer, nullable=False, default=0)
    citations = Column(Integer, nullable=False, default=0)
    grants = Column(Float, nullable=False, default=0)
    defenses = Column(Integer, nullable=False, default=0)
    patents = Column(Integer, nullable=False, default=0)

    department = relationship("Department", back_populates="plans")


class User(base):
    __tablename__ = "user"

    id = Column(Integer, primary_key=True)
    login = Column(String(100), nullable=False, unique=True)
    password_hash = Column(String(255), nullable=False)
