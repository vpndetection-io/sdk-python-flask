"""The extension, through a real Flask request cycle, plus the shared corpus.

A test client connects from ``127.0.0.1``, which is a bogon and is answered locally
without a request. Anything that needs a served answer therefore has to arrive wearing
a public address, through a selector.
"""

from __future__ import annotations

import asyncio
import json
import os
import pathlib
import socket
import threading
from typing import Any

import httpx
import pytest
import vpndetection
from flask import Flask, Response, jsonify
from vpndetection import VPNDetection as Client
from werkzeug.exceptions import Forbidden
from werkzeug.serving import make_server
from werkzeug.wrappers import Response as BaseResponse

from vpndetection_flask import (
    VPNDetection,
    block_if,
    default_ip_selector,
    header_ip_selector,
    lookup,
    xff_ip_selector,
)

PUBLIC_IP = "45.83.91.1"
CORPUS = json.loads(
    (pathlib.Path(__file__).parent.parent / "testdata/testdata.json").read_text()
)
MIDDLEWARE = CORPUS["middleware"]


def serving(
    body: dict[str, Any], *, status: int = 200, headers: dict[str, str] | None = None
) -> Client:
    """A client whose every answer is ``body``, recording what it was asked about."""

    def handle(request: httpx.Request) -> httpx.Response:
        ip = request.url.path.lstrip("/")
        asked.append(ip)
        return httpx.Response(status, json={"ip": ip, **body}, headers=headers)

    asked: list[str] = []
    client = Client(cache=False, retries=0, transport=httpx.MockTransport(handle))
    client.asked = asked  # type: ignore[attr-defined]
    return client


def describe() -> Any:
    found = lookup()
    return jsonify(
        {
            "ip": found.ip if found else None,
            "is_vpn": found.result.is_vpn if found and found.result else None,
            "is_bogon": found.result.is_bogon if found and found.result else None,
            "error": type(found.error).__name__ if found and found.error else None,
            "error_kind": found.error.kind if found and found.error else None,  # type: ignore[attr-defined]
            "has_result": bool(found and found.result is not None),
            "attached": found is not None,
            "crawler": found.crawler if found else None,
            "verdict": found.result.user_agent.verdict
            if found and found.result and found.result.user_agent
            else None,
        }
    )


def app_with(*, guard: dict[str, Any] | None = None, **options: Any) -> Flask:
    """An app with the extension, whose ``/guarded`` view carries ``block_if(**guard)``."""
    app = Flask(__name__)
    VPNDetection(app, **options)
    app.route("/", endpoint="index")(describe)
    app.route("/guarded", endpoint="guarded")(
        block_if(**(guard or {"condition": {"is_vpn": True}}))(describe)
    )
    return app


def get(
    app: Flask, headers: dict[str, str] | None = None, url: str = "/"
) -> tuple[int, dict[str, Any]]:
    response = app.test_client().get(url, headers=headers or {})
    return response.status_code, response.get_json()


def fixed_ip(_request: Any) -> str:
    return PUBLIC_IP


def assert_attached(case: dict[str, Any], body: dict[str, Any], client: Any, ip: str) -> None:
    """The extension looked ``ip`` up and attached the answer: a case expecting no block
    passes with the extension removed unless this holds."""
    assert body["attached"] is True and body["ip"] == ip, case["why"]
    assert body["error"] is None, case["why"]
    if "bogon" in case:
        assert body["is_bogon"] is True and client.asked == [], case["why"]
    else:
        assert body["has_result"] is True and client.asked == [ip], case["why"]


def test_enriches_the_request_and_leaves_the_decision_to_the_app() -> None:
    client = serving({"is_vpn": True, "vpn": {"provider": "nordvpn"}})
    status, body = get(app_with(client=client, ip_selector=fixed_ip))
    assert status == 200
    assert body["attached"] is True and body["is_vpn"] is True and body["ip"] == PUBLIC_IP
    assert client.asked == [PUBLIC_IP]


def test_blocks_when_the_condition_matches_and_the_view_never_runs() -> None:
    vpn = serving({"is_vpn": True, "vpn": {"provider": "nordvpn"}})
    status, body = get(
        app_with(client=vpn, ip_selector=fixed_ip, block_condition={"is_vpn": True})
    )
    assert status == 403
    assert body == {"error": "access denied"}

    clean = serving({"is_vpn": False, "vpn": {}})
    status, _ = get(
        app_with(client=clean, ip_selector=fixed_ip, block_condition={"is_vpn": True})
    )
    assert status == 200


@pytest.mark.parametrize("condition", [{"is_bot": True}, {"bot": {"verified": True}}])
def test_a_condition_on_a_bot_blocks_a_bot_and_passes_the_rest(
    condition: dict[str, Any],
) -> None:
    for is_bot, bot in ((True, {"provider": "google", "verified": True}), (False, {})):
        served = serving({"is_vpn": False, "is_bot": is_bot, "bot": bot})
        status, _ = get(
            app_with(client=served, ip_selector=fixed_ip, block_condition=condition)
        )
        assert status == (403 if is_bot else 200), f"{condition} against is_bot {is_bot}"
        assert served.asked == [PUBLIC_IP]


ASN = {
    "asn": 9009,
    "name": "M247 Europe SRL",
    "domain": "m247global.com",
    "prefix": "146.70.116.0/24",
    "country": "US",
    "rpki_status": "valid",
}


