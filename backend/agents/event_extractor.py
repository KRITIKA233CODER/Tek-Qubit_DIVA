"""LLM Extractor interfaces and adapters for GARAGEOS Event Intelligence."""

from __future__ import annotations

import abc
import json
import re
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import httpx

from backend.config import get_settings
from backend.schemas.events import (
    DisruptionEventType,
    EventSourceMetadata,
    ExtractedEntityIdentifiers,
    ExtractedEventPayload,
)


class BaseLLMExtractor(abc.ABC):
    """Abstract interface for extracting structured disruption events from raw unstructured text."""

    @abc.abstractmethod
    async def extract(
        self,
        raw_text: str,
        source: EventSourceMetadata,
        reference_time: datetime | None = None,
        context: dict[str, Any] | None = None,
    ) -> ExtractedEventPayload:
        """Extract structured fields from raw text."""
        pass


class MockLLMExtractor(BaseLLMExtractor):
    """Deterministic rule-and-regex-based mock LLM adapter for reliable, repeatable local and CI execution."""

    def __init__(self, force_malformed: bool = False, force_low_confidence: bool = False):
        self.force_malformed = force_malformed
        self.force_low_confidence = force_low_confidence

    async def extract(
        self,
        raw_text: str,
        source: EventSourceMetadata,
        reference_time: datetime | None = None,
        context: dict[str, Any] | None = None,
    ) -> ExtractedEventPayload:
        if self.force_malformed:
            raise ValueError("Malformed LLM response: missing required field 'event_type'")

        text_lower = raw_text.lower()
        settings = get_settings()
        tz = settings.tz
        ref = reference_time or datetime.now(tz)
        if ref.tzinfo is None:
            ref = ref.replace(tzinfo=tz)

        # 1. Event Type Detection
        event_type = DisruptionEventType.URGENT_WALK_IN
        part_keywords = ("pad", "oil", "clutch", "filter", "coolant", "compressor", "brake")
        has_part_keyword = any(k in text_lower for k in part_keywords)
        if "delay" in text_lower or "late" in text_lower or "part" in text_lower or ("come" in text_lower and has_part_keyword) or ("arrive" in text_lower and has_part_keyword):
            event_type = DisruptionEventType.PART_DELAY
        elif "absent" in text_lower or "sick" in text_lower or "unavailable" in text_lower or "leave" in text_lower or "not coming" in text_lower:
            event_type = DisruptionEventType.TECHNICIAN_ABSENCE
        elif "no show" in text_lower or "no-show" in text_lower or "not arrived" in text_lower or "hasn't arrived" in text_lower or "missed" in text_lower:
            event_type = DisruptionEventType.CUSTOMER_NO_SHOW
        elif "overrun" in text_lower or "taking longer" in text_lower or "extended" in text_lower or "extra time" in text_lower:
            event_type = DisruptionEventType.JOB_OVERRUN
        elif "walk-in" in text_lower or "walk in" in text_lower or "immediate" in text_lower or "urgent" in text_lower:
            event_type = DisruptionEventType.URGENT_WALK_IN

        # 2. Extract vehicle registration number (e.g. MH-12-AB-4582, KA-01-MJ-4821, DL 3C 1234)
        reg_match = re.search(r"\b([A-Z]{2}[ -]?[0-9]{1,2}[ -]?[A-Z]{1,3}[ -]?[0-9]{4})\b", raw_text, re.IGNORECASE)
        vehicle_reg = reg_match.group(1).upper().replace(" ", "-") if reg_match else None

        # 3. Extract Job code (e.g. JOB-001)
        job_match = re.search(r"\b(JOB-\d{3,4})\b", raw_text, re.IGNORECASE)
        job_code = job_match.group(1).upper() if job_match else None

        # 4. Extract Technician Name / Code (e.g. Ravi, Rajesh, Suresh, Vikram, Priya, Amit, Karthik, TECH-01)
        tech_name_or_code = None
        tech_code_match = re.search(r"\b(TECH-\d{2})\b", raw_text, re.IGNORECASE)
        if tech_code_match:
            tech_name_or_code = tech_code_match.group(1).upper()
        else:
            names = ["rajesh", "suresh", "vikram", "priya", "amit", "karthik", "ravi", "sharma", "nair"]
            for name in names:
                if re.search(rf"\b{name}\b", text_lower):
                    tech_name_or_code = name.capitalize()
                    break

        # 5. Extract Part SKU or Name (e.g. PRT-BRK-PAD, brake pad, clutch, oil, filter, coolant, compressor)
        part_name_or_sku = None
        part_sku_match = re.search(r"\b(PRT-[A-Z0-9-]+)\b", raw_text, re.IGNORECASE)
        if part_sku_match:
            part_name_or_sku = part_sku_match.group(1).upper()
        else:
            parts = [
                ("brake pad", "PRT-BRK-PAD"),
                ("brake pads", "PRT-BRK-PAD"),
                ("clutch", "PRT-CLU-KIT"),
                ("engine oil", "PRT-OIL-5W30"),
                ("oil filter", "PRT-FLT-OIL"),
                ("coolant", "PRT-EV-COOL"),
                ("compressor", "PRT-AC-COMP"),
                ("camera", "PRT-CAM-SENS"),
                ("control arm", "PRT-SUS-ARM"),
            ]
            for phrase, canonical_sku in parts:
                if phrase in text_lower:
                    part_name_or_sku = canonical_sku
                    break

        # 6. Extract duration or delay in minutes
        eta_or_duration_minutes = None
        duration_match = re.search(r"(\d+)\s*(?:mins?|minutes?)", text_lower)
        hours_match = re.search(r"(\d+)\s*(?:hrs?|hours?)", text_lower)
        if duration_match:
            eta_or_duration_minutes = int(duration_match.group(1))
        elif hours_match:
            eta_or_duration_minutes = int(hours_match.group(1)) * 60

        # 7. Extract specific time (e.g. 12:45, 10 AM, 15:30)
        time_match = re.search(r"\b(\d{1,2}):(\d{2})\b", raw_text)
        time_am_pm_match = re.search(r"\b(\d{1,2})\s*(am|pm)\b", text_lower)
        effective_time = None
        if time_match:
            hour = int(time_match.group(1))
            minute = int(time_match.group(2))
            effective_time = ref.replace(hour=hour, minute=minute, second=0, microsecond=0)
        elif time_am_pm_match:
            hour = int(time_am_pm_match.group(1))
            meridiem = time_am_pm_match.group(2)
            if meridiem == "pm" and hour < 12:
                hour += 12
            elif meridiem == "am" and hour == 12:
                hour = 0
            effective_time = ref.replace(hour=hour, minute=0, second=0, microsecond=0)

        missing_fields = []
        if event_type == DisruptionEventType.PART_DELAY:
            if not part_name_or_sku:
                missing_fields.append("part_sku_or_name")
            if not eta_or_duration_minutes and not effective_time:
                missing_fields.append("eta_or_duration_minutes")
        elif event_type == DisruptionEventType.TECHNICIAN_ABSENCE:
            if not tech_name_or_code:
                missing_fields.append("technician_name_or_code")
        elif event_type in (DisruptionEventType.CUSTOMER_NO_SHOW, DisruptionEventType.JOB_OVERRUN):
            if not vehicle_reg and not job_code:
                missing_fields.append("vehicle_registration_or_job_code")

        confidence = 0.4 if self.force_low_confidence else (0.92 if not missing_fields else 0.75)
        requires_confirmation = len(missing_fields) > 0 or confidence < 0.85

        entities = ExtractedEntityIdentifiers(
            vehicle_registration=vehicle_reg,
            job_code=job_code,
            technician_name_or_code=tech_name_or_code,
            part_sku_or_name=part_name_or_sku,
        )

        return ExtractedEventPayload(
            event_type=event_type,
            affected_entities=entities,
            event_time=ref,
            effective_time=effective_time,
            eta_or_duration_minutes=eta_or_duration_minutes,
            source=source,
            extracted_facts={
                "raw_text": raw_text,
                "detected_entities": entities.model_dump(exclude_none=True),
            },
            missing_fields=missing_fields,
            confidence=confidence,
            uncertainty_notes=["Rule-based mock parser extracted candidates."] if missing_fields else [],
            requires_confirmation=requires_confirmation,
        )


