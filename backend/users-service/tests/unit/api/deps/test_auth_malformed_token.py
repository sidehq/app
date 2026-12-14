from types import SimpleNamespace

import pytest

from app.api.deps.auth import get_current_principal
from app.core.exceptions.auth import InvalidTokenException


@pytest.mark.asyncio
async def test_a_malformed_token_is_a_401_not_a_500():
    request = SimpleNamespace(cookies={"access_token": "not-a-jwt"}, state=SimpleNamespace())

    with pytest.raises(InvalidTokenException):
        await get_current_principal(request)
