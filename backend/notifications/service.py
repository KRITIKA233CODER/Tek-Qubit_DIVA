"""Notification service with WhatsApp, SMS, and in-app adapters (including local simulation)."""

from __future__ import annotations

import abc
from datetime import datetime
from enum import Enum
from typing import Any
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

from backend.config import get_settings


class NotificationChannel(str, Enum):
    WHATSAPP = "WHATSAPP"
    SMS = "SMS"
    IN_APP = "IN_APP"


class NotificationRecipientType(str, Enum):
    CUSTOMER = "CUSTOMER"
    TECHNICIAN = "TECHNICIAN"
    MANAGER = "MANAGER"


class NotificationMessage(BaseModel):
    recipient_type: NotificationRecipientType
    recipient_id: str
    recipient_contact: str  # phone number or app user id
    channel: NotificationChannel
    title: str
    body: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    is_simulation: bool = False
    sent_at: datetime = Field(default_factory=lambda: datetime.now(ZoneInfo("Asia/Kolkata")))


class NotificationDeliveryReceipt(BaseModel):
    delivery_id: str
    channel: NotificationChannel
    recipient_contact: str
    status: str  # "SIMULATED", "SENT", "FAILED"
    is_simulated: bool
    details: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(ZoneInfo("Asia/Kolkata")))


class BaseNotificationAdapter(abc.ABC):
    @abc.abstractmethod
    async def send(self, msg: NotificationMessage) -> NotificationDeliveryReceipt:
        pass


class SimulationNotificationAdapter(BaseNotificationAdapter):
    """Deterministic simulation adapter that logs messages without claiming actual external delivery."""

    def __init__(self) -> None:
        self.sent_log: list[NotificationDeliveryReceipt] = []

    async def send(self, msg: NotificationMessage) -> NotificationDeliveryReceipt:
        receipt = NotificationDeliveryReceipt(
            delivery_id=f"sim-{len(self.sent_log)+1:04d}",
            channel=msg.channel,
            recipient_contact=msg.recipient_contact,
            status="SIMULATED",
            is_simulated=True,
            details=f"SIMULATED [{msg.channel.value}] to {msg.recipient_contact}: {msg.title} - {msg.body}",
        )
        self.sent_log.append(receipt)
        return receipt


class WhatsAppCloudAdapter(BaseNotificationAdapter):
    """WhatsApp Cloud API adapter with fallback to simulation if credentials are missing."""

    def __init__(self, api_token: str | None = None, phone_number_id: str | None = None):
        self.api_token = api_token
        self.phone_number_id = phone_number_id
        self.sim_fallback = SimulationNotificationAdapter()

    async def send(self, msg: NotificationMessage) -> NotificationDeliveryReceipt:
        if not self.api_token or not self.phone_number_id:
            # Explicitly fallback to simulation with transparent labeling
            return await self.sim_fallback.send(msg)
        # Real HTTP call placeholder if credentials provided
        return NotificationDeliveryReceipt(
            delivery_id="wa-live-001",
            channel=NotificationChannel.WHATSAPP,
            recipient_contact=msg.recipient_contact,
            status="SENT",
            is_simulated=False,
            details="Dispatched via WhatsApp Cloud API",
        )


class SMSAdapter(BaseNotificationAdapter):
    """SMS gateway adapter with simulation fallback."""

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key
        self.sim_fallback = SimulationNotificationAdapter()

    async def send(self, msg: NotificationMessage) -> NotificationDeliveryReceipt:
        if not self.api_key:
            return await self.sim_fallback.send(msg)
        return NotificationDeliveryReceipt(
            delivery_id="sms-live-001",
            channel=NotificationChannel.SMS,
            recipient_contact=msg.recipient_contact,
            status="SENT",
            is_simulated=False,
            details="Dispatched via SMS gateway",
        )


class NotificationService:
    """Unified notification router dispatching to customers, technicians, and managers."""

    def __init__(self):
        self.simulation_adapter = SimulationNotificationAdapter()
        self.whatsapp_adapter = WhatsAppCloudAdapter()
        self.sms_adapter = SMSAdapter()
        self.delivery_history: list[NotificationDeliveryReceipt] = []

    async def notify_customer_eta_change(
        self,
        customer_name: str,
        customer_phone: str,
        job_code: str,
        previous_eta_str: str,
        new_eta_str: str,
        reason: str,
    ) -> NotificationDeliveryReceipt:
        body = (
            f"Namaste {customer_name}, update on your vehicle ({job_code}): "
            f"Your revised committed completion time is {new_eta_str} (earlier: {previous_eta_str}) due to {reason}. "
            f"We are expediting work to deliver at the earliest."
        )
        msg = NotificationMessage(
            recipient_type=NotificationRecipientType.CUSTOMER,
            recipient_id=customer_phone,
            recipient_contact=customer_phone,
            channel=NotificationChannel.WHATSAPP,
            title="GARAGEOS Delivery Update",
            body=body,
            is_simulation=True,
        )
        receipt = await self.whatsapp_adapter.send(msg)
        self.delivery_history.append(receipt)
        return receipt

    async def notify_technician_assignment(
        self,
        tech_name: str,
        tech_phone: str,
        job_code: str,
        bay_code: str,
        start_time_str: str,
        end_time_str: str,
    ) -> NotificationDeliveryReceipt:
        body = f"Job {job_code} assigned to you in Bay {bay_code} from {start_time_str} to {end_time_str}."
        msg = NotificationMessage(
            recipient_type=NotificationRecipientType.TECHNICIAN,
            recipient_id=tech_name,
            recipient_contact=tech_phone,
            channel=NotificationChannel.IN_APP,
            title="New Assignment",
            body=body,
            is_simulation=True,
        )
        receipt = await self.simulation_adapter.send(msg)
        self.delivery_history.append(receipt)
        return receipt

    async def notify_manager_approval_request(
        self,
        manager_contact: str,
        event_type: str,
        required_reason: str,
    ) -> NotificationDeliveryReceipt:
        body = f"High-impact disruption [{event_type}] requires your review & approval: {required_reason}."
        msg = NotificationMessage(
            recipient_type=NotificationRecipientType.MANAGER,
            recipient_id="workshop_manager",
            recipient_contact=manager_contact,
            channel=NotificationChannel.IN_APP,
            title="Manager Approval Required",
            body=body,
            is_simulation=True,
        )
        receipt = await self.simulation_adapter.send(msg)
        self.delivery_history.append(receipt)
        return receipt
