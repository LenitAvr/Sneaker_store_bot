from sqlalchemy import select, delete, and_
from sqlalchemy.orm import Session
from .models import Product, Cart

class ProductRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_all(self) -> list[Product]:
        return self.session.scalars(select(Product)).all()

    def get_by_id(self, product_id: int) -> Product | None:
        return self.session.get(Product, product_id)

    def add_product(self, name: str, price: float, image_url: str) -> Product:
        product = Product(name=name, price=price, image_url=image_url)
        self.session.add(product)
        self.session.commit()
        return product

    def delete_product(self, product_id: int) -> bool:
        product = self.get_by_id(product_id)
        if product:
            self.session.delete(product)
            self.session.commit()
            return True
        return False


class CartRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    # проверка «есть ли в корзине»
    def is_product_in_cart(self, user_id: int, product_id: int) -> bool:
        return self.session.scalar(
            select(Cart).where(Cart.user_id == user_id, Cart.product_id == product_id)
        ) is not None

    # добавить / увеличить
    def add_to_cart(self, user_id: int, product_id: int, qty: int = 1) -> Cart:
        cart_item = self.session.scalar(
            select(Cart).where(Cart.user_id == user_id, Cart.product_id == product_id)
        )
        if cart_item:
            cart_item.quantity += qty
        else:
            cart_item = Cart(user_id=user_id, product_id=product_id, quantity=qty)
            self.session.add(cart_item)
        self.session.commit()
        return cart_item

    # уменьшить / удалить
    def remove_from_cart(self, user_id: int, product_id: int, qty: int = 1) -> bool:
        cart_item = self.session.scalar(
            select(Cart).where(Cart.user_id == user_id, Cart.product_id == product_id)
        )
        if not cart_item:
            return False
        if cart_item.quantity > qty:
            cart_item.quantity -= qty
        else:
            self.session.delete(cart_item)
        self.session.commit()
        return True

    # список корзины
    def get_user_cart(self, user_id: int) -> list[Cart]:
        return list(self.session.scalars(select(Cart).where(Cart.user_id == user_id)))

    # полностью очистить
    def clear_cart(self, user_id: int) -> None:
        self.session.execute(delete(Cart).where(Cart.user_id == user_id))
        self.session.commit()

    def change_qty(self, user_id: int, product_id: int, delta: int) -> int | None:

        # Изменяет количество на delta (+1 или -1).
        # Возвращает новое количество или None, если товар не найден.

        cart_item = self.session.scalar(
            select(Cart).where(Cart.user_id == user_id, Cart.product_id == product_id)
        )
        if not cart_item:
            return None
        new_qty = cart_item.quantity + delta
        if new_qty <= 0:
            self.session.delete(cart_item)
            self.session.commit()
            return 0
        cart_item.quantity = new_qty
        self.session.commit()
        return new_qty

    def get_by_user_and_product(self, user_id: int, product_id: int):
        # Получить запись корзины по user_id и product_id
        return self.session.query(Cart).filter(
            Cart.user_id == user_id,
            Cart.product_id == product_id
        ).first()

    def get_quantity(self, user_id: int, product_id: int) -> int:
        # Получить количество конкретного товара в корзине пользователя
        cart_item = self.get_by_user_and_product(user_id, product_id)
        return cart_item.quantity if cart_item else 0