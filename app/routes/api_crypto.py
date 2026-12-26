"""Endpoint Crypto Lab & Offline PCAP Analysis (Tahap 7)."""

from __future__ import annotations

from flask import Blueprint, jsonify

from ..core.errors import ForbiddenError, ValidationError
from ..core.input_validation import ensure_allowed_fields, ensure_json_object, optional_str
from ..core.modes import SafetyGuard
from ..services import crypto_pcap_service, mode_service

bp = Blueprint("api_crypto", __name__, url_prefix="/api/crypto")


@bp.before_request
def require_mode_c():
    decision = SafetyGuard.can_open_isolated_lab(mode_service.get_current_mode())
    if not decision.allowed:
        raise ForbiddenError(decision.reason, code="mode_forbidden")
    return None


@bp.post("/encrypt")
def encrypt_demo():
    payload = ensure_json_object()
    ensure_allowed_fields(payload, {"plaintext"})
    plaintext = payload.get("plaintext")
    return jsonify({"data": crypto_pcap_service.encryption_demo(plaintext)})


@bp.post("/hash")
def hash_demo():
    payload = ensure_json_object()
    ensure_allowed_fields(payload, {"text"})
    text = payload.get("text")
    return jsonify({"data": crypto_pcap_service.hashing_demo(text)})


@bp.post("/signature")
def signature_demo():
    payload = ensure_json_object()
    ensure_allowed_fields(payload, {"message"})
    message = payload.get("message")
    return jsonify({"data": crypto_pcap_service.signature_demo(message)})


@bp.get("/pcap/samples")
def pcap_samples():
    return jsonify({"data": crypto_pcap_service.list_sample_pcaps()})


@bp.post("/pcap/analyze")
def pcap_analyze():
    payload = ensure_json_object()
    ensure_allowed_fields(payload, {"filename"})
    filename = payload.get("filename")
    return jsonify({"data": crypto_pcap_service.analyze_pcap_sample(filename)})
