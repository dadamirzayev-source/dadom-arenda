from datetime import date, datetime
from typing import Any

from sqlalchemy import (JSON, BigInteger, Date, DateTime, ForeignKey, Index, Integer, String, Text,
                        UniqueConstraint, func, text)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    tg_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    name: Mapped[str] = mapped_column(String(200), default="")
    # Только цифры. Заполняется, когда человек сам поделился своим контактом
    phone: Mapped[str | None] = mapped_column(String(20), index=True)
    lang: Mapped[str] = mapped_column(String(2), default="ru")
    remind_days: Mapped[int] = mapped_column(Integer, default=3)
    # 1 обычный, 2 крупный, 3 очень крупный. Не выбран: отцу крупный, остальным обычный
    text_size: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Flat(Base):
    __tablename__ = "flats"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(120))
    address: Mapped[str] = mapped_column(String(300), default="")
    cadastre: Mapped[str] = mapped_column(String(60), default="")
    note: Mapped[str] = mapped_column(Text, default="")
    # {"electricity": "...", "gas": "...", "water": "...", "waste": "...", "other": "..."}
    accounts: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)
    icon: Mapped[int] = mapped_column(Integer, default=0)  # не используется: домик у всех одинаковый
    photo: Mapped[str | None] = mapped_column(String(80))
    # Последний баланс коммуналки: {"electricity": {"amount": -85000, "at": "2027-01-02T20:15+05:00"}}, минус это долг
    balances: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, server_default="{}")
    archived: Mapped[bool] = mapped_column(default=False)
    leases: Mapped[list["Lease"]] = relationship(back_populates="flat", order_by="Lease.id.desc()")


class Lease(Base):
    __tablename__ = "leases"
    id: Mapped[int] = mapped_column(primary_key=True)
    flat_id: Mapped[int] = mapped_column(ForeignKey("flats.id"), index=True)
    tenant_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    tenant_name: Mapped[str] = mapped_column(String(200))
    tenant_phone: Mapped[str] = mapped_column(String(20), index=True)
    start: Mapped[date] = mapped_column(Date)
    end: Mapped[date | None] = mapped_column(Date)  # None = бессрочно
    # С какого дня начислять: у давнего арендатора не должно появиться старых долгов
    bill_from: Mapped[date] = mapped_column(Date)
    pay_day: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(3))
    price: Mapped[int] = mapped_column(BigInteger)
    deposit: Mapped[int] = mapped_column(BigInteger, default=0)
    # Регистрацию договора больше не спрашиваем, прежние ответы остались в базе
    registered: Mapped[bool] = mapped_column(default=False)
    registered_until: Mapped[date | None] = mapped_column(Date)
    note: Mapped[str] = mapped_column(Text, default="")
    # Фото документа арендатора с двух сторон, файлы зашифрованы
    doc_front: Mapped[str | None] = mapped_column(String(80))
    doc_back: Mapped[str | None] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(10), default="active")  # active | ended
    ended_on: Mapped[date | None] = mapped_column(Date)
    deposit_returned: Mapped[int | None] = mapped_column(BigInteger)

    flat: Mapped[Flat] = relationship(back_populates="leases")
    tenant: Mapped[User | None] = relationship()
    charges: Mapped[list["Charge"]] = relationship(order_by="Charge.due")
    payments: Mapped[list["Payment"]] = relationship(back_populates="lease", order_by="Payment.id.desc()")
    meters: Mapped[list["Meter"]] = relationship(order_by="Meter.id")

    __table_args__ = (
        # База сама не даст сдать одну квартиру двоим
        Index("one_active_lease", "flat_id", unique=True, postgresql_where=text("status = 'active'")),
    )


class Charge(Base):
    """Начисление аренды за месяц."""
    __tablename__ = "charges"
    id: Mapped[int] = mapped_column(primary_key=True)
    lease_id: Mapped[int] = mapped_column(ForeignKey("leases.id"))
    due: Mapped[date] = mapped_column(Date)
    amount: Mapped[int] = mapped_column(BigInteger)
    __table_args__ = (UniqueConstraint("lease_id", "due"),)


class Payment(Base):
    __tablename__ = "payments"
    id: Mapped[int] = mapped_column(primary_key=True)
    lease_id: Mapped[int] = mapped_column(ForeignKey("leases.id"), index=True)
    amount: Mapped[int] = mapped_column(BigInteger)
    paid_on: Mapped[date] = mapped_column(Date)
    # claimed: арендатор сообщил; confirmed: отец получил; rejected | cancelled
    status: Mapped[str] = mapped_column(String(10), index=True)
    source: Mapped[str] = mapped_column(String(10), default="rent")  # rent | deposit
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    lease: Mapped[Lease] = relationship(back_populates="payments")