def test_an_answer_without_the_asn_type_is_read_and_a_condition_on_it_never_matches() -> None:
    warnings: list[str] = []
    keyless = serving({"is_vpn": True, "asn": ASN})
    status, body = get(
        app_with(
            client=keyless,
            ip_selector=fixed_ip,
            block_condition={"asn": {"type": "hosting"}},
            on_warn=warnings.append,
        )
    )
    assert status == 200
    assert body["error"] is None and body["is_vpn"] is True, "the answer was read and attached"
    reported = [w for w in warnings if "does not include" in w]
    assert len(reported) == 1 and "asn.type" in reported[0]

    paid = serving({"is_vpn": True, "asn": {**ASN, "type": "hosting"}})
    status, _ = get(
        app_with(
            client=paid, ip_selector=fixed_ip, block_condition={"asn": {"type": "hosting"}}
        )
    )
    assert status == 403, "the same condition blocks an answer that carries the type"


def test_an_answer_without_is_vpn_is_read_and_a_condition_on_it_never_matches() -> None:
    """The basics have no ``is_vpn``: read, attached as ``None``, and a condition on it is a
    plan gap, never a block. (An answer with ``cap_reached`` true raises instead.)"""
    warnings: list[str] = []
    basics = serving({"is_relay": False, "is_tor": False, "asn": ASN})
    status, body = get(
        app_with(
            client=basics,
            ip_selector=fixed_ip,
            block_condition={"is_vpn": True},
            on_warn=warnings.append,
        )
    )
    assert status == 200
    assert body["error"] is None and body["has_result"] is True, (
        "the answer was read and attached"
    )
    assert body["is_vpn"] is None, "absent, never false"
    reported = [w for w in warnings if "does not include" in w]
    assert len(reported) == 1 and "is_vpn" in reported[0]

    full = serving({"is_vpn": True, "asn": {**ASN, "type": "hosting"}})
    status, _ = get(
        app_with(client=full, ip_selector=fixed_ip, block_condition={"is_vpn": True})
    )
    assert status == 403, "the same condition blocks an answer that carries it"


def test_a_condition_reaches_the_evidence_fields() -> None:
    nord = serving({"is_vpn": True, "vpn": {"provider": "nordvpn"}})
    status, _ = get(
        app_with(
            client=nord, ip_selector=fixed_ip, block_condition={"vpn": {"provider": "mullvad"}}
        )
    )
    assert status == 200, "a different provider must not match"

    mullvad = serving({"is_vpn": True, "vpn": {"provider": "MULLVAD"}})
    status, _ = get(
        app_with(
            client=mullvad,
            ip_selector=fixed_ip,
            block_condition={"vpn": {"provider": "mullvad"}},
        )
    )
    assert status == 403, "a provider must compare without case"


def test_on_blocked_replaces_the_refusal() -> None:
    client = serving({"is_vpn": True, "vpn": {"provider": "nordvpn"}})
    app = app_with(
        client=client,
        ip_selector=fixed_ip,
        block_condition={"is_vpn": True},
        on_blocked=lambda found: (jsonify({"why": found.result.vpn.provider}), 451),
    )
    response = app.test_client().get("/")
    assert response.status_code == 451
    assert response.get_json() == {"why": "nordvpn"}


def test_skip_leaves_the_request_untouched() -> None:
    client = serving({"is_vpn": True})
    app = app_with(
        client=client,
        ip_selector=fixed_ip,
        block_condition={"is_vpn": True},
        skip=lambda request: request.path == "/",
    )
    app.route("/judged", endpoint="judged")(describe)
    status, body = get(app)
    assert status == 200 and body["attached"] is False
    assert client.asked == []
    # A path it does not claim is judged, so this fails with the middleware taken out.
    assert get(app, url="/judged")[0] == 403
    assert client.asked == [PUBLIC_IP]


def test_a_failing_lookup_lets_the_visitor_through() -> None:
    failing = serving({"error": "boom"}, status=500)
    status, body = get(
        app_with(client=failing, ip_selector=fixed_ip, block_condition={"is_vpn": True})
    )
    assert status == 200
    assert body["error"] == "VPNDetectionError"


# A capped lookup is a failed one: the base SDK raises quota_exceeded for an answer with
# cap_reached true, so the extension attaches no answer, evaluates no condition, lets the
# request through unless fail_closed, and logs it at error level at most once a minute.
CAPPED = MIDDLEWARE["capped"]


def capped() -> Client:
    return serving({name: value for name, value in CAPPED["body"].items() if name != "ip"})


def test_a_capped_lookup_fails_open_with_nothing_attached_and_no_condition_evaluated() -> None:
    warnings: list[str] = []
    status, body = get(
        app_with(
            client=capped(),
            ip_selector=fixed_ip,
            block_condition=CAPPED["condition"],
            on_warn=warnings.append,
        )
    )
    assert status == 200, "it fails open"
    assert body["attached"] is True and body["has_result"] is False, "nothing attached"
    assert body["error_kind"] == "quota_exceeded"
    assert warnings == [], (
        "the condition on is_vpn was not evaluated, so no plan gap is reported"
    )


def test_a_capped_lookup_is_refused_under_fail_closed() -> None:
    status, body = get(
        app_with(
            client=capped(),
            ip_selector=fixed_ip,
            block_condition=CAPPED["condition"],
            fail_closed=True,
        )
    )
    assert status == 403
    assert body == {"error": "access denied"}


def test_a_capped_lookup_logs_at_error_level_naming_quota_exceeded_once_a_minute(
    caplog: pytest.LogCaptureFixture,
) -> None:
    app = app_with(client=capped(), ip_selector=fixed_ip, block_condition=CAPPED["condition"])
    with caplog.at_level("DEBUG", logger="vpndetection"):
        for _ in range(3):
            get(app)
    assert [record.levelname for record in caplog.records] == ["ERROR"], (
        "three requests, one line"
    )
    assert "quota_exceeded" in caplog.records[0].getMessage()


