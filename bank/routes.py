from fastapi import FastAPI, Request, Query, HTTPException
from pydantic import BaseModel
import asyncio
import uuid
import requests
from typing import Optional, Annotated
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

app = FastAPI()

# Нужно для /bank/simulate-payment иначе там блочится запрос
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  
    allow_credentials=True,
    allow_methods=["*"],  
    allow_headers=["*"], 
)



class BankPaymentRequest(BaseModel):
    order_id: int
    amount: float
    description: Optional[str]

@app.post("/bank/pay")
async def create_payment(body: BankPaymentRequest):
    payment_id = body.order_id
    payment_url = f"http://localhost/bank/simulate-payment?payment_id={payment_id}&order_id={body.order_id}"
    
    return {
        "redirect_url": payment_url,
        "payment_id": payment_id
    }

@app.get("/bank/simulate-payment")
async def simulate_payment(
    payment_id: 
        Annotated[str | None, Query(description="transaction id")],
    order_id: 
        Annotated[int | None, Query(description="order id")]) -> HTMLResponse:
    """Имитация страницы оплаты"""
    content = f"""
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
    return  HTMLResponse(content=content, status_code=200)

@app.post("/bank/confirm-payment")
async def confirm_payment(request: Request):
    form = await request.form()
    payment_id = form["payment_id"]
    order_id = int(form["order_id"])
    response = requests.post("http://app:8000/payment/confirm",
                  json={
                      "payment_id": payment_id,
                      "order_id": order_id,
                      "secret": "secret" # подтверждаем что мы банк а не Eve или Mallory
                      })
    if response.status_code != 200:
        print(response.status_code)
        print(response.text)
        raise HTTPException(status_code=500, detail="No connect to main app")
    
    
    return {"status": "success", "message": "Payment confirmed"}


# Health check (еще бы его и правда проверять....)
@app.get("/health")
async def health():
    return {"status": "ok"}