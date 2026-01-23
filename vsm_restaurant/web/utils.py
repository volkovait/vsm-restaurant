
from typing import Tuple, List, Optional, Dict

from vsm_restaurant.db import Ingredient, MenuItem, Order


from sqlmodel import select, Session

def validate_order_by_menu(items: List[Order], session: Session) -> Tuple[bool, Optional[str], Optional[Dict]]:
    menu_item_ids = {item.menu_item_id for item in items}
    menu_items = session.exec(select(MenuItem).where(MenuItem.id.in_(menu_item_ids))).all()
    menu_item_map = {mi.id: mi for mi in menu_items}

    if len(menu_item_map) != len(menu_item_ids):
        missing = menu_item_ids - set(menu_item_map.keys())
        return False, f"Menu items not found: {missing}", None

    return True, None, menu_item_map


def check_ingredient_availability(items, menu_item_map, session) -> Tuple[bool, str]:
    for item in items:
        menu_item = menu_item_map[item.menu_item_id]
        for comp in menu_item.composition:
            ingredient_id = comp["ingredient_id"]
            required_qty = comp["quantity"] * item.quantity

            ingredient = session.get(Ingredient, ingredient_id)
            if not ingredient:
                return False, f"Ingredient with id {ingredient_id} (used in menu item {menu_item.id}) not found"
            if ingredient.stock < required_qty:
                return False, f"Insufficient stock for ingredient '{ingredient.name}': " + \
                           f"required {required_qty}, available {ingredient.stock}"
    return True, None