def test_a_view_check_judges_a_capped_lookup_as_a_failed_one() -> None:
    options = {"client": capped(), "ip_selector": fixed_ip}
    assert get(app_with(**options), url="/guarded")[0] == 200
    closed = app_with(guard={"condition": {"is_vpn": True}, "fail_closed": True}, **options)
    assert get(closed, url="/guarded")[0] == 403


# A key past its quota is refused with a 429 quota_exceeded and no answer (corpus
# `middleware.quotaSpent`). The extension treats it as the capped lookup above: nothing attached,
# the request passes unless fail_closed refuses it, and the same error line is logged at most once
# a minute.
QUOTA_SPENT = MIDDLEWARE["quotaSpent"]


def spent() -> Client:
    return serving(
        QUOTA_SPENT["body"], status=QUOTA_SPENT["status"], headers=QUOTA_SPENT["headers"]
    )


def test_a_spent_quota_fails_open_with_nothing_attached_and_no_condition_evaluated() -> None:
    warnings: list[str] = []
    status, body = get(
        app_with(
            client=spent(),
            ip_selector=fixed_ip,
            block_condition=QUOTA_SPENT["condition"],
            on_warn=warnings.append,
        )
    )
    assert status == 200, "it fails open"
    assert body["attached"] is True and body["has_result"] is False, "nothing attached"
    assert body["error_kind"] == "quota_exceeded"
    assert warnings == [], (
        "the condition on is_vpn was not evaluated, so no plan gap is reported"
    )


def test_a_spent_quota_is_refused_under_fail_closed() -> None:
    status, body = get(
        app_with(
            client=spent(),
            ip_selector=fixed_ip,
            block_condition=QUOTA_SPENT["condition"],
            fail_closed=True,
        )
    )
    assert status == 403
    assert body == {"error": "access denied"}


def test_a_spent_quota_logs_at_error_level_naming_quota_exceeded_once_a_minute(
    caplog: pytest.LogCaptureFixture,
) -> None:
    app = app_with(
        client=spent(), ip_selector=fixed_ip, block_condition=QUOTA_SPENT["condition"]
    )
    with caplog.at_level("DEBUG", logger="vpndetection"):
        for _ in range(3):
            get(app)
    assert [record.levelname for record in caplog.records] == ["ERROR"], (
        "three requests, one line"
    )
    assert "quota_exceeded" in caplog.records[0].getMessage()


FAILED = MIDDLEWARE["failedLookups"]


@pytest.mark.parametrize("fail_closed", [False, True], ids=["fail-open", "fail-closed"])
@pytest.mark.parametrize("case", FAILED["cases"], ids=lambda c: c["name"])
def test_a_failed_lookup_is_said_once_and_never_writes_the_quota_line(
    caplog: pytest.LogCaptureFixture, case: dict[str, Any], fail_closed: bool
) -> None:
    warnings: list[str] = []
    failing = serving(case["body"], status=case["status"], headers=case["headers"])
    options: dict[str, Any] = {
        "client": failing,
        "block_condition": FAILED["condition"],
        "fail_closed": fail_closed,
        "on_warn": warnings.append,
    }
    with caplog.at_level("DEBUG", logger="vpndetection"):
        app = app_with(**options)
        responses = [visit_body(app, None) for _ in range(3)]
    expect = FAILED["expect"]["failClosed" if fail_closed else "failOpen"]
    assert [status for status, _ in responses] == [200 if expect["passes"] else 403] * 3
    assert failing.asked == [PUBLIC_IP] * 3  # type: ignore[attr-defined]
    if expect["passes"]:
        assert responses[0][1]["error"] is not None
        assert responses[0][1]["has_result"] is False
    # The framework logs a refusal of its own, so only the library's lines are read.
    records = [record for record in caplog.records if record.name == "vpndetection"]
    logged = [record.getMessage() for record in records]
    log = case["log"]
    if log is None:
        assert logged == [] and warnings == []
    elif log["level"] == "error":
        assert warnings == [] and [r.levelname for r in records] == ["ERROR"]
        assert log["names"] in logged[0]
    else:
        assert logged == [] and len(warnings) == 1 and log["names"] in warnings[0]
    assert all("quota_exceeded" not in line for line in logged + warnings)


def test_a_view_check_judges_a_spent_quota_as_a_failed_lookup() -> None:
    options = {"client": spent(), "ip_selector": fixed_ip}
    assert get(app_with(**options), url="/guarded")[0] == 200
    closed = app_with(guard={"condition": {"is_vpn": True}, "fail_closed": True}, **options)
    assert get(closed, url="/guarded")[0] == 403


# The test that matters. Every other assertion here would pass whether or not the
# selector is right, because a direct connection has nothing to confuse.
def test_a_forged_x_forwarded_for_is_ignored_by_default() -> None:
    client = serving({"is_vpn": True})
    _, body = get(app_with(client=client), {"X-Forwarded-For": PUBLIC_IP})
    assert body["ip"] == "127.0.0.1", "remote_addr is the socket peer; the header is a forgery"
    assert client.asked == [], "and a bogon is answered locally, so nothing was asked"

    explicit = serving({"is_vpn": True})
    _, body = get(
        app_with(client=explicit, ip_selector=xff_ip_selector()), {"X-Forwarded-For": PUBLIC_IP}
    )
    assert body["ip"] == PUBLIC_IP
    assert explicit.asked == [PUBLIC_IP]


def test_a_header_selector_reads_the_edge_that_writes_it() -> None:
    client = serving({"is_vpn": True})
    _, body = get(
        app_with(client=client, ip_selector=header_ip_selector("CF-Connecting-IP")),
        {"CF-Connecting-IP": "45.83.91.9"},
    )
    assert body["ip"] == "45.83.91.9"
    assert client.asked == ["45.83.91.9"]