class OpenAICompatibleLLMExtractor(BaseLLMExtractor):
    """Real provider adapter behind the BaseLLMExtractor interface using OpenAI-compatible JSON schema mode."""

    def __init__(self, api_key: str, base_url: str = "https://api.openai.com/v1", model: str = "gpt-4o-mini", timeout: float = 20.0):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    async def extract(
        self,
        raw_text: str,
        source: EventSourceMetadata,
        reference_time: datetime | None = None,
        context: dict[str, Any] | None = None,
    ) -> ExtractedEventPayload:
        settings = get_settings()
        ref = reference_time or datetime.now(settings.tz)
        system_prompt = (
            "You are the GARAGEOS Event Intelligence Agent. Extract structured information from raw messages "
            "into the exact JSON schema provided. "
            "Supported event types: PART_DELAY, TECHNICIAN_ABSENCE, CUSTOMER_NO_SHOW, URGENT_WALK_IN, JOB_OVERRUN. "
            f"The reference current time is: {ref.isoformat()} in timezone Asia/Kolkata. "
            "Do NOT modify schedules or make optimization decisions."
        )

        json_schema = ExtractedEventPayload.model_json_schema()

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Message: {raw_text}\nSource: {source.model_dump_json()}"},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "extracted_event_payload",
                    "schema": json_schema,
                    "strict": True,
                },
            },
            "temperature": 0.0,
        }

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
            content = data["choices"][0]["message"]["content"]
            parsed_json = json.loads(content)
            return ExtractedEventPayload.model_validate(parsed_json)


def get_llm_extractor() -> BaseLLMExtractor:
    """Factory creating the configured LLM extractor adapter."""
    settings = get_settings()
    if settings.llm_provider.lower() in ("openai", "real") and settings.llm_api_key:
        return OpenAICompatibleLLMExtractor(
            api_key=settings.llm_api_key,
            base_url=settings.llm_base_url,
            model=settings.llm_model,
            timeout=settings.llm_timeout_seconds,
        )
    return MockLLMExtractor()
