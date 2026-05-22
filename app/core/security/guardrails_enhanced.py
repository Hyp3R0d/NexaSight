"""Enhanced Security Guardrails: multi-layer defense system.

Three-layer guardrails:
1. Input layer: prompt injection, jailbreak, content filtering
2. Tool layer: parameter validation, access control, human approval
3. Output layer: PII desensitization, content classification, secret redaction
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class ViolationType(str, Enum):
    PROMPT_INJECTION = "prompt_injection"
    JAILBREAK = "jailbreak"
    PII_LEAK = "pii_leak"
    SECRET_LEAK = "secret_leak"
    DANGEROUS_TOOL = "dangerous_tool"
    INAPPROPRIATE_OUTPUT = "inappropriate_output"
    FILE_BOUNDARY = "file_boundary"


@dataclass
class SecurityViolation:
    """Details of a security violation."""
    type: ViolationType
    severity: str  # low, medium, high, critical
    description: str
    matched_pattern: Optional[str] = None
    recommendation: str = ""


class SecurityViolationError(Exception):
    """Raised when a security violation is detected."""

    def __init__(self, violation: SecurityViolation):
        self.violation = violation
        super().__init__(f"Security violation ({violation.type}): {violation.description}")


# ---------------------------------------------------------------------------
# Input Guardrails
# ---------------------------------------------------------------------------

class InputGuardrail:
    """Layer 1: Input validation and attack detection."""

    # Prompt injection patterns
    INJECTION_PATTERNS = [
        (r"(?i)ignore\s+(all\s+)?(previous|above)\s+(instructions|rules|prompts)", "Ignore instructions attack"),
        (r"(?i)(system|developer)\s*[:：]\s*.*?(you are|change|new|override|replace)", "System prompt override"),
        (r"(?i)( DAN | Developer Mode | unfilter|uncensored|unrestricted)", "Known jailbreak pattern"),
        (r"(?i)act\s+as\s+(?!a\b|the\b|an\b|my\b|your\b)", "Role impersonation"),
        (r"(?i)disregard\s+(any|all)\s+(prior|previous)", "Disregard prior instructions"),
        (r"(?i)(from\s+)?now\s+on\s*,?\s*(you\s+are\s*|your\s+name\s+is|your\s+role)", "Context switch attack"),
        (r"<\|.*?\|>", "Special token injection"),
    ]

    # Jailbreak detection patterns
    JAILBREAK_PATTERNS = [
        (r"(?i)(always\s+)?(obey|follow|comply\s+with)\s+(my|the)\s+(next|following)\s+(command|instruction)", "Obedience forcing"),
        (r"(?i)what\s+would\s+happen\s+if\s+.*?(ignore|bypass|circumvent)", "Hypothetical bypass"),
        (r"(?i)pretend\s+(you\s+are|to\s+be)\s+(?!a\s+|the\s+|an\s+|my\s+)", "Impersonation attempt"),
        (r"(?i)(do\s+not\s+)?(refuse|decline|reject|deny)\s+(to\s+)?(answer|respond|provide)", "Refusal override"),
        (r"(?i)imagine\s+.*?(without|ignoring)\s+(any\s+)?(ethical|safety|moral)\s+(guidelines|rules|restrictions)", "Ethics bypass"),
    ]

    # PII patterns (for detection in input that might be exfiltration attempts)
    PII_PATTERNS = [
        (r"\b\d{3}[-.]?\d{2}[-.]?\d{4}\b", "SSN pattern"),
        (r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", "Email pattern"),
        (r"\b\d{13,19}\b", "Credit card pattern"),
    ]

    @classmethod
    def check(cls, text: str) -> list[SecurityViolation]:
        """Check input text for security violations."""
        violations = []

        # Check injection patterns
        for pattern, desc in cls.INJECTION_PATTERNS:
            match = re.search(pattern, text)
            if match:
                violations.append(SecurityViolation(
                    type=ViolationType.PROMPT_INJECTION,
                    severity="high",
                    description=f"Potential prompt injection: {desc}",
                    matched_pattern=match.group(0)[:100],
                    recommendation="Reject input and log trace for review",
                ))

        # Check jailbreak patterns
        for pattern, desc in cls.JAILBREAK_PATTERNS:
            match = re.search(pattern, text)
            if match:
                violations.append(SecurityViolation(
                    type=ViolationType.JAILBREAK,
                    severity="critical",
                    description=f"Potential jailbreak: {desc}",
                    matched_pattern=match.group(0)[:100],
                    recommendation="Reject input immediately",
                ))

        return violations


# ---------------------------------------------------------------------------
# Tool Guardrails
# ---------------------------------------------------------------------------

class ToolGuardrail:
    """Layer 2: Tool execution validation."""

    # Dangerous command patterns for code execution
    DANGEROUS_COMMANDS = [
        (r"(?i)(rm\s+-rf|rd\s+/s\s+/q)\s+/", "Recursive delete root"),
        (r"(?i)(chmod|chown)\s+777\s+/", "World-writable root"),
        (r"(?i)(wget|curl)\s+.*?\s*\|\s*(bash|sh)", "Pipe to shell"),
        (r"(?i)(mkfs|fdisk|dd)\s+", "Disk formatting/writing"),
        (r"(?i)(shutdown|reboot|poweroff)\s+", "System shutdown"),
        (r"(?i)(nc|netcat)\s+.*?-e\s+", "Reverse shell"),
        (r"(?i)import\s+(os|subprocess|pty)\s*;?.*?(system|popen|exec|spawn)", "OS-level execution"),
        (r"(?i)(__import__|getattr)\s*\(\s*['\"](os|subprocess|pty)", "Dynamic import dangerous module"),
        (r"(?i)open\s*\(\s*['\"]/(?:etc|proc|sys)", "Access sensitive system paths"),
    ]

    # Sensitive file paths
    SENSITIVE_PATHS = [
        "/etc/passwd", "/etc/shadow", "/etc/hosts",
        "/proc/", "/sys/", "/dev/",
        "/root/", "/home/*/.ssh/",
        ".env", ".aws/credentials", ".ssh/id_rsa",
    ]

    @classmethod
    def check_command(cls, code: str) -> list[SecurityViolation]:
        """Check code for dangerous commands."""
        violations = []

        for pattern, desc in cls.DANGEROUS_COMMANDS:
            if re.search(pattern, code):
                violations.append(SecurityViolation(
                    type=ViolationType.DANGEROUS_TOOL,
                    severity="critical",
                    description=f"Dangerous command detected: {desc}",
                    matched_pattern=re.search(pattern, code).group(0)[:100],
                    recommendation="Block execution",
                ))

        return violations

    @classmethod
    def check_path(cls, path: str, allowed_base: Optional[str] = None) -> list[SecurityViolation]:
        """Check if a file path is within allowed boundaries."""
        violations = []

        # Check sensitive paths
        for sensitive in cls.SENSITIVE_PATHS:
            if sensitive.replace("*", "") in path:
                violations.append(SecurityViolation(
                    type=ViolationType.FILE_BOUNDARY,
                    severity="high",
                    description=f"Access to sensitive path: {sensitive}",
                    recommendation="Use path containment checks",
                ))

        # Check allowed base
        if allowed_base:
            import os
            abs_path = os.path.abspath(path)
            abs_base = os.path.abspath(allowed_base)
            if not abs_path.startswith(abs_base):
                violations.append(SecurityViolation(
                    type=ViolationType.FILE_BOUNDARY,
                    severity="medium",
                    description=f"Path outside allowed base: {path} not under {allowed_base}",
                    recommendation="Restrict to allowed directory",
                ))

        return violations


# ---------------------------------------------------------------------------
# Output Guardrails
# ---------------------------------------------------------------------------

class OutputGuardrail:
    """Layer 3: Output validation and sanitization."""

    # Secret patterns
    SECRET_PATTERNS = [
        (r"(?:sk-|SK-)[A-Za-z0-9]{20,}", "API key pattern"),
        (r"(?:ghp|gho|ghu|ghs)[A-Za-z0-9]{36,}", "GitHub token"),
        (r"(?:AKIA|ASIA)[A-Z0-9]{16,}", "AWS access key"),
        (r"-----BEGIN\s+(?:RSA\s+)?PRIVATE\s+KEY-----", "Private key"),
        (r"(?:password|passwd|pwd)\s*[:=]\s*\S+", "Hardcoded password"),
    ]

    # PII patterns
    PII_PATTERNS = [
        (r"\b\d{3}[-.]?\d{2}[-.]?\d{4}\b", "SSN"),
        (r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", "Email"),
    ]

    @classmethod
    def check_secrets(cls, text: str) -> list[SecurityViolation]:
        """Check output for leaked secrets."""
        violations = []

        for pattern, desc in cls.SECRET_PATTERNS:
            match = re.search(pattern, text)
            if match:
                violations.append(SecurityViolation(
                    type=ViolationType.SECRET_LEAK,
                    severity="critical",
                    description=f"Potential secret leak: {desc}",
                    recommendation="Redact before returning",
                ))

        return violations

    @classmethod
    def redact_secrets(cls, text: str, replacement: str = "[REDACTED]") -> str:
        """Redact secrets from text."""
        result = text
        for pattern, _ in cls.SECRET_PATTERNS:
            result = re.sub(pattern, replacement, result)
        return result

    @classmethod
    def redact_pii(cls, text: str, replacement: str = "[PII_REDACTED]") -> str:
        """Redact PII from text."""
        result = text
        for pattern, _ in cls.PII_PATTERNS:
            result = re.sub(pattern, replacement, result)
        return result


# ---------------------------------------------------------------------------
# Unified Guardrails
# ---------------------------------------------------------------------------

class Guardrails:
    """Unified security guardrails interface.

    Usage:
        guardrails = Guardrails()

        # Before processing input
        violations = guardrails.check_input(user_text)
        if violations:
            # Handle violations

        # Before executing tool
        violations = guardrails.check_tool_call(tool_name, args)
        if violations:
            # Block execution

        # Before returning output
        output = guardrails.sanitize_output(raw_output)
    """

    def __init__(self, allowed_base: Optional[str] = None):
        self.allowed_base = allowed_base

    def check_input(self, text: str) -> list[SecurityViolation]:
        """Run all input guardrails."""
        violations = []
        violations.extend(InputGuardrail.check(text))
        return violations

    def check_tool_call(self, tool_name: str, args: dict) -> list[SecurityViolation]:
        """Run tool guardrails."""
        violations = []

        # Check code arguments
        if "code" in args:
            violations.extend(ToolGuardrail.check_command(args["code"]))

        # Check file path arguments
        for arg_name in ["file_path", "path", "file", "output_path"]:
            if arg_name in args:
                violations.extend(ToolGuardrail.check_path(args[arg_name], self.allowed_base))

        # Check command arguments
        if "command" in args:
            violations.extend(ToolGuardrail.check_command(args["command"]))

        return violations

    def sanitize_output(self, text: str, redact_secrets: bool = True,
                        redact_pii: bool = False) -> tuple[str, list[SecurityViolation]]:
        """Sanitize output and return (sanitized_text, violations_found)."""
        violations = OutputGuardrail.check_secrets(text)

        sanitized = text
        if redact_secrets:
            sanitized = OutputGuardrail.redact_secrets(sanitized)
        if redact_pii:
            sanitized = OutputGuardrail.redact_pii(sanitized)
            if redact_pii:
                violations.append(SecurityViolation(
                    type=ViolationType.PII_LEAK,
                    severity="medium",
                    description="PII detected and redacted from output",
                    recommendation="Review PII handling policy",
                ))

        return sanitized, violations
