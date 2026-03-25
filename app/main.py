from fastapi import FastAPI, Depends
from sqlalchemy.orm import Session
from fastapi.middleware.cors import CORSMiddleware
import random
from datetime import datetime, timedelta

import joblib

from app.api.auth import router as auth_router
from app.db.database import SessionLocal
from app.db.models import Transaction
from app.utils.features import prepare_features

# =========================
# TEMP OTP STORAGE
# =========================
otp_store = {}

app = FastAPI()

# =========================
# CORS CONFIG
# =========================
origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# =========================
# LOAD MODEL
# =========================
model = joblib.load("app/model/fraud_model.pkl")
scaler = joblib.load("app/model/scaler.pkl")
features_list = joblib.load("app/model/features.pkl")

# =========================
# DB DEPENDENCY
# =========================
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# =========================
# FRAUD DECISION LOGIC
# =========================
def decide_action(prediction: int, probability: float):
    if prediction == 1 and probability > 0.8:
        return {
            "action": "BLOCK",
            "risk_level": "high",
            "status": "blocked",
            "reason": "High-risk fraud pattern detected"
        }
    # elif probability > 0.3:
    elif probability > 0.01:    
        return {
            "action": "VERIFY",
            "risk_level": "medium",
            "status": "pending",
            "reason": "Unusual transaction behavior"
        }
    else:
        return {
            "action": "ALLOW",
            "risk_level": "low",
            "status": "approved",
            "reason": "Transaction appears normal"
        }

# =========================
# ROOT
# =========================
@app.get("/")
def home():
    return {"message": "Fraud Detection API running"}

# =========================
# MAIN TRANSACTION ENDPOINT
# =========================
@app.post("/webhook/transaction")
def process_transaction(tx: dict, db: Session = Depends(get_db)):

    user_id = tx["user_id"]

    # 1. Get user history
    history = db.query(Transaction).filter(Transaction.user_id == user_id).all()

    # 2. Prepare features
    features = prepare_features(tx, history)

    # 3. Scale
    features_scaled = scaler.transform([features])

    # 4. Predict
    prediction = model.predict(features_scaled)[0]
    probability = model.predict_proba(features_scaled)[0][1]

    # 5. Decide action
    decision = decide_action(prediction, probability)

    # 6. Save to DB
    new_tx = Transaction(
        user_id=tx["user_id"],
        amount=tx["amount"],
        recipient=tx["recipient"],
        timestamp=tx["timestamp"],
        is_fraud=int(prediction),
        confidence=float(probability),
        action=decision["action"],
        risk_level=decision["risk_level"],
        status=decision["status"],
        reason=decision["reason"]
    )

    db.add(new_tx)
    db.commit()
    db.refresh(new_tx)

    # 7. Return structured response
    return {
        "id": new_tx.id,
        "fraud": int(prediction),
        "confidence": float(probability),
        "action": decision["action"],
        "risk_level": decision["risk_level"],
        "status": decision["status"],
        "reason": decision["reason"]
    }

# =========================
# FETCH TRANSACTIONS
# =========================
@app.get("/auth/transactions")
def get_recent_transactions(user_id: int, db: Session = Depends(get_db)):
    transactions = (
        db.query(Transaction)
        .filter(Transaction.user_id == user_id)
        .order_by(Transaction.id.desc())
        .all()
    )

    return [
        {
            "id": tx.id,
            "user_id": tx.user_id,
            "amount": tx.amount,
            "recipient": tx.recipient,
            "timestamp": tx.timestamp,
            "fraud": tx.is_fraud,
            "confidence": tx.confidence,
            "action": tx.action,
            "risk_level": tx.risk_level,
            "status": tx.status,
            "reason": tx.reason,
        }
        for tx in transactions
    ]

# =========================
# ACTION ENDPOINTS
# =========================

@app.post("/transactions/{tx_id}/verify")
def verify_transaction(tx_id: int, db: Session = Depends(get_db)):
    tx = db.query(Transaction).get(tx_id)
    if not tx:
        return {"error": "Transaction not found"}

    tx.status = "approved"
    tx.action = "ALLOW"
    db.commit()

    return {"message": "Transaction verified"}

@app.post("/transactions/{tx_id}/block")
def block_transaction(tx_id: int, db: Session = Depends(get_db)):
    tx = db.query(Transaction).get(tx_id)
    if not tx:
        return {"error": "Transaction not found"}

    tx.status = "blocked"
    tx.action = "BLOCK"
    db.commit()

    return {"message": "Transaction blocked"}

@app.post("/transactions/{tx_id}/allow")
def allow_transaction(tx_id: int, db: Session = Depends(get_db)):
    tx = db.query(Transaction).get(tx_id)
    if not tx:
        return {"error": "Transaction not found"}

    tx.status = "approved"
    tx.action = "ALLOW"
    db.commit()

    return {"message": "Transaction approved"}

# =========================
# OTP ENDPOINTS
# =========================

@app.post("/transactions/{tx_id}/request-otp")
def request_otp(tx_id: int, db: Session = Depends(get_db)):
    tx = db.query(Transaction).get(tx_id)

    if not tx:
        return {"error": "Transaction not found"}

    if tx.status == "approved":
        return {"message": "Transaction already approved"}

    otp = str(random.randint(100000, 999999))

    otp_store[tx_id] = {
        "otp": otp,
        "expires": datetime.utcnow() + timedelta(minutes=5)
    }

    print(f"OTP for TX {tx_id}: {otp}")  # simulate SMS

    return {"message": "OTP sent"}

@app.post("/transactions/{tx_id}/verify-otp")
def verify_otp(tx_id: int, otp: str, db: Session = Depends(get_db)):
    record = otp_store.get(tx_id)

    if not record:
        return {"error": "OTP not requested"}

    if datetime.utcnow() > record["expires"]:
        del otp_store[tx_id]
        return {"error": "OTP expired"}

    if record["otp"] != otp:
        return {"error": "Invalid OTP"}

    tx = db.query(Transaction).get(tx_id)
    if not tx:
        return {"error": "Transaction not found"}

    tx.status = "approved"
    tx.action = "ALLOW"
    tx.risk_level = "low"
    tx.reason = "User verified via OTP"

    db.commit()

    del otp_store[tx_id]

    return {
        "message": "Transaction verified successfully",
        "tx_id": tx_id,
        "status": tx.status,
        "action": tx.action
    }

# =========================
# ROUTERS
# =========================
app.include_router(auth_router)