def test_depth_counts_trusted_hops_from_the_right() -> None:
    client = serving({"is_vpn": True})
    get(
        app_with(client=client, ip_selector=xff_ip_selector(1)),
        {"X-Forwarded-For": f"{PUBLIC_IP}, 70.41.3.18, 150.172.238.178"},
    )
    assert client.asked == ["150.172.238.178"]


def raw_get(app: Flask, lines: list[str]) -> tuple[int, dict[str, Any]]:
    """``GET /`` through werkzeug's own server, over a socket, sending each of ``lines`` as a
    header line of its own. The test client builds its environ from a mapping, so the second
    line of a header replaces the first there and it can never carry two."""
    server = make_server("127.0.0.1", 0, app)
    worker = threading.Thread(target=server.handle_request)
    worker.start()
    try:
        head = "GET / HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n"
        sent = (head + "".join(f"{line}\r\n" for line in lines) + "\r\n").encode()
        with socket.create_connection(("127.0.0.1", server.server_port), timeout=10) as sock:
            sock.sendall(sent)
            answer = b""
            while chunk := sock.recv(65536):
                answer += chunk
    finally:
        worker.join(10)
        server.server_close()
    headers, _, payload = answer.partition(b"\r\n\r\n")
    return int(headers.split(b" ", 2)[1]), json.loads(payload)


# A repeated header is one list (RFC 9110 5.3): the visitor's own line first, the proxy's second.
# The WSGI server joins the lines into one ``HTTP_X_FORWARDED_FOR`` before Flask sees them
# (werkzeug's, with a comma), and ``request.headers`` reads that.
def test_a_repeated_x_forwarded_for_is_one_list_the_proxys_entry_last() -> None:
    lines = ["X-Forwarded-For: 9.9.9.9", f"X-Forwarded-For: {PUBLIC_IP}"]
    client = serving({"is_vpn": False})
    status, body = raw_get(app_with(client=client, ip_selector=xff_ip_selector(1)), lines)
    assert status == 200
    assert body["ip"] == PUBLIC_IP, "depth 1 is the proxy's entry, not the visitor's first line"
    assert client.asked == [PUBLIC_IP]

    # Both lines arrived: one counted past the proxy's is the visitor's, so neither was dropped.
    both = serving({"is_vpn": False})
    _, body = raw_get(app_with(client=both, ip_selector=xff_ip_selector(2)), lines)
    assert body["ip"] == "9.9.9.9" and both.asked == ["9.9.9.9"]


def test_a_private_client_address_is_answered_locally_and_never_blocks() -> None:
    client = serving({"is_vpn": True})
    status, body = get(
        app_with(
            client=client, block_condition={"is_vpn": True}, ip_selector=default_ip_selector
        )
    )
    assert status == 200, "local development must not lock you out of your own app"
    assert body["is_bogon"] is True
    assert client.asked == []


def test_a_condition_that_constrains_nothing_is_refused_at_construction() -> None:
    with pytest.raises(ValueError, match="constrains nothing"):
        VPNDetection(block_condition={"is_vpn": False})


@pytest.mark.parametrize("case", MIDDLEWARE["conditions"], ids=lambda c: c["name"])
def test_corpus_conditions(case: dict[str, Any]) -> None:
    ip = case.get("bogon") or case["body"]["ip"]
    client = serving({k: v for k, v in (case.get("body") or {}).items() if k != "ip"})
    warnings: list[str] = []
    status, body = get(
        app_with(
            client=client,
            ip_selector=lambda _request, ip=ip: ip,
            block_condition=case["condition"],
            on_warn=warnings.append,
        )
    )
    assert status == (403 if case["expect"]["blocked"] else 200), case["why"]
    if not case["expect"]["blocked"]:
        assert_attached(case, body, client, ip)
    reported = [w for w in warnings if "does not include" in w]
    assert len(reported) == (1 if case["expect"]["missing"] else 0), case["why"]
    for member in case["expect"]["missing"]:
        assert member in reported[0], case["why"]


def test_block_if_refuses_only_the_view_it_decorates() -> None:
    vpn = serving({"is_vpn": True, "vpn": {"provider": "nordvpn"}})
    app = app_with(client=vpn, ip_selector=fixed_ip)
    status, body = get(app, url="/guarded")
    assert status == 403
    assert body == {"error": "access denied"}
    status, body = get(app)
    assert status == 200, "the extension itself has no condition, so other views are open"
    assert body["is_vpn"] is True
    assert vpn.asked == [PUBLIC_IP, PUBLIC_IP], "one lookup per request, none by the decorator"

    clean = serving({"is_vpn": False, "vpn": {}})
    status, body = get(app_with(client=clean, ip_selector=fixed_ip), url="/guarded")
    assert status == 200
    assert body["attached"] is True


def test_block_if_on_blocked_replaces_the_refusal() -> None:
    vpn = serving({"is_vpn": True, "vpn": {"provider": "nordvpn"}})

    def refuse(found: Any) -> Any:
        return jsonify({"why": found.result.vpn.provider}), 451

    app = app_with(
        client=vpn,
        ip_selector=fixed_ip,
        guard={"condition": {"is_vpn": True}, "on_blocked": refuse},
    )
    status, body = get(app, url="/guarded")
    assert status == 451
    assert body == {"why": "nordvpn"}


