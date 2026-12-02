from enum import StrEnum


class Role(StrEnum):
    CLIENT = "client"
    MANAGER = "manager"
    COURIER = "courier"
    ADMIN = "admin"


class OrderStatus(StrEnum):
    AWAITING_PAYMENT = "awaiting_payment"
    NEW = "new"
    ACCEPTED = "accepted"
    PREPARING = "preparing"
    READY = "ready"
    DELIVERING = "delivering"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class DeliveryType(StrEnum):
    STANDARD = "standard"
    EXPRESS = "express"
    PICKUP = "pickup"


class PaymentMethod(StrEnum):
    ONLINE = "online"
    CASH = "cash"


class PaymentStatus(StrEnum):
    PENDING = "pending"
    PAID = "paid"
    FAILED = "failed"
    REFUNDED = "refunded"
    CANCELLED = "cancelled"


class AssignmentAlgorithm(StrEnum):
    NEAREST = "nearest"
    LEAST_LOADED = "least_loaded"
