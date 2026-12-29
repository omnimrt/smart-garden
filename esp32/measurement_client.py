"""One authenticated measurement submission attempt.

The caller owns the payload, retry policy and scheduling. Retry the
same payload, including measurement_id, on a retryable result.
"""

ACCEPTED = "accepted"
RETRY = "retry"
REJECTED = "rejected"


def submit_measurement(http, endpoint, api_key, payload, timeout=10):
    """Return (outcome, HTTP status or None); never log credentials.

    http is an injected MicroPython-compatible HTTP client. The
    timeout is passed to the HTTP implementation; board support and
    actual timeout behavior must be verified before deployment.
    """
    response = None
    status = None
    try:
        response = http.post(
            endpoint,
            json=payload,
            headers={"X-API-Key": api_key},
            timeout=timeout,
        )
        status = response.status_code

        if status in (200, 201):
            try:
                body = response.json()
            except ValueError:
                return RETRY, status

            expected = "created" if status == 201 else "existing"
            if (
                isinstance(body, dict)
                and body.get("status") == expected
                and type(body.get("id")) is int
                and body["id"] > 0
                and isinstance(body.get("recorded_at"), str)
                and body["recorded_at"]
            ):
                return ACCEPTED, status
            # The request may have been stored despite a bad response.
            return RETRY, status

        if status in (408, 429) or 500 <= status <= 599:
            return RETRY, status

        # Auth, validation, conflict and unexpected statuses need
        # investigation instead of blind retry.
        return REJECTED, status
    except OSError:
        # A lost response does not imply the request was not stored.
        return RETRY, status
    finally:
        if response is not None:
            try:
                response.close()
            except OSError:
                pass
