"""The HTTP API under /v1. Every call but the first two needs a key."""

from ipaddress import IPv6Address, ip_address
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials as Sent
from fastapi.security import HTTPBearer

from ..problem import Problem

# Shows "Authorize" at /docs. Without a key, signed_in gives the clearer error.
BEARER = HTTPBearer(auto_error=False, description="Your Praman key, such as pk_...")


def visitor(request: Request) -> str:
    """The network address. Of a long one only the first half, because one home has all the rest."""
    host = request.client.host if request.client else ""
    try:
        address = ip_address(host)
    except ValueError:  # not a network address, as in the tests
        return host
    return address.exploded[:19] if isinstance(address, IPv6Address) else host


def signed_in(request: Request, sent: Annotated[Sent | None, Depends(BEARER)]) -> dict:
    secret = sent.credentials.strip() if sent else ""
    key = request.app.state.engine.store.keys.find(secret)
    if not key:
        raise Problem(401, "This key is not known. Send it as: Authorization: Bearer YOUR_KEY")
    return key


def owner(key: Annotated[dict, Depends(signed_in)]) -> dict:
    if key["read_only"]:
        raise Problem(403, "The sample can't be changed. Create your own key, it's free.")
    return key


Visitor = Annotated[str, Depends(visitor)]
Key = Annotated[dict, Depends(signed_in)]  # may read and ask
Owner = Annotated[dict, Depends(owner)]  # may also change things
