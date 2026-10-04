"""WooCommerce REST API key authentication."""
import base64


class WooCommerceAuth:
    """Build the Basic Auth header used by WooCommerce over HTTPS."""

    def __init__(self, consumer_key: str, consumer_secret: str):
        self._consumer_key = consumer_key
        self._consumer_secret = consumer_secret

    def get_auth_header(self) -> dict[str, str]:
        credentials = f"{self._consumer_key}:{self._consumer_secret}".encode("utf-8")
        encoded = base64.b64encode(credentials).decode("ascii")
        return {"Authorization": f"Basic {encoded}"}
