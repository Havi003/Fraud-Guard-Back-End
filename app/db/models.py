from sqlalchemy import Column, Integer, Float, String, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from .database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    password = Column(String, nullable=False)

    # Link to Transactions: One user has many transactions
    transactions = relationship("Transaction", back_populates="owner")

class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)
    # Formally link to the users table 'id' column
    user_id = Column(Integer, ForeignKey("users.id")) 
    amount = Column(Float)
    recipient = Column(String)
    timestamp = Column(DateTime)
    is_fraud = Column(Integer)
    confidence = Column(Float)
    action = Column(String)
    risk_level = Column(String)
    status = Column(String)
    reason = Column(String)

    # Link back to User
    owner = relationship("User", back_populates="transactions")