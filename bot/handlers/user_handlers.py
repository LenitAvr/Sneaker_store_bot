from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command
from sqlalchemy.orm import Session
from aiogram.exceptions import TelegramBadRequest

from bot.keyboards.inline_kb import catalog_keyboard, product_detail_keyboard, cart_items_keyboard, \
    qty_selector_keyboard, catalog_counter_keyboard
from bot.database.repository import ProductRepository, CartRepository

router = Router()


# старт / главное меню
@router.message(Command("start"))
@router.callback_query(F.data == "main_menu")
async def cmd_start(event: Message | CallbackQuery, session: Session, config):
    kb = [
        [InlineKeyboardButton(text="📂 Каталог", callback_data="back_to_catalog")],
        [InlineKeyboardButton(text="🛍️ Корзина", callback_data="show_cart")]
    ]
    if event.from_user.id == config.tg_bot.admin_id:
        kb.append([InlineKeyboardButton(text="⚙️ Админ", callback_data="admin")])

    markup = InlineKeyboardMarkup(inline_keyboard=kb)
    text = "Добро пожаловать в магазин кроссовок!"

    if isinstance(event, CallbackQuery):
        await event.message.edit_text(text, reply_markup=markup)
        await event.answer()
    else:
        await event.answer(text, reply_markup=markup)


# каталог
@router.message(Command("catalog"))
@router.callback_query(F.data == "back_to_catalog")
async def cmd_catalog(event: Message | CallbackQuery, session: Session):
    products = ProductRepository(session).get_all()
    if not products:
        text = "Каталог пуст."
        kb = InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="🔙 Назад", callback_data="main_menu")]]
        )
        if isinstance(event, CallbackQuery):
            await event.message.edit_text(text, reply_markup=kb)
            await event.answer()
        else:
            await event.answer(text, reply_markup=kb)
        return

    # показываем каждый товар отдельным фото-сообщением
    for p in products:
        caption = f"{p.name}\nЦена: {p.price} ₽"
        # Получаем текущее количество из корзины
        cart_qty = CartRepository(session).get_quantity(event.from_user.id, p.id)
        kb = catalog_counter_keyboard(p.id, cart_qty)
        if isinstance(event, CallbackQuery):
            await event.message.answer_photo(photo=p.image_url, caption=caption, reply_markup=kb)
        else:
            await event.answer_photo(photo=p.image_url, caption=caption, reply_markup=kb)

    # удаляем старое сообщение, если это callback
    if isinstance(event, CallbackQuery):
        await event.message.delete()
        await event.answer()


# карточка товара
@router.callback_query(F.data.startswith("product_"))
async def show_product(callback: CallbackQuery, session: Session):
    product_id = int(callback.data.split("_")[1])
    product = ProductRepository(session).get_by_id(product_id)
    if not product:
        await callback.answer("Товар не найден")
        return
    in_cart = CartRepository(session).is_product_in_cart(callback.from_user.id, product_id)
    await callback.message.delete()
    await callback.message.answer_photo(
        photo=product.image_url,
        caption=f"{product.name}\nЦена: {product.price} ₽",
        reply_markup=product_detail_keyboard(product_id, in_cart)
    )
    await callback.answer()


# корзина
@router.message(Command("cart"))
@router.callback_query(F.data == "show_cart")
async def show_cart(event: Message | CallbackQuery, session: Session):
    items = CartRepository(session).get_user_cart(event.from_user.id)
    kb = cart_items_keyboard(items) if items else InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="📂 К каталогу", callback_data="back_to_catalog")]]
    )
    if not items:
        text = "Корзина пуста."
    else:
        total = sum(i.product.price * i.quantity for i in items)
        text = f"Товары в корзине:\n\n"
        text += "\n".join(
            f"• {i.product.name} – {i.product.price} ₽ × {i.quantity} шт." for i in items
        )
        text += f"\n\n💰 Итого: {total:.2f} ₽"

    if isinstance(event, CallbackQuery):
        if event.message.photo:
            await event.message.delete()
            await event.message.answer(text, reply_markup=kb)
        else:
            await event.message.edit_text(text, reply_markup=kb)
    else:
        await event.answer(text, reply_markup=kb)