def test_block_if_lets_a_skipped_request_through() -> None:
    vpn = serving({"is_vpn": True})
    app = app_with(
        client=vpn,
        ip_selector=fixed_ip,
        skip=lambda request: request.headers.get("X-Skip") == "1",
    )
    # The request the skip does not claim is classified, whatever the view does with it: a
    # skip test that ran with no extension at all would pass on the claimed request alone.
    status, body = get(app)
    assert status == 200
    assert body["attached"] is True and body["is_vpn"] is True and body["ip"] == PUBLIC_IP
    assert vpn.asked == [PUBLIC_IP]
    status, body = get(app, url="/guarded")
    assert status == 403
    assert body == {"error": "access denied"}
    assert vpn.asked == [PUBLIC_IP, PUBLIC_IP]

    status, body = get(app, headers={"X-Skip": "1"}, url="/guarded")
    assert status == 200
    assert body["attached"] is False
    assert vpn.asked == [PUBLIC_IP, PUBLIC_IP], "the claimed request looked nothing up"


def test_block_if_fails_open_unless_told_to_fail_closed() -> None:
    failing = serving({"error": "boom"}, status=500)
    status, body = get(app_with(client=failing, ip_selector=fixed_ip), url="/guarded")
    assert status == 200
    assert body["error"] == "VPNDetectionError"

    closed = app_with(
        client=failing,
        ip_selector=fixed_ip,
        guard={"condition": {"is_vpn": True}, "fail_closed": True},
    )
    status, body = get(closed, url="/guarded")
    assert status == 403
    assert body == {"error": "access denied"}


def test_block_if_without_the_extension_is_an_error() -> None:
    app = Flask(__name__)
    app.testing = True
    app.route("/guarded")(block_if({"is_vpn": True})(describe))
    with pytest.raises(RuntimeError, match="register the VPNDetection extension"):
        app.test_client().get("/guarded")


def test_block_if_refuses_a_condition_that_constrains_nothing() -> None:
    with pytest.raises(ValueError, match="constrains nothing"):
        block_if({"is_vpn": False})(describe)


def test_block_if_warns_once_naming_the_view() -> None:
    free = serving({"is_vpn": True})
    warnings: list[str] = []
    app = app_with(
        client=free,
        ip_selector=fixed_ip,
        guard={"condition": {"is_hosting": True}, "on_warn": warnings.append},
    )
    get(app, url="/guarded")
    get(app, url="/guarded")
    assert len(warnings) == 1
    assert warnings[0].startswith("block_if on describe names is_hosting")


# Flask runs an async view only with its async extra installed, so the wrapper is driven
# directly here, inside a request the extension has already classified.
def test_block_if_guards_an_async_view() -> None:
    async def checkout() -> str:
        return "served"

    guarded = block_if({"is_vpn": True})(checkout)
    assert asyncio.iscoroutinefunction(guarded)
    for is_vpn, expected in ((True, 403), (False, 200)):
        client = serving({"is_vpn": is_vpn})
        app = app_with(client=client, ip_selector=fixed_ip)
        with app.test_request_context("/"):
            # The extension classifies the request, and the wrapper judges that answer: a
            # `Lookup` set by hand here would let the test pass with no extension at all.
            assert app.preprocess_request() is None
            found = lookup()
            assert found is not None and found.result is not None
            assert found.ip == PUBLIC_IP and found.result.is_vpn is is_vpn
            assert client.asked == [PUBLIC_IP]
            answer = asyncio.run(guarded())
            status = answer.status_code if expected == 403 else 200
            assert status == expected
            assert (answer == "served") is (expected == 200)
            assert client.asked == [PUBLIC_IP], "the wrapper made no lookup of its own"


@pytest.mark.parametrize("case", MIDDLEWARE["conditions"], ids=lambda c: c["name"])
def test_corpus_conditions_through_block_if(case: dict[str, Any]) -> None:
    ip = case.get("bogon") or case["body"]["ip"]
    client = serving({k: v for k, v in (case.get("body") or {}).items() if k != "ip"})
    warnings: list[str] = []
    app = app_with(
        client=client,
        ip_selector=lambda _request, ip=ip: ip,
        guard={"condition": case["condition"], "on_warn": warnings.append},
    )
    status, body = get(app, url="/guarded")
    assert status == (403 if case["expect"]["blocked"] else 200), case["why"]
    if not case["expect"]["blocked"]:
        assert_attached(case, body, client, ip)
    reported = [w for w in warnings if "does not include" in w]
    assert len(reported) == (1 if case["expect"]["missing"] else 0), case["why"]
    for member in case["expect"]["missing"]:
        assert member in reported[0], case["why"]


# Built exactly as the README builds it: an API key and nothing else. Every other test hands
# the middleware a client, so none of them could see a core that cannot start from a key
# alone. The test client's loopback peer is a bogon, answered with no request.
def test_the_middleware_starts_the_way_the_readme_builds_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("VPNDETECTION_API_KEY", "a-key")
    status, body = get(app_with(api_key=os.environ["VPNDETECTION_API_KEY"]))

    assert status == 200
    assert body["attached"] is True
    assert body["is_bogon"] is True
    assert body["error"] is None


# The README's middleware again, served a PUBLIC peer with a forged X-Forwarded-For: the key must
# reach the API, and the socket address must be the one looked up. The test above is answered
# with no request, so it passed with the key dropped. httpx's own transport answers for the
# API's host alone, so nothing leaves the machine. The request names the library, which is
# vpndetection's own version and not this package's.
def test_the_readme_middleware_sends_its_key_for_a_public_peer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent: list[tuple[str, str | None, str | None]] = []

    def handle(_transport: httpx.HTTPTransport, request: httpx.Request) -> httpx.Response:
        if request.url.host != "api.vpndetection.io":
            raise httpx.ConnectError("only the API's host answers here", request=request)
        sent.append(
            (
                request.url.path,
                request.headers.get("Authorization"),
                request.headers.get("User-Agent"),
            )
        )
        return httpx.Response(200, json={"ip": PUBLIC_IP, "is_vpn": True})

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", handle)
    monkeypatch.setenv("VPNDETECTION_API_KEY", "a-key")
    app = app_with(api_key=os.environ["VPNDETECTION_API_KEY"])
    response = app.test_client().get(
        "/", headers={"X-Forwarded-For": "1.1.1.1"}, environ_base={"REMOTE_ADDR": PUBLIC_IP}
    )
    status, body = response.status_code, response.get_json()

    assert status == 200
    assert body["ip"] == PUBLIC_IP, "the socket peer is looked up; the header is a forgery"
    assert body["error"] is None and body["is_vpn"] is True
    assert len(sent) == 1 and sent[0][0].endswith(PUBLIC_IP)
    assert sent[0][1] == "Bearer a-key"
    assert sent[0][2] == f"vpndetection-python/{vpndetection.__version__}"


