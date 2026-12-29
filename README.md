# [<img src="https://s3.vpndetection.io/vpndetection-public/brand/mark.svg" alt="VPNDetection" height="28"/>](https://vpndetection.io/?utm_source=readme&utm_medium=referral&utm_campaign=sdk-python-flask) VPNDetection Flask Extension

[![PyPI](https://img.shields.io/pypi/v/vpndetection-flask.svg)](https://pypi.org/project/vpndetection-flask/)
[![license](https://img.shields.io/pypi/l/vpndetection-flask.svg)](LICENSE)

Know in a Flask view whether the visitor is behind a VPN, Tor or a proxy, and guard the views that matter with a decorator. The official Flask extension of [VPNDetection](https://vpndetection.io/?utm_source=readme&utm_medium=referral&utm_campaign=sdk-python-flask): it looks each address up, keeps the answer for an hour, and refuses only those you name.

## Getting Started

```bash
pip install vpndetection-flask
```

You need Python 3.11 and Flask 3, or newer, and a [free API key](https://app.vpndetection.io/auth/signup?utm_source=readme&utm_medium=referral&utm_campaign=sdk-python-flask) in `VPNDETECTION_API_KEY`; no card is asked for. This app collects signatures for a petition, where one person with a VPN can sign as a hundred:

```python
import os

from flask import Flask, jsonify
from vpndetection_flask import VPNDetection, lookup

app = Flask(__name__)
VPNDetection(app, api_key=os.environ["VPNDETECTION_API_KEY"])


def decide():
    found = lookup()
    result = found.result if found else None
    if result is None:
        app.logger.error("signer not checked: %r", found.error if found else "skipped")
        return "record"
    if result.is_relay:
        return "allow"
    if result.is_tor or result.is_vpn:
        return "ask"
    return "allow"


@app.post("/petitions/<int:petition>/sign")
def sign(petition):
    outcome = decide()
    if outcome == "ask":
        return jsonify(signed=False, next="open the link we mailed you"), 202
    return jsonify(signed=True, checked=outcome != "record")
```

A signature from a VPN counts once its owner has opened the link in an email. That costs an honest signer a minute, and somebody signing as a hundred people a hundred mailboxes. Signers on iCloud Private Relay are let through first, since people turn that on for every site they visit and not for your petition. With no result, the signature counts, your log says why, and the reply is marked `checked: false`.

Flask's test client can sign from any address, so you see both answers before you deploy:

```python
client = app.test_client()
for address in ["146.70.236.144", "128.100.5.23"]:
    seen = client.post("/petitions/7/sign", environ_overrides={"REMOTE_ADDR": address})
    print(address, seen.status_code)
```

```text
146.70.236.144 202
128.100.5.23 200
```

The first is IVPN in Singapore, the second the University of Toronto. From your own browser everything looks clean: `127.0.0.1` is answered without a lookup, and a line in the log says so.

## Put ProxyFix on first

`request.remote_addr` is what gets looked up, and behind nginx or a load balancer that is the proxy. Nobody is ever on a VPN then, and nothing breaks, which is why this mistake lives long. The sign of it is a warning from the `vpndetection` logger, on a server, about a client address that is not public. A proxy with a public address, such as a CDN's, doesn't even cause that.

Werkzeug has the cure:

```python
from werkzeug.middleware.proxy_fix import ProxyFix

app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1)
```

`x_for` is how many proxies of yours a request passes, and every other part of Flask that asks for the visitor's address is right from then on as well. Count them exactly. With `1` behind two proxies, you look up the outer proxy. With `2` behind one, you look up the proxy for most people and, for somebody who sends an `X-Forwarded-For` of their own, whatever they wrote in it. The same goes for anyone who reaches the app around the proxy, so bind it where only the proxy can connect. And check that the proxy writes the header at all: nginx passes on whatever the visitor sent until you [tell it to add its own entry](https://docs.vpndetection.io/get-started/visitor-address?utm_source=readme&utm_medium=referral&utm_campaign=sdk-python-flask).

If your CDN puts the visitor in a header of its own, you can read that instead: `ip_selector=header_ip_selector("CF-Connecting-IP")`, imported from `vpndetection_flask`. It believes the header from any connection, so the CDN has to be the only way in. `xff_ip_selector(1)` reads `X-Forwarded-For` for this extension alone, counting your proxies as `x_for` does (with no number it takes the first entry, which the visitor writes), and a function of your own takes the request and returns an address.

## Create it outside the app factory

With `create_app()`, keep the extension at module level and hand it each app. Its cache and its connections are then shared:

```python
visitors = VPNDetection(api_key=os.environ["VPNDETECTION_API_KEY"])


def create_app():
    app = Flask(__name__)
    visitors.init_app(app)
    return app
```

Call `init_app` before you register a `before_request` of your own that reads `lookup()`, since Flask runs them in that order. A Celery task has no visitor, so give it the address and use the [`vpndetection`](https://docs.vpndetection.io/sdks/python?utm_source=readme&utm_medium=referral&utm_campaign=sdk-python-flask) library there.

## Guard a view, a blueprint or all of it

`block_if` answers `403` to a visitor who matches. No second lookup is made for it. It goes **below** the route:

```python
from vpndetection_flask import block_if


@app.get("/petitions/<int:petition>/signers")
@block_if({"is_tor": True})
def signers(petition): ...
```

Above the route, Flask has already stored the unguarded view. The check never runs and nothing complains.

A blueprint takes the same decorator on an empty `before_request`:

```python
from flask import Blueprint

organizers = Blueprint("organizers", __name__, url_prefix="/organizers")


@organizers.before_request
@block_if([{"is_tor": True}, {"is_vpn": True}])
def no_hidden_organizers():
    pass
```

For the whole app, pass `block_condition={"is_tor": True}` to `VPNDetection`. A list, as above, refuses whoever matches any of its conditions; inside one condition everything has to match, as in `{"is_vpn": True, "location": {"country": "SG"}}`. `False` counts for nothing in a condition, so "servers, but not relays" is a job for `decide`. What else fits in one is in [Block VPN and Tor traffic](https://docs.vpndetection.io/get-started/web-apps?utm_source=readme&utm_medium=referral&utm_campaign=sdk-python-flask).

To refuse in your own words, `on_blocked` gets the lookup and returns what a view would: `lambda found: (render_template("no_tor.html"), 403)`. With `lambda found: abort(403)` your app's own error page answers. An `async def` one needs `pip install "flask[async]"`, as an async view does.

## Leave out the endpoints nobody abuses

Flask sends images, wrong URLs and the front page past the extension too, and each new address on any of them is a lookup. By the time `skip` is asked, the endpoint is known:

```python
VPNDetection(
    app,
    api_key=os.environ["VPNDETECTION_API_KEY"],
    skip=lambda request: (
        request.endpoint not in {"sign", "signers"} and request.blueprint != "organizers"
    ),
)
```

`lookup()` is `None` on what you skip, and `block_if` lets such a request in, so add a view here when you guard it.

## Don't refuse Google along with the bots

A condition on `is_hosting` catches scrapers and Googlebot alike (and most relays, so leave it to `decide` where people sign). `allow_bots=True` sends the `User-Agent` of anything that says it is a crawler, and lets it pass every condition if the address really is that crawler's (`user_agent.verdict` is `"verified"`). The flag and the verdict come with [some paid plans](https://vpndetection.io/pricing?utm_source=readme&utm_medium=referral&utm_campaign=sdk-python-flask). If yours lacks the verdict, all crawlers stay refused and you get a warning. An address has at most four crawler names looked up in an hour, so nobody runs your quota down by inventing them.

## If the lookup fails

The view runs as usual, with `lookup().result` empty and the reason in `lookup().error`. That is the right default for a petition and the wrong one for the organizers' pages. `fail_closed=True`, on the extension or on one `block_if`, refuses until answers come back. [Before you go live](https://docs.vpndetection.io/get-started/production?utm_source=readme&utm_medium=referral&utm_campaign=sdk-python-flask) goes through the cases.

The extension logs a failing lookup, each sort once a minute at most: a used-up quota (`quota_exceeded`) and a refused key (`unauthorized` or `forbidden`) as errors, a timeout or a fault on our side as a warning. With a revoked key everybody on a VPN signs as before, so set an alert on `quota_exceeded` and `unauthorized`. An address a proxy wrote with its port is read without it. One that can't be read passes with no line, and only `lookup().error` says so.

## What each signature waits for

At most 2.5 seconds, and only the first time that address turns up in an hour. A failed lookup isn't tried again while somebody is waiting. The cache belongs to the process, so each worker asks for itself. If you would rather ask nobody, [use a file](https://docs.vpndetection.io/get-started/api-or-database?utm_source=readme&utm_medium=referral&utm_campaign=sdk-python-flask).

## Arguments of VPNDetection

| Argument | If you leave it out |
| --- | --- |
| `api_key` | set it, or pass `client`, a `VPNDetection` from the `vpndetection` library with settings of your own |
| `base_url` | our API answers. A stand-in of yours is handy to [rehearse a failure](https://docs.vpndetection.io/get-started/production?utm_source=readme&utm_medium=referral&utm_campaign=sdk-python-flask) |
| `ip_selector` | `request.remote_addr` is looked up |
| `skip` | every request is looked up |
| `block_condition` | nobody is refused |
| `on_blocked` | a refusal is `403` with `{"error": "access denied"}` |
| `fail_closed` | a failed lookup lets the visitor in |
| `allow_bots` | a crawler is judged like anybody else |
| `timeout`, `retries` | 2.5 seconds, no second try |
| `on_missing_field` | `"warn"`: a condition on a field your plan lacks is logged once. `"raise"` turns it into an error on each request, `"ignore"` says nothing |
| `on_warn` | warnings go to the `vpndetection` logger |

A misspelled name raises `TypeError` when the app is built, and a condition that would match everybody, such as `{}`, raises `ValueError`.

## What None says

The field isn't part of your plan, and a condition on it matches nobody. The log names what you can't have, down to a detail such as `vpn.confidence`. Still, [look at an answer to your own key](https://docs.vpndetection.io/get-started/plans-and-fields?utm_source=readme&utm_medium=referral&utm_campaign=sdk-python-flask#a-missing-field-is-not-false) before you rely on one.

```python
lookup().result.is_resproxy  # None on a free key
lookup().result.is_vpn  # True or False
```

## Other Libraries

There are official VPNDetection client libraries available for many languages including PHP, Python, Go, Java, Ruby, and many popular frameworks such as Django, Rails, and Laravel. See our GitHub at https://github.com/vpndetection-io for more.

## About VPNDetection

VPN Detection API: Accurate anonymity detection identifying VPNs, residential proxies, hosting servers, Tor nodes, CDNs, relays and more.

[<picture><source media="(prefers-color-scheme: dark)" srcset="https://s3.vpndetection.io/vpndetection-public/brand/logo-dark.svg"><img src="https://s3.vpndetection.io/vpndetection-public/brand/logo.svg" alt="VPNDetection" height="40"/></picture>](https://vpndetection.io/?utm_source=readme&utm_medium=referral&utm_campaign=sdk-python-flask)

## License

This project is licensed under the [MIT License](LICENSE).
