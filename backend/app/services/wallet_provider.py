from __future__ import annotations

import json
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import jwt

from app.config import get_settings
from app.models import Cafe, Membership

settings = get_settings()


class WalletUnavailableError(RuntimeError):
    """Raised when the upstream wallet provider fails transiently."""


@dataclass
class WalletResult:
    mode: str
    object_id: str
    class_id: str
    save_url: str
    payload_preview: dict[str, Any]
    note: str


class WalletProvider(ABC):
    """Interface matching the class diagram on page 7."""

    @abstractmethod
    def create_pass(self, membership: Membership, cafe: Cafe) -> WalletResult:
        raise NotImplementedError

    @abstractmethod
    def update_pass(self, membership: Membership, cafe: Cafe) -> WalletResult:
        raise NotImplementedError


class GoogleWalletProvider(WalletProvider):
    """Google Wallet Loyalty pass adapter.

    Operates in live RS256 signed JWT mode when GOOGLE_WALLET_ISSUER_ID and
    GOOGLE_WALLET_SERVICE_ACCOUNT_JSON are provided; otherwise uses a
    structurally accurate sandbox mode so the entire MVP can be evaluated end-to-end.
    """

    def _class_id(self, cafe: Cafe) -> str:
        if cafe.wallet_class_id:
            return cafe.wallet_class_id
        issuer = settings.GOOGLE_WALLET_ISSUER_ID or "3388000000022"
        return f"{issuer}.brewrewards_{cafe.slug.replace('-', '_')}"

    def _object_id(self, membership: Membership, cafe: Cafe) -> str:
        issuer = settings.GOOGLE_WALLET_ISSUER_ID or "3388000000022"
        safe_token = membership.card_token.replace("-", "_")
        return f"{issuer}.{cafe.slug.replace('-', '_')}_{safe_token}"

    def _build_loyalty_object(self, membership: Membership, cafe: Cafe) -> dict[str, Any]:
        class_id = self._class_id(cafe)
        object_id = self._object_id(membership, cafe)
        remaining = max(0, cafe.stamps_required - membership.stamp_balance)
        reward_text = f"Reward ready: {cafe.reward}" if remaining == 0 else f"{remaining} more stamp(s) to {cafe.reward}"

        payload: dict[str, Any] = {
            "id": object_id,
            "classId": class_id,
            "state": "ACTIVE",
            "accountId": membership.card_token,
            "accountName": membership.customer.name,
            "loyaltyPoints": {
                "label": "Stamps",
                "balance": {"int": membership.stamp_balance},
            },
            "secondaryLoyaltyPoints": {
                "label": "Goal",
                "balance": {"int": cafe.stamps_required},
            },
            "barcode": {
                "type": "QR_CODE",
                "value": membership.card_token,
                "alternateText": membership.card_token,
            },
            "textModulesData": [
                {"id": "reward_status", "header": "Reward", "body": reward_text},
                {"id": "cafe_address", "header": "Location", "body": cafe.address or cafe.name},
            ],
        }
        if cafe.latitude is not None and cafe.longitude is not None and membership.nearby_consent:
            payload["locations"] = [
                {"latitude": cafe.latitude, "longitude": cafe.longitude}
            ]
        return payload

    def _maybe_fail(self, cafe: Cafe) -> None:
        if settings.GOOGLE_WALLET_SIMULATE_FAILURE or cafe.simulate_wallet_failure:
            raise WalletUnavailableError("Simulated Google Wallet API outage (503 Service Unavailable)")

    def _build_save_url(self, loyalty_object: dict[str, Any], card_token: str) -> tuple[str, str, str]:
        if settings.GOOGLE_WALLET_ISSUER_ID and settings.GOOGLE_WALLET_SERVICE_ACCOUNT_JSON:
            creds = json.loads(settings.GOOGLE_WALLET_SERVICE_ACCOUNT_JSON)
            claims = {
                "iss": creds["client_email"],
                "aud": "google",
                "typ": "savetowallet",
                "iat": int(time.time()),
                "origins": settings.cors_origin_list,
                "payload": {"loyaltyObjects": [loyalty_object]},
            }
            signed_jwt = jwt.encode(claims, creds["private_key"], algorithm="RS256")
            return (
                f"https://pay.google.com/gp/v/save/{signed_jwt}",
                "google_wallet_live",
                "Signed RS256 Google Wallet Save link generated from configured issuer credentials.",
            )

        sandbox_url = f"{settings.PUBLIC_WEB_URL.rstrip('/')}/card/{card_token}?wallet=preview"
        return (
            sandbox_url,
            "google_wallet_sandbox",
            "Sandbox mode active (no Google Wallet issuer credentials configured). Set GOOGLE_WALLET_ISSUER_ID and GOOGLE_WALLET_SERVICE_ACCOUNT_JSON for live signed JWT passes.",
        )

    def create_pass(self, membership: Membership, cafe: Cafe) -> WalletResult:
        self._maybe_fail(cafe)
        obj = self._build_loyalty_object(membership, cafe)
        save_url, mode, note = self._build_save_url(obj, membership.card_token)
        return WalletResult(
            mode=mode,
            object_id=obj["id"],
            class_id=obj["classId"],
            save_url=save_url,
            payload_preview=obj,
            note=note,
        )

    def update_pass(self, membership: Membership, cafe: Cafe) -> WalletResult:
        self._maybe_fail(cafe)
        obj = self._build_loyalty_object(membership, cafe)
        save_url, mode, note = self._build_save_url(obj, membership.card_token)
        return WalletResult(
            mode=mode,
            object_id=obj["id"],
            class_id=obj["classId"],
            save_url=save_url,
            payload_preview=obj,
            note=note,
        )


class AppleWalletProvider(WalletProvider):
    """Phase 2 placeholder matching class diagram p.7 (Apple Wallet comes after MVP)."""

    def create_pass(self, membership: Membership, cafe: Cafe) -> WalletResult:
        raise NotImplementedError("Apple Wallet passes are planned for Phase 2. iPhone users receive the live Web Card.")

    def update_pass(self, membership: Membership, cafe: Cafe) -> WalletResult:
        raise NotImplementedError("Apple Wallet passes are planned for Phase 2. iPhone users receive the live Web Card.")


def get_wallet_provider(provider_name: str = "google_wallet") -> WalletProvider:
    if provider_name == "apple_wallet":
        return AppleWalletProvider()
    return GoogleWalletProvider()
