from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command, StateFilter
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from sqlalchemy.orm import Session
import logging

from bot.keyboards.inline_kb import (
    admin_keyboard, product_admin_keyboard, catalog_keyboard
)
from bot.database.repository import ProductRepository

router = Router()
logger = logging.getLogger(__name__)

class AddProduct(StatesGroup):
    name = State()
    price = State()
    image = State()

@router.message(Command("admin"))
@router.callback_query(F.data == "admin")
async def admin_panel(event: Message | CallbackQuery, session: Session, config):
    if event.from_user.id != config.tg_bot.admin_id:
        await event.answer("У вас нет прав.")
        return
    kb = admin_keyboard()
    text = "Панель администратора:"
    if isinstance(event, CallbackQuery):
        await event.message.edit_text(text, reply_markup=kb)
        await event.answer()
    else:
        await event.answer(text, reply_markup=kb)

@router.callback_query(F.data == "admin_add_product")
async def add_product_start(callback: CallbackQuery, state: FSMContext):
    await callback.message.answer("Введите название товара:")
    await state.set_state(AddProduct.name)
    await callback.answer()

@router.message(StateFilter(AddProduct.name))
async def add_product_name(message: Message, state: FSMContext):
    await state.update_data(name=message.text)
    await message.answer("Введите цену товара:")
    await state.set_state(AddProduct.price)

@router.message(StateFilter(AddProduct.price))
async def add_product_price(message: Message, state: FSMContext):
    try:
        price = float(message.text)
        await state.update_data(price=price)
        await message.answer("Загрузите изображение товара:")
        await state.set_state(AddProduct.image)
    except ValueError:
        await message.answer("Введите корректную цену (только числа):")

@router.message(StateFilter(AddProduct.image), F.photo)
async def add_product_image(message: Message, state: FSMContext, session: Session):
    try:
        data = await state.get_data()
        repo = ProductRepository(session)
        product = repo.add_product(
            name=data['name'],
            price=data['price'],
            image_url=message.photo[-1].file_id
        )
        await message.answer(f"Товар '{product.name}' успешно добавлен!")
        await state.clear()
        await admin_panel(message, session, await load_config())
    except Exception as e:
        logger.error(f"Ошибка при добавлении товара: {e}")
        await message.answer("Произошла ошибка при добавлении товара")
        await state.clear()

@router.callback_query(F.data == "admin_list_products")
async def admin_list_products(callback: CallbackQuery, session: Session):
    products = ProductRepository(session).get_all()
    if not products:
        await callback.answer("Нет товаров")
        return
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=p.name, callback_data=f"admin_prod_{p.id}")]
        for p in products
    ] + [[InlineKeyboardButton(text="🔙 Назад", callback_data="admin")]])
    await callback.message.edit_text("Выберите товар:", reply_markup=kb)
    await callback.answer()

@router.callback_query(F.data.startswith("admin_prod_"))
async def admin_product_card(callback: CallbackQuery, session: Session):
    product_id = int(callback.data.split("_")[2])
    product = ProductRepository(session).get_by_id(product_id)
    if not product:
        await callback.answer("Товар не найден")
        return
    text = f"{product.name}\nЦена: {product.price} ₽"
    kb = product_admin_keyboard(product_id)
    await callback.message.edit_text(text, reply_markup=kb)
    await callback.answer()

@router.callback_query(F.data.startswith("admin_del_"))
async def admin_delete_product(callback: CallbackQuery, session: Session):
    product_id = int(callback.data.split("_")[2])
    ProductRepository(session).delete_product(product_id)
    await callback.answer("Товар удалён")
    await admin_list_products(callback, session)

class EditProduct(StatesGroup):
    field = State()   # что меняем
    value = State()   # новое значение

@router.callback_query(F.data.startswith("admin_edit_"))
async def choose_edit_field(callback: CallbackQuery, state: FSMContext):
    product_id = int(callback.data.split("_")[2])
    await state.update_data(product_id=product_id)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📛 Название", callback_data="edit_name")],
        [InlineKeyboardButton(text="💰 Цену",   callback_data="edit_price")],
        [InlineKeyboardButton(text="🖼️ Фото",   callback_data="edit_image")],
        [InlineKeyboardButton(text="🔙 Назад",  callback_data=f"admin_prod_{product_id}")]
    ])
    await callback.message.edit_text("Что изменить?", reply_markup=kb)
    await state.set_state(EditProduct.field)
    await callback.answer()

@router.callback_query(EditProduct.field)
async def ask_new_value(callback: CallbackQuery, state: FSMContext):
    field = callback.data.split("_")[1]   # name / price / image
    await state.update_data(field=field)
    texts = {"name": "Название", "price": "Цену (число)", "image": "Фото"}
    await callback.message.edit_text(f"Пришлите новое значение {texts[field]}:")
    await state.set_state(EditProduct.value)
    await callback.answer()

@router.message(EditProduct.value)
async def apply_new_value(message: Message, state: FSMContext, session: Session):
    data = await state.get_data()
    product_id, field = data["product_id"], data["field"]
    repo = ProductRepository(session)
    product = repo.get_by_id(product_id)
    if not product:
        await message.answer("Товар не найден")
        await state.clear()
        return

    if field == "name":
        product.name = message.text
    elif field == "price":
        product.price = float(message.text)
    elif field == "image":
        if not message.photo:
            await message.answer("Пришлите именно фото")
            return
        product.image_url = message.photo[-1].file_id

    session.commit()
    await message.answer("✅ Изменено")
    await state.clear()

    # ➜ не создаём CallbackQuery вручную, а просто показываем карточку
    kb = product_admin_keyboard(product_id)
    await message.answer(f"{product.name}\nЦена: {product.price} ₽", reply_markup=kb)