import tenacity

class RetryableError(Exception):
    pass

class PermanentError(Exception):
    pass

def extract_retry_after(headers: dict, default_wait: float = 5.0) -> float:
    val = headers.get("retry-after")
    if val is not None and str(val).replace('.', '', 1).isdigit():
        return float(val) + 2.0
    return default_wait

def build_retry_decorator(max_attempts: int = 3, base_wait: float = 2.0):
    return tenacity.retry(
        stop=tenacity.stop_after_attempt(max_attempts),
        wait=tenacity.wait_exponential(multiplier=base_wait, min=base_wait, max=30),
        retry=tenacity.retry_if_exception_type(RetryableError),
        reraise=True
    )
