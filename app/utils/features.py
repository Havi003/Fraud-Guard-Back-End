import pandas as pd

def prepare_features(transaction, history):
    amount = transaction["amount"]
    timestamp = pd.to_datetime(transaction["timestamp"])
    hour = timestamp.hour

    if len(history) > 0:
        avg_amount = sum([t.amount for t in history]) / len(history)
        last_time = max([t.timestamp for t in history])
        time_diff = (timestamp - last_time).total_seconds()
    else:
        avg_amount = 0
        time_diff = 0

    return [
        amount,
        hour,
        1 if hour < 6 else 0,
        avg_amount,
        amount - avg_amount,
        len(history) + 1,
        time_diff,
        1 if time_diff < 60 else 0
    ]