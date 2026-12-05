"""Approved OQ19 delta; legacy proposals have no inferred request identity."""


PAIR = "(clientRequestId IS NULL AND requestPayloadHash IS NULL) OR (clientRequestId IS NOT NULL AND requestPayloadHash IS NOT NULL)"
