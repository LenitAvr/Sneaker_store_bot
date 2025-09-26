from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy import ForeignKey, String, BigInteger, create_engine
from bot.config import load_config

config = load_config()


class Base(DeclarativeBase):
    pass


# Создаем engine здесь, чтобы он был доступен в хендлерах
engine = create_engine(f"sqlite:///{config.db.database}", echo=True)


class Product(Base):
    __tablename__ = "products"
    __table_args__ = {"extend_existing": True}

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    price: Mapped[float]
    image_url: Mapped[str] = mapped_column(String(255))

    cart_items: Mapped[list["Cart"]] = relationship(back_populates="product")


class Cart(Base):
    __tablename__ = "cart"
    __table_args__ = {"extend_existing": True}

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    quantity: Mapped[int] = mapped_column(default=1)

    product: Mapped["Product"] = relationship(back_populates="cart_items")