@router.callback_query(F.data.startswith("add_"))
async def add_from_catalog(callback: CallbackQuery, session: Session):
    _, product_id, qty_str = callback.data.split("_")
    product_id, qty = int(product_id), int(qty_str)

    if qty == 0:
        await callback.answer("Количество = 0, ничего не добавлено")
        return

    CartRepository(session).add_to_cart(callback.from_user.id, product_id, qty)
    await callback.answer(f"Добавлено {qty} шт.")

    # Получаем актуальное количество из корзины
    cart_repo = CartRepository(session)
    cart_items = cart_repo.get_user_cart(callback.from_user.id)
    actual_qty = 0
    for item in cart_items:
        if item.product_id == product_id:
            actual_qty = item.quantity
            break

    # Обновляем клавиатуру с актуальным количеством
    kb = catalog_counter_keyboard(product_id, actual_qty)


@router.callback_query(F.data.startswith("remove_"))
async def remove_from_cart(callback: CallbackQuery, session: Session):
    product_id = int(callback.data.split("_")[1])
    CartRepository(session).remove_from_cart(callback.from_user.id, product_id)
    await callback.answer("Товар удалён из корзины!")

    # безопасная проверка: если сообщение с текстом и в нём слово «корзина»
    if callback.message.text and "корзина" in callback.message.text.lower():
        await show_cart(callback, session)
    else:
        # обычное обновление кнопок под фото
        kb = product_detail_keyboard(product_id, in_cart=False)
        try:
            await callback.message.edit_reply_markup(reply_markup=kb)
        except TelegramBadRequest as e:
            if "message is not modified" in str(e):
                await callback.answer()
            else:
                raise e


@router.callback_query(F.data == "clear_cart")
async def clear_cart(callback: CallbackQuery, session: Session):
    CartRepository(session).clear_cart(callback.from_user.id)
    await callback.answer("Корзина очищена")
    await show_cart(callback, session)


@router.callback_query(F.data.startswith("inc_"))
async def increase_qty(callback: CallbackQuery, session: Session):
    product_id = int(callback.data.split("_")[1])
    cart_repo = CartRepository(session)

    # Получаем текущее количество
    current_qty = cart_repo.get_quantity(callback.from_user.id, product_id)
    new_qty = current_qty + 1

    # Проверяем, изменилось ли количество
    if new_qty == current_qty:
        await callback.answer()
        return

    cart_repo.change_qty(callback.from_user.id, product_id, +1)

    items = cart_repo.get_user_cart(callback.from_user.id)
    if not items:
        text = "Корзина пуста."
        kb = InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="📂 К каталогу", callback_data="back_to_catalog")]]
        )
    else:
        total = sum(i.product.price * i.quantity for i in items)
        text = f"Товары в корзине:\n\n" + \
               "\n".join(f"• {i.product.name} – {i.product.price} ₽ × {i.quantity} шт." for i in items) + \
               f"\n\n💰 Итого: {total:.2f} ₽"
        kb = cart_items_keyboard(items)

    try:
        await callback.message.edit_text(text, reply_markup=kb)
        await callback.answer()
    except TelegramBadRequest as e:
        if "message is not modified" in str(e):
            await callback.answer()
        else:
            raise e