GOOGLEBOT = "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"


def api_answering(
    monkeypatch: pytest.MonkeyPatch, verdicts: dict[str, str] | None
) -> list[str | None]:
    """The API's host, answering every lookup as a match for ``{"is_hosting": True}`` and,
    for a sent agent, with the verdict ``verdicts`` holds for it (None: no verdict, as
    the free plan's answers). Returns the ``user_agent`` each lookup sent."""
    sent: list[str | None] = []

    def handle(_transport: httpx.HTTPTransport, request: httpx.Request) -> httpx.Response:
        if request.url.host != "api.vpndetection.io":
            raise httpx.ConnectError("only the API's host answers here", request=request)
        agent = request.url.params.get("user_agent")
        sent.append(agent)
        body: dict[str, Any] = {
            "ip": request.url.path.lstrip("/"),
            "is_vpn": False,
            "is_hosting": True,
        }
        if agent and verdicts is not None:
            verdict = verdicts.get(agent, "not_bot")
            body["user_agent"] = {"agent": "Googlebot", "kind": "bot", "verdict": verdict}
        return httpx.Response(200, json=body)

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", handle)
    return sent


def readme_app(**options: Any) -> Flask:
    """The README's build, with ``allow_bots`` and the README's hosting condition, and a
    ``/guarded`` view behind ``block_if`` on the same condition."""
    return app_with(
        api_key=os.environ["VPNDETECTION_API_KEY"],
        guard={"condition": {"is_hosting": True}},
        **options,
    )


def visit_body(
    app: Flask, user_agent: str | None, url: str = "/", peer: str = PUBLIC_IP
) -> tuple[int, dict[str, Any]]:
    """One request's status and the view's account of what the extension attached."""
    client = app.test_client()
    # The test client sends a User-Agent of its own unless told otherwise.
    client.environ_base.pop("HTTP_USER_AGENT", None)
    headers = {} if user_agent is None else {"User-Agent": user_agent}
    response = client.get(url, headers=headers, environ_base={"REMOTE_ADDR": peer})
    return response.status_code, response.get_json()


def visit(app: Flask, user_agent: str | None, url: str = "/", peer: str = PUBLIC_IP) -> int:
    return visit_body(app, user_agent, url, peer)[0]


@pytest.fixture
def key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VPNDETECTION_API_KEY", "a-key")


@pytest.mark.usefixtures("key")
def test_allow_bots_sends_the_requests_own_user_agent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent = api_answering(monkeypatch, {GOOGLEBOT: "verified"})
    app = readme_app(allow_bots=True)

    visit(app, GOOGLEBOT)
    visit(app, "", peer="45.83.91.2")
    visit(app, None, peer="45.83.91.3")

    assert sent[0] == GOOGLEBOT
    assert sent[1:] == [None, None], "an empty or absent header sent an agent"


@pytest.mark.usefixtures("key")
def test_without_allow_bots_no_user_agent_is_sent(monkeypatch: pytest.MonkeyPatch) -> None:
    sent = api_answering(monkeypatch, {GOOGLEBOT: "verified"})

    status = visit(readme_app(block_condition={"is_hosting": True}), GOOGLEBOT)

    assert sent == [None]
    assert status == 403


@pytest.mark.usefixtures("key")
@pytest.mark.parametrize(
    ("verdict", "status"), [("verified", 200), ("spoofed", 403), ("not_bot", 403)]
)
@pytest.mark.parametrize("url", ["/", "/guarded"])
def test_a_verified_crawler_passes_a_condition_it_meets_and_no_other_does(
    monkeypatch: pytest.MonkeyPatch, url: str, verdict: str, status: int
) -> None:
    api_answering(monkeypatch, {GOOGLEBOT: verdict})
    options: dict[str, Any] = {"allow_bots": True}
    if url == "/":
        options["block_condition"] = {"is_hosting": True}

    got, body = visit_body(readme_app(**options), GOOGLEBOT, url=url)
    assert got == status
    if verdict == "verified":
        assert body["attached"] is True and body["ip"] == PUBLIC_IP
        assert body["has_result"] is True and body["error"] is None
        assert body["verdict"] == "verified" and body["crawler"] is True


