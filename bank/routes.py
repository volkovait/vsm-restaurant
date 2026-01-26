from fastapi import FastAPI, Request
from pydantic import BaseModel
import asyncio
import uuid
import requests

app = FastAPI()


class BankPaymentRequest(BaseModel):
    order_id: int
    amount: float
    description: str

@app.post("/bank/pay")
async def create_payment(body: BankPaymentRequest):
    payment_id = body.order_id
    payment_url = f"http://localhost/bank/simulate-payment?payment_id={payment_id}&order_id={body.order_id}"
    
    return {
        "redirect_url": payment_url,
        "payment_id": body.payment_id
    }

@app.get("/bank/simulate-payment")
async def simulate_payment(payment_id: str, order_id: int):
    """Имитация страницы оплаты"""
    return f"""
    <html>
    <body>
        <h2>Оплата заказа #{order_id}</h2>
        <p>Payment ID: {payment_id}</p>
        <form action="/bank/confirm-payment" method="post">
            <input type="hidden" name="payment_id" value="{payment_id}">
            <input type="hidden" name="order_id" value="{order_id}">
            <button type="submit">Оплатить</button>
        </form>
    </body>
    </html>
    """

@app.post("/confirm-payment")
async def confirm_payment(request: Request):
    form = await request.form()
    payment_id = form["payment_id"]
    order_id = int(form["order_id"])
    requests.post("http://app:8000/payment/confirm",
                  data={
                      "payment_id": payment_id,
                      "order_id": order_id,
                      "secret": "secret" # подтверждаем что мы банк а не Eve или Mallory
                      })
    
    
    return {"status": "success", "message": "Payment confirmed"}


# Health check (еще бы его и правда проверять....)
@app.get("/health")
async def health():
    return {"status": "ok"}