@router.callback_query(F.data.startswith("dec_"))
async def decrease_qty(callback: CallbackQuery, session: Session):
    product_id = int(callback.data.split("_")[1])
    cart_repo = CartRepository(session)

    # Получаем текущее количество
    current_qty = cart_repo.get_quantity(callback.from_user.id, product_id)
    new_qty = max(0, current_qty - 1)

    # Проверяем, изменилось ли количество
    if new_qty == current_qty:
        await callback.answer()
        return

    new_qty = cart_repo.change_qty(callback.from_user.id, product_id, -1)

    items = cart_repo.get_user_cart(callback.from_user.id)
    if not items:
        text = "Корзина пуста."
        kb = InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="📂 К каталогу", callback_data="back_to_catalog")]]
        )
    else:
        total = sum(i.product.price * i.quantity for i in items)
        text = f"Товары в корзине:\n\n" + \
               "\n".join(f"• {i.product.name} – {i.product.price} ₽ × {i.quantity} шт." for i in items) + \
               f"\n\n💰 Итого: {total:.2f} ₽"
        kb = cart_items_keyboard(items)

    try:
        await callback.message.edit_text(text, reply_markup=kb)
        await callback.answer()
    except TelegramBadRequest as e:
        if "message is not modified" in str(e):
            await callback.answer()
        else:
            raise e


@router.callback_query(F.data.startswith("qty_"))
async def ask_quantity(callback: CallbackQuery, session: Session):
    product_id = int(callback.data.split("_")[1])
    product = ProductRepository(session).get_by_id(product_id)
    if not product:
        await callback.answer("Товар не найден")
        return
    text = f"{product.name}\nЦена: {product.price} ₽\n\nВыберите количество:"
    kb = qty_selector_keyboard(product_id)

    # если предыдущее сообщение – фото, удаляем и отправляем новое
    if callback.message.photo:
        await callback.message.delete()
        await callback.message.answer(text, reply_markup=kb)
    else:
        await callback.message.edit_text(text, reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data.startswith("set_"))
async def set_quantity(callback: CallbackQuery, session: Session):
    _, product_id, qty_str = callback.data.split("_")
    product_id, qty = int(product_id), int(qty_str)

    CartRepository(session).add_to_cart(callback.from_user.id, product_id, qty)
    await callback.answer(f"Добавлено {qty} шт.")

    # возвращаемся в каталог
    if callback.message.photo:
        await callback.message.delete()
    await back_to_catalog(callback, session)


@router.callback_query(F.data.startswith("cnt_"))
async def change_counter(callback: CallbackQuery, session: Session):
    _, product_id, delta = callback.data.split("_")
    product_id, delta = int(product_id), int(delta)

    cart_repo = CartRepository(session)

    # Текущее количество в корзине
    cart_items = cart_repo.get_user_cart(callback.from_user.id)
    current_qty = 0
    for item in cart_items:
        if item.product_id == product_id:
            current_qty = item.quantity
            break

    new_qty = max(0, current_qty + delta)

    if new_qty == current_qty:
        await callback.answer()
        return

    # Сразу обновляем корзину
    if new_qty == 0:
        cart_repo.remove_from_cart(callback.from_user.id, product_id)
    else:
        cart_repo.change_qty(callback.from_user.id, product_id, +1 if delta > 0 else -1)

    # Обновляем клавиатуру с новым количеством
    kb = catalog_counter_keyboard(product_id, new_qty)
    try:
        await callback.message.edit_reply_markup(reply_markup=kb)
        await callback.answer()
    except TelegramBadRequest as e:
        if "message is not modified" in str(e):
            await callback.answer()
        else:
            raise e


# Вспомогательная функция для возврата в каталог
async def back_to_catalog(callback: CallbackQuery, session: Session):
    products = ProductRepository(session).get_all()
    if not products:
        text = "Каталог пуст."
        kb = InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="🔙 Назад", callback_data="main_menu")]]
        )
        await callback.message.answer(text, reply_markup=kb)
        return

    for p in products:
        caption = f"{p.name}\nЦена: {p.price} ₽"
        cart_qty = CartRepository(session).get_quantity(callback.from_user.id, p.id)
        kb = catalog_counter_keyboard(p.id, cart_qty)
        await callback.message.answer_photo(photo=p.image_url, caption=caption, reply_markup=kb)