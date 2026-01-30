from datetime import timedelta, datetime

from fastapi import APIRouter, Depends, HTTPException, Header, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.exc import IntegrityError
from sqlmodel import select, Session
from typing import Annotated
import vsm_restaurant.web.utils as utils
from vsm_restaurant.web.models import OrderCreate
from typing import List, Dict
from vsm_restaurant.db.models import PaymentForm, OrderStatus, TaskStatus
from vsm_restaurant.db import Ingredient, MenuItem, Order, CookingTask
from vsm_restaurant.dependencies import SessionDep
from vsm_restaurant.web.payment import router as payment_router
import requests 
import json

router = APIRouter()

router.include_router(payment_router)

@router.post("/protected/ingredients/")
def create_ingredient(session: SessionDep, ingredient: Ingredient = None) -> Ingredient:
    try:
        session.add(ingredient)
        session.commit()
        session.refresh(ingredient)
        return ingredient
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=400, detail="Ingredient with this name already exists")

@router.get("/ingredients/")
def read_ingredients(session: SessionDep) -> List[Ingredient]:
    return session.exec(select(Ingredient)).all()

@router.get("/ingredients/{ingredient_id}")
def read_ingredient(ingredient_id: int, session: SessionDep) -> Ingredient:
    ingredient = session.get(Ingredient, ingredient_id)
    if not ingredient:
        raise HTTPException(status_code=404, detail="Ingredient not found")
    return ingredient

@router.put("/protected/ingredients/{ingredient_id}")
def update_ingredient(ingredient_id: int, updated: Ingredient, session: SessionDep) -> Ingredient:
    db_ingredient = session.get(Ingredient, ingredient_id)
    if not db_ingredient:
        raise HTTPException(status_code=404, detail="Ingredient not found")
    for key, value in updated.model_dump(exclude_unset=True).items():
        setattr(db_ingredient, key, value)
    try:
        session.add(db_ingredient)
        session.commit()
        session.refresh(db_ingredient)
        return db_ingredient
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=400, detail="Ingredient name must be unique")

@router.delete("/protected/ingredients/{ingredient_id}")
def delete_ingredient(ingredient_id: int, session: SessionDep) -> Dict:
    ingredient = session.get(Ingredient, ingredient_id)
    if not ingredient:
        raise HTTPException(status_code=404, detail="Ingredient not found")
    session.delete(ingredient)
    session.commit()
    return {"ok": True}


@router.post("/protected/menu-items/")
def create_menu_item(session: SessionDep, item: MenuItem = None) -> MenuItem:
    # Validate that all ingredient_ids in composition exist
    if item.composition:
        ingredient_ids = {comp["ingredient_id"] for comp in item.composition}
        existing_ids = set(session.exec(select(Ingredient.id).where(Ingredient.id.in_(ingredient_ids))).all())
        if missing := ingredient_ids - existing_ids:
            raise HTTPException(
                status_code=400,
                detail=f"Ingredients not found: {missing}"
            )
    session.add(item)
    session.commit()
    session.refresh(item)
    return item

@router.get("/menu-items/")
def read_menu_items(session: SessionDep) -> List[MenuItem]:
    return session.exec(select(MenuItem)).all()


@router.get("/menu-items/{item_id}")
def read_menu_item(item_id: int, session: SessionDep):
    item = session.get(MenuItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Menu item not found")
    return item


@router.post("/orders/")
def create_order(session: SessionDep, order_create: OrderCreate = None):
    if isinstance(order_create.payment_form, str):
        order_create.payment_form = PaymentForm(order_create.payment_form)
    if isinstance(order_create.status, str):
        order_create.status = OrderStatus(order_create.status)

    # Validate that all menu items in the order exist and have sufficient ingredients
    success, explanation, menu_item_map = utils.validate_order_by_menu(order_create.items, session)
    if not success:
        raise HTTPException(
            status_code=400,
            detail=explanation
        )

    # Check ingredient availability
    success, explanation = utils.check_ingredient_availability(order_create.items, menu_item_map, session)
    if not success:
        raise HTTPException(
            status_code=400,
            detail=explanation
        )

    # create order
    order = Order(
        seat_id=order_create.seat_id,
        payment_form=order_create.payment_form,
        status=order_create.status,
        total=order_create.total,
        transaction_id=None,
        items = {item.menu_item_id: item.quantity for item in order_create.items}
    )
    session.add(order)
    session.commit()
    session.refresh(order)

    if order.payment_form == PaymentForm.ONLINE:
        bank_response = json.loads(requests.post(
            "http://bank:8000/bank/pay",
            json={
                "order_id": order.id,
                "amount": order.total,
                "description": "Ресторан на высоких скоростях"
            }).text)
        order.transaction_id = bank_response["payment_id"]
        session.commit()
        session.refresh(order)
        return RedirectResponse(
            url=bank_response["redirect_url"],
            status_code=303
        )

    # # Create cooking tasks
    # for item in order_create.items:
    #     for _ in range(item.quantity):
    #         task = CookingTask(order_id=order.id, menu_item_id=item.menu_item_id)
    #         session.add(task)
    # session.commit()
    # session.refresh(order)
    return order



@router.get("/orders/")
def read_orders(session: SessionDep):
    return session.exec(select(Order)).all()


@router.get("/orders/{order_id}")
def read_order(order_id: int, session: SessionDep):
    order = session.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@router.patch("/protected/orders/{order_id}/status")
def update_order_status(order_id: int, status: OrderStatus, session: SessionDep):
    order = session.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    order.status = status
    session.add(order)
    session.commit()
    session.refresh(order)
    return order


@router.post("/cooking-tasks/")
def create_cooking_task(session: SessionDep, task: CookingTask = None):
    if isinstance(task.status, str):
        task.status = TaskStatus(task.status)

    # Validate order and menu_item existence
    if not session.get(Order, task.order_id):
        raise HTTPException(status_code=400, detail="Order not found")
    if not session.get(MenuItem, task.menu_item_id):
        raise HTTPException(status_code=400, detail="Menu item not found")

    session.add(task)
    session.commit()
    session.refresh(task)
    return task


@router.get("/cooking-tasks/")
def read_cooking_tasks(session: SessionDep):
    return session.exec(select(CookingTask)).all()


@router.get("/cooking-tasks/{task_id}")
def read_cooking_task(task_id: int, session: SessionDep):
    task = session.get(CookingTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Cooking task not found")
    return task


@router.patch("/cooking-tasks/{task_id}/status")
def update_cooking_task_status(task_id: int, status: TaskStatus, session: SessionDep):
    task = session.get(CookingTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Cooking task not found")
    task.status = status
    session.add(task)
    session.commit()
    session.refresh(task)
    return task

@router.get("/protected/me", response_class=HTMLResponse)
def read_cooking_task(
        request: Request,
        uid: Annotated[str | None, Header(alias="X-UID")] = None,
        login: Annotated[str | None, Header(alias="X-Login")] = None,
        name: Annotated[str | None, Header(alias="X-Name")] = None,
        surname: Annotated[str | None, Header(alias="X-Surname")] = None):
    return f"""<p>You are: {name} {surname}</p><p>System know you as {login} or {uid}</p><p>all headers: {dict(request.headers)}</p>"""
