from types import SimpleNamespace

import pytest

from app.api.deps.auth import get_current_principal
from app.core.exceptions.auth import UnauthorizedError


async def test_a_malformed_token_is_a_401_not_a_500():
    request = SimpleNamespace(cookies={"access_token": "not-a-jwt"}, state=SimpleNamespace())

    with pytest.raises(UnauthorizedError):
        await get_current_principal(request)
