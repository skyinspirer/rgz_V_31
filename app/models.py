# Раздел III. Задания 2–4. Заказы и история их обработки.
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


# III.2. Заказ и его уникальный номер.
class Order(Base):
    __tablename__ = "orders"
    # III.4. Ограничиваем статусы и исключаем неположительные суммы.
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'preparing', 'awaiting_approval', 'approved', "
            "'in_production', 'completed', 'rejected', 'cancelled', 'expired')"
        ),
        CheckConstraint("budget > 0 AND (price IS NULL OR price > 0)"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    number: Mapped[str] = mapped_column(
        unique=True, default=lambda: "M-" + uuid4().hex[:12].upper()
    )
    status: Mapped[str] = mapped_column(index=True, default="draft")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    customer: Mapped[str]
    furniture_type: Mapped[str]
    material: Mapped[str]
    address: Mapped[str]
    budget: Mapped[int]
    # Раздел II. Задание 5. Результаты замера и работы дизайнера.
    measurements: Mapped[str | None]
    sketch: Mapped[str | None]
    price: Mapped[int | None]


# III.3. Каждое действие добавляет новую запись в историю.
class History(Base):
    __tablename__ = "order_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[UUID] = mapped_column(ForeignKey("orders.id"), index=True)
    action: Mapped[str]
    from_status: Mapped[str | None]
    to_status: Mapped[str]
    actor_role: Mapped[str]
    actor: Mapped[str]
    comment: Mapped[str | None]
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
