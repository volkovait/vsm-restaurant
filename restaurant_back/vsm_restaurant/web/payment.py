from fastapi import APIRouter
from pydantic import BaseModel
import aio_pika
from vsm_restaurant.events import PaymentCompleted
import asyncio
import json
from vsm_restaurant.db import Order, CookingTask
from vsm_restaurant.db.models import OrderStatus
from aiormq.exceptions import AMQPConnectionError
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(
    prefix="/payment",
    tags=["payment"],
)

RABBITMQ_URL = "amqp://guest:guest@rabbitmq:5672/"
QUEUE_NAME = "payment_events"

class BankPaymentConfirmRequest(BaseModel):
    payment_id: str
    order_id: int
    secret: str


@router.post("/confirm")
async def read_items(body: BankPaymentConfirmRequest):
    # ну типа проверям для безопасности
    assert body.secret == "secret"

    # Публикуем событие об успешной оплате 
    connection = await aio_pika.connect_robust(RABBITMQ_URL)
    async with connection:
        channel = await connection.channel()
        exchange = await channel.declare_exchange("payments", aio_pika.ExchangeType.FANOUT, durable=True)
        
        message = PaymentCompleted(
            order_id=body.order_id,
            transaction_id=body.payment_id
        )
        
        await exchange.publish(
            aio_pika.Message(
                body=message.model_dump_json().encode(),
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT
            ),
            routing_key=""
        )


async def get_safe_mq_connection():
    "кажется есть кейс когда мы стучимся в MQ до его старта. Надо фиксить хелсчеки но пока так"
    attemts = 0
    error = None
    while attemts < 4:
        attemts += 1
        try:
            return await aio_pika.connect_robust(RABBITMQ_URL)
        except AMQPConnectionError as e:
            error = e # если несколько попыток не поможет будет выбрашенно
            print("Connection to MQ error. Next try in 10s")
            await asyncio.sleep(10)
    raise error



async def start_consuming(engine):
    """Запуск потребителя событий оплаты"""
    connection = await get_safe_mq_connection()
    channel = await connection.channel()
    await channel.set_qos(prefetch_count=1)
    
    exchange = await channel.declare_exchange("payments", aio_pika.ExchangeType.FANOUT, durable=True)
    queue = await channel.declare_queue("order_processing", durable=True)
    await queue.bind(exchange)
    
    async def process_payment_event(message: aio_pika.IncomingMessage):
        async with message.process():
            try:
                event_data = json.loads(message.body.decode())
                event = PaymentCompleted(**event_data)
                
                # Обновляем статус заказа
                async with AsyncSession(engine) as session:
                    order = await session.get(Order, event.order_id)
                    if order and order.status == OrderStatus.PENDING_PAYMENT:
                        order.status = OrderStatus.PAID
                        order.transaction_id = event.transaction_id
                        session.add(order)
                        await session.commit()
                        
                        # Создаём задачи на готовку
                        for item in order.items:  # предполагается, что у заказа есть items
                            for _ in range(item.quantity):
                                task = CookingTask(
                                    order_id=order.id,
                                    menu_item_id=item.menu_item_id
                                )
                                session.add(task)
                        await session.commit()
                message.ack()
            
            except Exception as e:
                # тут надо как то откидывать сообщения которые несколько раз подряд не получается обработать 
                # но пока не знаю как это лучше делать
                # наверное отдельную очередь для такого завести
                # ну или тупо 
                # if message.delivery_count > 3:
                #     print(f"Уведомление для заказа {event.order_id} отменено после 3 попыток")
                #     message.reject(requeue=False)
                # else:
                #     message.reject(requeue=True)
                message.reject(requeue=True)
                raise e

    await queue.consume(process_payment_event, no_ack=False)
    return connection


async def start_consuming_notify():
    connection = await get_safe_mq_connection()
    channel = await connection.channel()
    await channel.set_qos(prefetch_count=1)
    
    exchange = await channel.declare_exchange("payments", aio_pika.ExchangeType.FANOUT, durable=True)
    queue = await channel.declare_queue("notifications", durable=True)
    await queue.bind(exchange)
    
    async def process_payment_event(message: aio_pika.IncomingMessage):
        try:
            event_data = json.loads(message.body.decode())
            event = PaymentCompleted(**event_data)
    
            # Отправляем уведомление (тут типа пуш должен быть)
            print(f"Заказ {event.order_id} оплачен!")

            message.ack()
        except Exception as e:
            message.reject(requeue=True)
            raise e

    await queue.consume(process_payment_event, no_ack=False)
    return connection

# @router.on_event("startup")
# async def startup_event():
async def preload_data(app):
    # Запуск потребителя в фоне
    print("Starting background tasks...")
    asyncio.create_task(start_consuming(app.state.engine))
    asyncio.create_task(start_consuming_notify())
    print("Background tasks applyied...")