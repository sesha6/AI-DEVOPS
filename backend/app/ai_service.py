import json
import logging
from typing import Any

from .config import settings

logger = logging.getLogger(__name__)

ALLOWED_CATEGORIES = {"VPN / Authentication", "Network", "Laptop / Hardware", "Access Request", "Application", "Other"}
ALLOWED_PRIORITIES = {"Low", "Medium", "High", "Critical"}


def analyze_with_demo_rules(title: str, description: str) -> dict[str, Any]:
    """Predictable offline demonstration; this is NOT a generative AI model."""
    text = f"{title} {description}".lower()
    if any(word in text for word in ("vpn", "authentication", "password", "login", "mfa")):
        category = "VPN / Authentication"
        steps = [
            "Confirm the username and password work in the company identity portal.",
            "Check whether the account is locked or MFA approval is pending.",
            "Disconnect and reconnect the VPN client, then capture the exact error and timestamp.",
        ]
    elif any(word in text for word in ("wifi", "network", "dns", "internet", "connectivity")):
        category = "Network"
        steps = [
            "Check whether the issue affects one device or multiple users.",
            "Verify network connectivity and DNS resolution.",
            "Capture relevant client-side diagnostics before escalating to the network team.",
        ]
    elif any(word in text for word in ("laptop", "keyboard", "battery", "screen", "hardware")):
        category = "Laptop / Hardware"
        steps = [
            "Record the device asset tag and operating-system version.",
            "Check power, peripheral connections and recent hardware changes.",
            "Run approved device diagnostics and attach the results to the ticket.",
        ]
    elif any(word in text for word in ("access", "permission", "role", "group", "grant")):
        category = "Access Request"
        steps = [
            "Confirm the business application and exact permission required.",
            "Verify manager or application-owner approval before changing access.",
            "Follow the organisation's access-request and audit process.",
        ]
    elif any(word in text for word in ("application", "app", "error", "crash", "portal")):
        category = "Application"
        steps = [
            "Capture the application name, error message and time of occurrence.",
            "Check whether other users experience the same issue.",
            "Review application health and recent deployment or configuration changes.",
        ]
    else:
        category = "Other"
        steps = [
            "Collect the exact error, timestamp and steps to reproduce the issue.",
            "Check whether the issue is isolated or affects other users.",
            "Route the ticket to the relevant support queue after initial triage.",
        ]

    severity_text = f"{title} {description}".lower()
    if any(word in severity_text for word in ("production outage", "all users", "business critical", "security breach")):
        priority = "Critical"
    elif any(word in severity_text for word in ("blocked", "cannot work", "multiple users", "outage")):
        priority = "High"
    elif any(word in severity_text for word in ("minor", "slow", "intermittent")):
        priority = "Low"
    else:
        priority = "Medium"

    summary = description.strip().replace("\n", " ")
    if len(summary) > 180:
        summary = summary[:177].rstrip() + "..."
    return {
        "summary": f"{category} issue: {summary}",
        "category": category,
        "priority": priority,
        "suggested_steps": steps,
        "provider": "demo-rules (offline; not generative AI)",
    }


def _extract_json(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end < start:
        raise ValueError("AI response did not contain a JSON object")
    value = json.loads(cleaned[start : end + 1])
    if not isinstance(value, dict):
        raise ValueError("AI response JSON must be an object")
    return value


def analyze_ticket(title: str, description: str) -> dict[str, Any]:
    if not settings.openai_api_key:
        return analyze_with_demo_rules(title, description)

    try:
        from openai import OpenAI
    except ImportError as exc:
        raise RuntimeError("Install backend requirements to enable the OpenAI integration.") from exc

    client = OpenAI(api_key=settings.openai_api_key)
    prompt = f"""You are an IT service-desk triage assistant. Analyse the ticket below.
Return ONLY a JSON object with exactly these keys:
- summary: concise technical summary (string)
- category: one of {sorted(ALLOWED_CATEGORIES)}
- priority: one of {sorted(ALLOWED_PRIORITIES)}
- suggested_steps: array of 3 to 5 safe, practical troubleshooting steps (strings)
Do not claim that you performed an action. Never suggest bypassing access controls or security policy.

Ticket title: {title}
Ticket description: {description}
"""
    try:
        response = client.responses.create(model=settings.openai_model, input=prompt)
        result = _extract_json(response.output_text)
        category = result.get("category")
        priority = result.get("priority")
        steps = result.get("suggested_steps")
        summary = result.get("summary")
        if category not in ALLOWED_CATEGORIES:
            category = "Other"
        if priority not in ALLOWED_PRIORITIES:
            priority = "Medium"
        if not isinstance(steps, list) or not steps:
            steps = ["Collect diagnostics and route the ticket to the relevant support queue."]
        steps = [str(step)[:400] for step in steps[:5]]
        if not isinstance(summary, str) or not summary.strip():
            summary = f"{category} issue requiring support triage."
        return {
            "summary": summary[:1000],
            "category": category,
            "priority": priority,
            "suggested_steps": steps,
            "provider": f"OpenAI Responses API ({settings.openai_model})",
        }
    except Exception as exc:
        logger.exception("AI ticket analysis failed")
        # Do not silently downgrade to demo output: callers should know the AI call failed.
        raise RuntimeError("AI analysis failed. Check API key, model access and API connectivity.") from exc
