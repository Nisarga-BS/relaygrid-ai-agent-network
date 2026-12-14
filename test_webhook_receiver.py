
from fastapi import FastAPI, Request, HTTPException
import hashlib
import hmac
import json
import uvicorn

from app.core.config import settings


app = FastAPI()


@app.post("/webhook")
async def receive_webhook(request: Request):

    payload = await request.body()

    received_signature = request.headers.get(
        "X-RelayGrid-Signature"
    )

    expected_signature = "sha256=" + hmac.new(
        settings.WEBHOOK_SECRET.encode("utf-8"),
        payload,
        hashlib.sha256
    ).hexdigest()

    if not received_signature or not hmac.compare_digest(
        received_signature,
        expected_signature
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid webhook signature"
        )

    event_data = json.loads(payload)

    print("Webhook received successfully!")
    print("Event:", event_data)

    return {
        "status": "received",
        "signature_valid": True
    }


if __name__ == "__main__":
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=9000
    )
