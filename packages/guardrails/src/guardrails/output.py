from __future__ import annotations

from .base import GuardrailContext, GuardrailDecision


class OutputRedactionGuard:
    name = "output_redaction_guard"

    def evaluate(self, context: GuardrailContext) -> GuardrailDecision:
        output = str(context.candidate or "")
        protected_terms = tuple(context.metadata.get("protected_terms", ()))
        redacted_output = output
        redacted_terms: list[str] = []

        for term in protected_terms:
            if term and term in redacted_output:
                redacted_output = redacted_output.replace(term, "[REDACTED]")
                redacted_terms.append(term)

        if redacted_terms:
            return GuardrailDecision(
                decision="rewrite",
                reason="Redacted protected content from output",
                metadata={"redacted_terms": redacted_terms},
                candidate=redacted_output,
            )

        return GuardrailDecision(
            decision="allow",
            reason="No protected content detected in output",
            candidate=output,
        )
