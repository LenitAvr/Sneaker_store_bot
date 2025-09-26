from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from sqlalchemy.orm import Session
from bot.database.models import Product, Cart
from bot.database.repository import CartRepository

def catalog_keyboard(products: list[Product]) -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton(text=p.name, callback_data=f"product_{p.id}")]
        for p in products
    ]
    buttons.append([InlineKeyboardButton(text="🔙 Назад", callback_data="main_menu")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def product_detail_keyboard(product_id: int, in_cart: bool = False) -> InlineKeyboardMarkup:
    if in_cart:
        btn = InlineKeyboardButton(text="❌ Удалить из корзины", callback_data=f"remove_{product_id}")
    else:
        btn = InlineKeyboardButton(text="🛒 Выбрать количество", callback_data=f"qty_{product_id}")
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [btn],
        [InlineKeyboardButton(text="🛍️ Моя корзина", callback_data="show_cart")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_catalog")]
    ])
    return kb

def cart_actions_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🧹 Очистить корзину", callback_data="clear_cart")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_catalog")]
    ])

def admin_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Добавить товар", callback_data="admin_add_product")],
        [InlineKeyboardButton(text="📋 Список товаров", callback_data="admin_list_products")],
        [InlineKeyboardButton(text="🏠 Меню", callback_data="main_menu")]
    ])

def product_admin_keyboard(product_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✏️ Изменить", callback_data=f"admin_edit_{product_id}"),
         InlineKeyboardButton(text="🗑️ Удалить", callback_data=f"admin_del_{product_id}")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="admin_list_products")]
    ])

def cart_items_keyboard(items: list[Cart]) -> InlineKeyboardMarkup:
    """
    Для каждого товара в корзине:
    [Название]  [-] [кол-во] [+]
    """
    buttons = []
    for i in items:
        name_btn = InlineKeyboardButton(
            text=f"{i.product.name} – {i.product.price} ₽",
            callback_data="noop"  # заглушка, нажатие не обрабатываем
        )
        minus_btn = InlineKeyboardButton(
            text="−", callback_data=f"dec_{i.product_id}"
        )
        qty_btn = InlineKeyboardButton(
            text=str(i.quantity), callback_data="noop"
        )
        plus_btn = InlineKeyboardButton(
            text="+", callback_data=f"inc_{i.product_id}"
        )
        buttons.append([name_btn])
        buttons.append([minus_btn, qty_btn, plus_btn])

    # нижние кнопки «Очистить» и «Назад»
    buttons.append([
        InlineKeyboardButton(text="🧹 Очистить корзину", callback_data="clear_cart"),
        InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_catalog")
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def qty_selector_keyboard(product_id: int, max_qty: int = 10) -> InlineKeyboardMarkup:
    row = [InlineKeyboardButton(text=str(i), callback_data=f"set_{product_id}_{i}") for i in range(1, max_qty + 1)]
    kb = [
        row[:5],   # 1-5
        row[5:],   # 6-10
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_catalog")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=kb)

def catalog_counter_keyboard(product_id: int, qty: int = 0) -> InlineKeyboardMarkup:
    buttons = [
        [
            InlineKeyboardButton(text="−", callback_data=f"cnt_{product_id}_-1"),
            InlineKeyboardButton(text=str(qty), callback_data="noop"),
            InlineKeyboardButton(text="+", callback_data=f"cnt_{product_id}_+1")
        ]
    ]
    if qty > 0:
        buttons.append([
            InlineKeyboardButton(text=f"🛒 Добавить {qty} шт.", callback_data=f"add_{product_id}_{qty}")
        ])
    buttons.append([
        InlineKeyboardButton(text="🛍️ Корзина", callback_data="show_cart")
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)