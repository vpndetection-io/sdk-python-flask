"""Official Flask extension for the VPNDetection API.

Classifies the visitor behind each request and hangs the answer off ``g.vpndetection``,
where your views can read it. Blocking is opt-in, for every view or for one with
:func:`block_if`.

    from flask import Flask
    from vpndetection_flask import VPNDetection

    app = Flask(__name__)
    VPNDetection(app, api_key=os.environ["VPNDETECTION_API_KEY"])

The framework-agnostic half lives in ``vpndetection.middleware``; this package is only
the parts that are genuinely Flask-shaped.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from functools import wraps
from importlib.util import find_spec
from inspect import isawaitable, iscoroutinefunction
from typing import Any, TypeVar

from flask import Flask, Response, current_app, g, has_request_context, jsonify, request
from vpndetection.middleware import (
    Conditions,
    Core,
    Guard,
    IpSelector,
    Lookup,
    MissingFieldAction,
    Options,
    RequestView,
    Selectors,
    bind_selectors,
)
from werkzeug.exceptions import HTTPException
from werkzeug.wrappers import Request as WerkzeugRequest
from werkzeug.wrappers import Response as WerkzeugResponse

__all__ = [
    "VPNDetection",
    "block_if",
    "default_ip_selector",
    "header_ip_selector",
    "lookup",
    "xff_ip_selector",
]

__version__ = "3.0.16"

View = TypeVar("View", bound=Callable[..., Any])

_SELECTORS: Selectors[WerkzeugRequest] = bind_selectors(
    lambda req: RequestView(
        header=lambda name: req.headers.get(name),
        framework_ip=lambda: req.remote_addr,
    )
)

#: ``request.remote_addr``, which is the socket peer unless you have wrapped the app in
#: werkzeug's ``ProxyFix``.
#:
#: Behind a load balancer without it, every visitor looks like the load balancer - a
#: datacenter address a hosting rule would block them all for. If you are behind one,
#: add ``ProxyFix`` (Flask's own answer) or use :func:`header_ip_selector`.
default_ip_selector: IpSelector[WerkzeugRequest] = _SELECTORS.default

#: An address from ``X-Forwarded-For``.
#:
#: The LEFT-MOST entry (``depth`` 0) is whatever the caller sent, because proxies
#: append to this header. It is only trustworthy when an edge you control overwrites
#: it. When you know how many proxies sit in front, count from the right:
#: ``xff_ip_selector(1)`` is the address your nearest proxy saw.
xff_ip_selector = _SELECTORS.xff

#: An address from a single-value header your edge writes -
#: ``header_ip_selector("CF-Connecting-IP")`` behind Cloudflare. Falls back to
#: ``remote_addr`` when the header is absent.
header_ip_selector = _SELECTORS.header


# Where a request object keeps its answer, and that `skip` claimed it.
_FOUND = "_vpndetection_lookup"
_SKIPPED = "_vpndetection_skipped"


def lookup() -> Lookup | None:
    """What the extension found out about this visitor.

    None when the extension has not run for this request, or when ``skip`` claimed it.
    """
    # A ``teardown_appcontext`` handler runs with no request context left, only ``g``.
    found: Lookup | None = (
        getattr(request, _FOUND, None) if has_request_context() else g.get("vpndetection")
    )
    return found


def block_if(
    condition: Conditions,
    *,
    on_blocked: Callable[[Lookup], Response | Awaitable[Response]] | None = None,
    fail_closed: bool = False,
    on_missing_field: MissingFieldAction = "warn",
    on_warn: Callable[[str], None] | None = None,
) -> Callable[[View], View]:
    """Refuse one view to a visitor matching ``condition``.

    The extension's ``block_condition`` refuses on every view; this refuses on the view
    it decorates, sync or async. Put it below the route::

        @app.get("/checkout")
        @block_if({"is_vpn": True})
        def checkout(): ...

    It judges the answer the extension already attached, so the visitor is not looked up
    again, and a member your plan does not serve is reported once, as the extension's
    own condition reports it. A condition that constrains nothing is refused when the
    decorator is applied.

    ``on_blocked`` may be ``async def``, on a sync view too, with Flask's ``async`` extra
    installed; without it, one is refused when the decorator is applied.

    A request ``skip`` claimed carries no answer and reaches the view, and so does one
    whose lookup failed unless you set ``fail_closed``. On a request the extension never
    saw, an app it is not registered on or a ``before_request`` that runs ahead of it, it
    raises ``RuntimeError``: a check that silently never ran would be worse than none.
    """
    _check_on_blocked(on_blocked)
    refuse = on_blocked or _refuse

    def decorate(view: View) -> View:
        guard = Guard(
            condition,
            fail_closed=fail_closed,
            on_missing_field=on_missing_field,
            on_warn=on_warn,
            name=f"block_if on {getattr(view, '__qualname__', view)}",
        )

        def refusal() -> Any:
            # The request's own, never what ``g`` holds.
            found: Lookup | None = getattr(request, _FOUND, None)
            if found is None:
                if getattr(request, _SKIPPED, False):
                    return None
                raise RuntimeError(
                    "vpndetection: block_if found no answer on this request; register the "
                    "VPNDetection extension on the app, before any before_request that uses "
                    "block_if"
                )
            return _refusal(refuse, found) if guard.blocks(found) else None

        if iscoroutinefunction(view):

            @wraps(view)
            async def guarded_async(*args: Any, **kwargs: Any) -> Any:
                refused = refusal()
                if refused is not None:
                    return await _resolved(refused)
                return await view(*args, **kwargs)

            return guarded_async  # type: ignore[return-value]

        @wraps(view)
        def guarded(*args: Any, **kwargs: Any) -> Any:
            refused = refusal()
            if refused is not None:
                return _finished(refused)
            return view(*args, **kwargs)

        return guarded  # type: ignore[return-value]

    return decorate


class VPNDetection:
    """Classify the visitor, and optionally refuse the request.

    Takes everything :class:`vpndetection.middleware.Options` does, plus ``on_blocked``.
    ``allow_bots=True`` sends the request's own ``User-Agent`` with its lookup and never
    refuses a crawler the answer verifies, here or in :func:`block_if`.

    Without a ``block_condition`` this only enriches the request and never refuses one,
    leaving the decision to your own views. A lookup that fails - network, a spent quota,
    an outage of ours - lets the request through and records why on ``lookup().error``,
    unless you set ``fail_closed``. A spent quota is ``quota_exceeded`` with no answer
    attached; an answer carrying ``cap_reached`` true fails the same way, and is logged at
    error level at most once a minute.
    """

    def __init__(
        self,
        app: Flask | None = None,
        *,
        on_blocked: Callable[[Lookup], Response | Awaitable[Response]] | None = None,
        **options: Any,
    ) -> None:
        _check_on_blocked(on_blocked)
        self._on_blocked = on_blocked or _refuse
        self._core: Core[WerkzeugRequest] = Core(
            Options(**options), default_ip_selector, _user_agent
        )
        if app is not None:
            self.init_app(app)

    def init_app(self, app: Flask) -> None:
        """Register on an app, for the factory pattern."""
        app.extensions.setdefault("vpndetection", self)
        app.before_request(self._before_request)

    def _before_request(self) -> Any:
        found = self._core.evaluate(request)
        if found is None:
            setattr(request, _SKIPPED, True)
            return None
        # On the request object, which is this request's alone. `g` is the app context's, which
        # a pushed one, or a request the app makes to itself, shares, and the environ can be
        # handed on to another app.
        setattr(request, _FOUND, found)
        g.vpndetection = found
        if found.blocked:
            # Returning a response from before_request is what STOPS the view from
            # running; merely building one would let the request through.
            return _finished(_refusal(self._on_blocked, found))
        return None


def _refusal(on_blocked: Callable[[Lookup], Any], found: Lookup) -> Any:
    """What ``on_blocked`` answers a refused visitor with, to be awaited where it is
    ``async def``. Flask reads None as carry on, so one that only logs, or forgets its
    ``return``, would let the visitor in."""
    answer = on_blocked(found)
    if isawaitable(answer):
        return _refusal_when_done(answer, found)
    return _refuse(found) if answer is None else answer


async def _refusal_when_done(answer: Awaitable[Any], found: Lookup) -> Any:
    response = await answer
    return _refuse(found) if response is None else response


async def _resolved(response: Any) -> Any:
    return await response if isawaitable(response) else response


def _finished(response: Any) -> Any:
    """``response`` for a caller that cannot await it, an ``async def`` ``on_blocked``'s run to
    its end by the app's ``ensure_sync``, as Flask runs an async view."""
    return current_app.ensure_sync(_resolved)(response) if isawaitable(response) else response


def _check_on_blocked(on_blocked: object) -> None:
    """Refuse an ``on_blocked`` that cannot be called with the answer, or awaited, where it is
    set: left in place, it raised out of every request it should have refused. A response, or an HTTP
    exception, can be called too, as a WSGI app, so it is refused by its type."""
    ready_made = isinstance(on_blocked, WerkzeugResponse | HTTPException)
    if on_blocked is not None and (ready_made or not callable(on_blocked)):
        raise TypeError(
            "vpndetection: on_blocked must be callable with the answer, or None to leave it "
            f"unset, not {type(on_blocked).__name__}"
        )
    asynchronous = iscoroutinefunction(on_blocked) or iscoroutinefunction(
        getattr(on_blocked, "__call__", None)  # noqa: B004 - the object's own async __call__
    )
    if asynchronous and find_spec("asgiref") is None:
        raise RuntimeError(
            "vpndetection: an async on_blocked needs Flask's async extra: "
            'pip install "flask[async]"'
        )


def _user_agent(req: WerkzeugRequest) -> str | None:
    return req.headers.get("User-Agent")


def _refuse(_lookup: Lookup) -> Response:
    response = jsonify({"error": "access denied"})
    response.status_code = 403
    return response