@pytest.mark.usefixtures("key")
def test_a_condition_naming_the_verdict_refuses_a_forged_crawler(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    api_answering(monkeypatch, {GOOGLEBOT: "spoofed"})
    app = readme_app(allow_bots=True, block_condition={"user_agent": {"verdict": "spoofed"}})

    assert visit(app, GOOGLEBOT) == 403


@pytest.mark.usefixtures("key")
def test_an_answer_without_a_verdict_warns_once(monkeypatch: pytest.MonkeyPatch) -> None:
    sent = api_answering(monkeypatch, None)
    warnings: list[str] = []
    app = readme_app(allow_bots=True, on_warn=warnings.append)

    visit(app, GOOGLEBOT)
    visit(app, GOOGLEBOT, peer="45.83.91.2")

    assert sent == [GOOGLEBOT, GOOGLEBOT]
    assert len([w for w in warnings if "user_agent verdict" in w]) == 1, warnings


@pytest.mark.usefixtures("key")
@pytest.mark.parametrize("url", ["/", "/guarded"])
@pytest.mark.parametrize("action", ["raise", "warn"])
@pytest.mark.parametrize("peer", ["127.0.0.1", "10.0.0.1", "::1"])
def test_a_bogon_peer_with_a_crawlers_agent_is_no_plan_gap(
    monkeypatch: pytest.MonkeyPatch, peer: str, action: str, url: str
) -> None:
    # Local development behind no proxy. This is NOT the public-peer test above: the peer is
    # answered locally, so the question is only that no plan gap is reported for it.
    sent = api_answering(monkeypatch, {GOOGLEBOT: "spoofed"})
    warnings: list[str] = []
    forged = {"user_agent": {"verdict": "spoofed"}}
    options: dict[str, Any] = {
        "allow_bots": True,
        "on_missing_field": action,
        "on_warn": warnings.append,
    }
    if url == "/":
        options["block_condition"] = forged
    app = app_with(
        api_key=os.environ["VPNDETECTION_API_KEY"],
        guard={"condition": forged, "on_missing_field": "raise"},
        **options,
    )

    status, body = visit_body(app, GOOGLEBOT, url=url, peer=peer)
    assert status == 200
    assert body["attached"] is True and body["ip"] == peer and body["is_bogon"] is True
    assert body["has_result"] is True and body["error"] is None
    assert sent == [], "a bogon reached the API"
    assert [w for w in warnings if "does not include" in w] == []


NO_KEY = MIDDLEWARE["noKey"]


@pytest.mark.parametrize("key", NO_KEY["keys"], ids=["none", "empty", "blank"])
def test_an_app_built_with_no_key_warns_once_and_still_serves(
    monkeypatch: pytest.MonkeyPatch, key: str | None
) -> None:
    api_answering(monkeypatch, None)
    warnings: list[str] = []
    app = app_with(api_key=key, on_warn=warnings.append)
    assert [visit(app, None) for _ in range(2)] == [200, 200]
    assert len(warnings) == NO_KEY["warnings"]
    assert NO_KEY["names"] in warnings[0] and "api_key" in warnings[0]


LONG_AGENT = MIDDLEWARE["longAgent"]


@pytest.mark.parametrize("agent", LONG_AGENT["agents"], ids=["ascii", "multibyte"])
def test_a_long_agent_is_cut_and_the_visitor_still_refused(agent: dict[str, Any]) -> None:
    sent: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        sent.append(request.url.params["user_agent"])
        return httpx.Response(200, json={"ip": LONG_AGENT["ip"], "is_vpn": True})

    header = agent["prefix"] + agent["repeat"] * agent["times"]
    app = app_with(
        client=Client(transport=httpx.MockTransport(handle)),
        block_condition=LONG_AGENT["condition"],
        allow_bots=True,
    )
    response = app.test_client().get(
        "/", environ_base={"REMOTE_ADDR": LONG_AGENT["ip"], "HTTP_USER_AGENT": header}
    )
    assert response.status_code == 403
    assert len(sent) == LONG_AGENT["expect"]["requests"]
    assert sent[0].encode() == header.encode()[: agent["sentBytes"]]


def test_the_non_public_warning_holds_no_part_of_a_zone() -> None:
    zoned = MIDDLEWARE["bogonWarning"]["zoned"]
    warnings: list[str] = []
    app = app_with(
        client=serving({}), ip_selector=lambda _r: zoned["ip"], on_warn=warnings.append
    )
    assert visit(app, None) == 200
    [line] = warnings
    assert zoned["names"] in line and "%" not in line and "forged" not in line


def test_an_on_blocked_that_cannot_be_called_is_refused_where_it_is_built() -> None:
    with pytest.raises(TypeError, match="on_blocked must be callable"):
        VPNDetection(Flask(__name__), on_blocked="refuse")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="on_blocked must be callable"):
        block_if({"is_vpn": True}, on_blocked="refuse")  # type: ignore[arg-type]


# A response and an HTTP exception can be called, as WSGI apps, but not with the answer alone.
@pytest.mark.parametrize(
    "ready_made",
    [Response("no", 403), BaseResponse(status=403), Forbidden()],
    ids=["a-response", "a-werkzeug-response", "an-http-exception"],
)
def test_a_ready_made_answer_as_on_blocked_is_refused_where_it_is_built(
    ready_made: Any,
) -> None:
    with pytest.raises(TypeError, match="on_blocked must be callable"):
        VPNDetection(Flask(__name__), on_blocked=ready_made)
    with pytest.raises(TypeError, match="on_blocked must be callable"):
        block_if({"is_vpn": True}, on_blocked=ready_made)


def test_an_on_blocked_that_returns_nothing_still_refuses() -> None:
    seen: list[str | None] = []

    def note(found: Any) -> Any:
        seen.append(found.ip)

    client = serving({"is_vpn": True})
    app = app_with(
        client=client, ip_selector=fixed_ip, block_condition={"is_vpn": True}, on_blocked=note
    )
    assert get(app) == (403, {"error": "access denied"})
    guard = {"condition": {"is_vpn": True}, "on_blocked": note}
    app = app_with(guard=guard, client=client, ip_selector=fixed_ip)
    assert get(app, url="/guarded") == (403, {"error": "access denied"})
    assert seen == [PUBLIC_IP, PUBLIC_IP], "on_blocked was still asked"


