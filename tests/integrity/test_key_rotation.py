"""A platform can change its signing key while its profile is in the cache (F14, part)."""

from __future__ import annotations

import copy
from typing import Any

from ucp_core import jwk, netguard

from tests.s2.conftest import Pair, create_body


def use_new_key(pair: Pair, publish: bool) -> None:
    key = jwk.ephemeral()
    public = jwk.public_jwk(key)
    pair.client.key, pair.client.kid = key, public["kid"]
    if publish:
        # The cache has the old document, so change a copy and serve the copy.
        new = copy.deepcopy(pair.platform_profile)
        new["signing_keys"] = [public]
        serve(pair, new)


def serve(pair: Pair, profile: dict[str, Any]) -> None:
    def fetcher(url: str) -> tuple[dict[str, Any], dict[str, str]]:
        pair.fetches.append(url)
        return profile, {"cache-control": "public, max-age=300"}

    pair.app.state.gate.resolver.fetcher = fetcher


def test_a_new_published_key_is_accepted_after_one_fetch(pair: Pair) -> None:
    pair.client.create(create_body())
    use_new_key(pair, publish=True)
    assert pair.client.create(create_body()).status == 201
    assert len(pair.fetches) == 2


def test_a_key_that_is_not_published_is_refused_and_causes_one_fetch(pair: Pair) -> None:
    pair.client.create(create_body())
    use_new_key(pair, publish=False)
    answers = [pair.client.create(create_body()) for _ in range(5)]
    assert [(r.status, r.body["code"]) for r in answers] == [(401, "key_not_found")] * 5
    assert len(pair.fetches) == 2  # not one fetch for each bad request


def test_a_failed_fetch_does_not_accept_the_request(pair: Pair) -> None:
    pair.client.create(create_body())
    use_new_key(pair, publish=False)

    def down(url: str) -> tuple[dict[str, Any], dict[str, str]]:
        raise netguard.FetchError("profile_unreachable", "down")

    pair.app.state.gate.resolver.fetcher = down
    r = pair.client.create(create_body())
    assert (r.status, r.body["code"]) == (401, "key_not_found")


def test_a_missing_signature_causes_no_fetch(pair: Pair) -> None:
    pair.client.create(create_body())
    pair.client.sign = False
    assert pair.client.create(create_body()).status == 401
    assert len(pair.fetches) == 1