class Meter(Base):
    """Показание счётчика: цифры, фото или и то и другое."""
    __tablename__ = "meters"
    id: Mapped[int] = mapped_column(primary_key=True)
    lease_id: Mapped[int] = mapped_column(ForeignKey("leases.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    stage: Mapped[str] = mapped_column(String(3))  # in: при заселении, out: при выезде
    value: Mapped[str] = mapped_column(String(40), default="")
    photo: Mapped[str | None] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Entry(Base):
    """Приход и расход. Учёт убран из программы, прежние записи остались в базе."""
    __tablename__ = "entries"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(3))  # in | out
    amount: Mapped[int] = mapped_column(BigInteger)
    currency: Mapped[str] = mapped_column(String(3))
    on: Mapped[date] = mapped_column(Date, index=True)
    category: Mapped[str] = mapped_column(String(20))
    note: Mapped[str] = mapped_column(Text, default="")
    flat_id: Mapped[int | None] = mapped_column(ForeignKey("flats.id"), index=True)
    cancelled: Mapped[bool] = mapped_column(default=False)
    flat: Mapped[Flat | None] = relationship()


class Loan(Base):
    """Долг с другим человеком. В доходы и расходы не входит: эти деньги вернутся."""
    __tablename__ = "loans"
    id: Mapped[int] = mapped_column(primary_key=True)
    side: Mapped[str] = mapped_column(String(8))  # lent: должны отцу; borrowed: должен отец
    person: Mapped[str] = mapped_column(String(200))
    amount: Mapped[int] = mapped_column(BigInteger)
    currency: Mapped[str] = mapped_column(String(3))
    on: Mapped[date] = mapped_column(Date)
    due: Mapped[date | None] = mapped_column(Date)
    note: Mapped[str] = mapped_column(Text, default="")
    cancelled: Mapped[bool] = mapped_column(default=False)
    returns: Mapped[list["LoanReturn"]] = relationship(order_by="LoanReturn.id")


class LoanReturn(Base):
    __tablename__ = "loan_returns"
    id: Mapped[int] = mapped_column(primary_key=True)
    loan_id: Mapped[int] = mapped_column(ForeignKey("loans.id"), index=True)
    amount: Mapped[int] = mapped_column(BigInteger)
    on: Mapped[date] = mapped_column(Date)
    cancelled: Mapped[bool] = mapped_column(default=False)


class Reminder(Base):
    __tablename__ = "reminders"
    id: Mapped[int] = mapped_column(primary_key=True)
    text: Mapped[str] = mapped_column(Text)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    repeat: Mapped[str] = mapped_column(String(5), default="none")  # none | week | month | year
    # Исходное число: после 28 февраля ежемесячное напоминание вернётся на 31 марта
    day: Mapped[int] = mapped_column(Integer)
    flat_id: Mapped[int | None] = mapped_column(ForeignKey("flats.id"), index=True)
    sent: Mapped[bool] = mapped_column(default=False)  # разовое уже пришло, ждём «Сделано»
    status: Mapped[str] = mapped_column(String(8), default="active")  # active | done | deleted
    flat: Mapped[Flat | None] = relationship()


class Chat(Base):
    """Разговор с помощником."""
    __tablename__ = "chat"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    role: Mapped[str] = mapped_column(String(5))  # user | model
    text: Mapped[str] = mapped_column(Text)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class Draft(Base):
    """Запись, которую подготовил помощник. Начинает действовать только после «Верно»."""
    __tablename__ = "drafts"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    chat_id: Mapped[int] = mapped_column(ForeignKey("chat.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    data: Mapped[Any] = mapped_column(JSON)
    text: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(8), default="wait")  # wait | yes | no | replaced


class Device(Base):
    """Телефон или браузер, где вошли по коду из бота. Хранится только отпечаток ключа."""
    __tablename__ = "devices"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    token: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class LoginCode(Base):
    """Одноразовый код. У человека действует только последний."""
    __tablename__ = "login_codes"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    code: Mapped[str] = mapped_column(String(64), unique=True)
    until: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Cabinet(Base):
    """Вход в личный кабинет поставщика. Пароль зашифрован ключом, которого в базе нет."""
    __tablename__ = "cabinets"
    flat_id: Mapped[int] = mapped_column(ForeignKey("flats.id"), primary_key=True)
    kind: Mapped[str] = mapped_column(String(20), primary_key=True)
    login: Mapped[str] = mapped_column(String(100))
    secret: Mapped[str] = mapped_column(Text)
    state: Mapped[str] = mapped_column(String(10), default="new")  # new, ok, retry, login, account
    info: Mapped[str] = mapped_column(String(160), default="")
    tried_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[Any] = mapped_column(JSON)


class Notice(Base):
    """Что уже отправлено, чтобы после перезапуска не слать второй раз."""
    __tablename__ = "notices"
    key: Mapped[str] = mapped_column(String(120), primary_key=True)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Log(Base):
    """Журнал важных изменений: кто, что и когда."""
    __tablename__ = "log"
    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    tg_id: Mapped[int] = mapped_column(BigInteger)
    action: Mapped[str] = mapped_column(String(40))
    data: Mapped[Any] = mapped_column(JSON)