def test_block_if_that_runs_ahead_of_the_extension_is_an_error() -> None:
    """Its view guard found no answer and let the request by, since the app had the
    extension: a visitor the condition names was served."""
    app = Flask(__name__)
    app.testing = True
    app.before_request(block_if({"is_vpn": True})(lambda: None))
    VPNDetection(app, client=serving({"is_vpn": True}), ip_selector=lambda _: PUBLIC_IP)
    app.route("/guarded")(describe)

    with pytest.raises(RuntimeError, match="before any before_request"):
        app.test_client().get("/guarded")


def test_a_skipped_request_reads_no_answer_an_earlier_one_left() -> None:
    app = Flask(__name__)
    VPNDetection(
        app,
        client=serving({"is_vpn": True}),
        ip_selector=lambda _: PUBLIC_IP,
        skip=lambda request: request.path == "/skipped",
    )
    app.route("/")(describe)
    app.route("/skipped")(describe)

    # A pushed app context, and so its `g`, outlives each request made under it.
    with app.app_context():
        visitor = app.test_client()
        assert visitor.get("/").get_json()["attached"] is True
        assert visitor.get("/skipped").get_json()["attached"] is False


def test_a_skipped_request_the_app_makes_to_itself_leaves_the_visitor_judged() -> None:
    app = Flask(__name__)
    VPNDetection(
        app,
        client=serving({"is_vpn": True}),
        ip_selector=lambda _: PUBLIC_IP,
        skip=lambda request: request.path == "/health",
    )
    app.route("/health")(lambda: "ok")

    @app.before_request
    def ask_itself() -> None:
        if lookup() is not None:
            app.test_client().get("/health")

    app.route("/guarded")(block_if({"is_vpn": True})(describe))

    assert app.test_client().get("/guarded").status_code == 403


async def refuse_later(found: Any) -> Any:
    await asyncio.sleep(0)
    return jsonify({"why": "later"}), 451


async def note_later(found: Any) -> Any:
    await asyncio.sleep(0)


class RefuseLater:
    async def __call__(self, found: Any) -> Any:
        return await refuse_later(found)


ASYNC_REFUSALS: dict[str, tuple[Any, tuple[int, dict[str, Any]]]] = {
    "async-def": (refuse_later, (451, {"why": "later"})),
    "returns-nothing": (note_later, (403, {"error": "access denied"})),
    "async-call": (RefuseLater(), (451, {"why": "later"})),
}


async def describe_later() -> Any:
    return describe()


@pytest.mark.parametrize("name", ASYNC_REFUSALS)
@pytest.mark.parametrize("url", ["/", "/later"])
def test_an_async_on_blocked_answers_for_the_extension(name: str, url: str) -> None:
    on_blocked, expected = ASYNC_REFUSALS[name]
    app = app_with(
        client=serving({"is_vpn": True}),
        ip_selector=fixed_ip,
        block_condition={"is_vpn": True},
        on_blocked=on_blocked,
    )
    app.route("/later", endpoint="later")(describe_later)
    assert get(app, url=url) == expected


@pytest.mark.parametrize("name", ASYNC_REFUSALS)
@pytest.mark.parametrize("url", ["/guarded", "/later"])
def test_an_async_on_blocked_answers_for_block_if(name: str, url: str) -> None:
    on_blocked, expected = ASYNC_REFUSALS[name]
    guard = {"condition": {"is_vpn": True}, "on_blocked": on_blocked}
    app = app_with(guard=guard, client=serving({"is_vpn": True}), ip_selector=fixed_ip)
    app.route("/later", endpoint="later")(block_if(**guard)(describe_later))
    assert get(app, url=url) == expected


@pytest.mark.parametrize("name", ASYNC_REFUSALS)
def test_an_async_on_blocked_without_asgiref_is_refused_where_it_is_set(
    monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    monkeypatch.setattr("vpndetection_flask.find_spec", lambda _: None)
    on_blocked = ASYNC_REFUSALS[name][0]
    with pytest.raises(RuntimeError, match=r"flask\[async\]"):
        VPNDetection(client=serving({"is_vpn": True}), on_blocked=on_blocked)
    with pytest.raises(RuntimeError, match=r"flask\[async\]"):
        block_if({"is_vpn": True}, on_blocked=on_blocked)
    # A sync one needs nothing more.
    VPNDetection(client=serving({"is_vpn": True}), on_blocked=lambda found: jsonify({}))


def test_an_address_written_with_its_port_is_still_refused() -> None:
    client = serving({"is_vpn": True})
    app = app_with(
        client=client,
        ip_selector=header_ip_selector("X-Real-IP"),
        block_condition={"is_vpn": True},
    )

    status, _ = get(app, headers={"X-Real-IP": f"{PUBLIC_IP}:51234"})

    assert status == 403 and client.asked == [PUBLIC_IP]  # type: ignore[attr-defined]


def test_block_if_in_an_app_the_environ_is_handed_to_is_an_error() -> None:
    inner = Flask("inner")
    inner.testing = True
    inner.route("/forward")(block_if({"is_vpn": True})(describe))
    outer = app_with(
        client=serving({"is_vpn": True}),
        ip_selector=fixed_ip,
        skip=lambda incoming: incoming.path == "/forward",
    )
    outer.testing = True
    outer.add_url_rule("/forward", "forward", lambda: inner)

    with pytest.raises(RuntimeError, match="found no answer"):
        outer.test_client().get("/forward")


def test_lookup_with_an_app_context_and_no_request_is_none() -> None:
    with app_with(client=serving({"is_vpn": True})).app_context():
        assert lookup() is None


def test_lookup_answers_in_a_teardown_appcontext_handler() -> None:
    app = app_with(client=serving({"is_vpn": True}), ip_selector=fixed_ip)
    seen: list[str | None] = []

    @app.teardown_appcontext
    def note(_error: BaseException | None) -> None:
        found = lookup()
        seen.append(found.ip if found else None)

    get(app)
    assert seen == [PUBLIC_IP]
