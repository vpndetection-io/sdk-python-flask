# Changelog

What each release changed for you, newest first. Each line is a commit's summary, linked to its full description and diff. Releases before 2.0.5 are described by their release commits.

## 3.0.16 - 2027-01-01

### Fixes

- Require vpndetection 6.6.2 to reject ambiguous base URLs ([`6dd286a`](https://github.com/vpndetection-io/sdk-python-flask/commit/6dd286a76f2d545c39a6bf45dbf602607fc15822))

## 3.0.15 - 2026-12-29

### Fixes

- Require vpndetection 6.6.1: an address written with its port is no longer let through ([`de65f3b`](https://github.com/vpndetection-io/sdk-python-flask/commit/de65f3b8e9c45580a9d10e1d76a01c56abb38b84))
- Keep the answer on the request object, not on its environ ([`7911fc7`](https://github.com/vpndetection-io/sdk-python-flask/commit/7911fc7a30075b1992e5a57f67d420f0df1d4d99))

## 3.0.14 - 2026-12-28

### Features

- Require vpndetection 6.6.0: a proxy answer says how the address matched ([`1456931`](https://github.com/vpndetection-io/sdk-python-flask/commit/1456931d55a6808d22af23bfaae4f33c52fbcc44))

### Fixes

- An async def on_blocked answers a refused visitor ([`bb1762b`](https://github.com/vpndetection-io/sdk-python-flask/commit/bb1762bdb522cd7e4a183710e9b9babd20432d39))

## 3.0.13 - 2026-12-27

### Fixes

- Require vpndetection 6.5.1: a wrong base URL is logged, and an async skip is refused ([`a92b006`](https://github.com/vpndetection-io/sdk-python-flask/commit/a92b0064f729313fb14b7c4112de09c5de5533cf))
- block_if raises on a request the extension never saw, instead of letting it in ([`d314b2a`](https://github.com/vpndetection-io/sdk-python-flask/commit/d314b2ad45719486f73411f31f1f5c76963ed95f))
- Package metadata: list Python 3.15 ([`f6ea9b1`](https://github.com/vpndetection-io/sdk-python-flask/commit/f6ea9b16f4e39f20c71513f7bfb225d828faa860))
- The answer and a skip are kept with their own request ([`54eb8b2`](https://github.com/vpndetection-io/sdk-python-flask/commit/54eb8b297f3b13ef32b0cb9e985262700a083de8))

## 3.0.12 - 2026-12-25

### Features

- Require vpndetection 6.5.0: text that is no IP address is never looked up ([`06cfb30`](https://github.com/vpndetection-io/sdk-python-flask/commit/06cfb304a0893dfa01d8e20f0e7b3bddf16ce66e))

### Fixes

- A response given as on_blocked is refused where it is set ([`a122e4e`](https://github.com/vpndetection-io/sdk-python-flask/commit/a122e4e9cdf12193f57d3deced5d48ae5428bbfb))

## 3.0.11 - 2026-12-24

### Fixes

- A refused visitor stays refused when on_blocked returns nothing ([`6e816b8`](https://github.com/vpndetection-io/sdk-python-flask/commit/6e816b8422af56f513dac2f3e6aed37956c61747))
- An on_blocked that cannot be called is refused where it is set ([`bc28fb3`](https://github.com/vpndetection-io/sdk-python-flask/commit/bc28fb358b2ff7830f1a546d598654e1ce63b99d))
- Require vpndetection 6.4.0: a failed lookup and a missing key are logged ([`8188807`](https://github.com/vpndetection-io/sdk-python-flask/commit/81888077c44e4fd9f09b851aa56dcfea37cf0df1))

## 3.0.10 - 2026-12-23

### Fixes

- Require vpndetection 6.3.4: a None timeout is 2.5 s, a NaN limit is refused ([`9b99378`](https://github.com/vpndetection-io/sdk-python-flask/commit/9b99378cac3c3d7460567e771786a4bb79a43bf9))

## 3.0.9 - 2026-12-22

### Fixes

- Require vpndetection 6.3.3: one non-public address warning, not one each ([`25f77c9`](https://github.com/vpndetection-io/sdk-python-flask/commit/25f77c97a80fd3948a554e96ba35660b4908ad5b))

## 3.0.8 - 2026-12-21

### Fixes

- Require vpndetection 6.3.2: its dependencies are floored past their advisories ([`c95b712`](https://github.com/vpndetection-io/sdk-python-flask/commit/c95b7126f43c02e00dceba049a1d803dd2afe063))

## 3.0.7 - 2026-12-13

### Fixes

- Require vpndetection 6.3.1: a skip or ip_selector that cannot be called is refused where the middleware is built ([`22ba5c6`](https://github.com/vpndetection-io/sdk-python-flask/commit/22ba5c6f0be8a99ca5fcd21a1a84f86d3976b249))

## 3.0.6 - 2026-12-05

### Features

- Require vpndetection 6.3.0: ISP Proxy IP, and a spent quota logged once a minute ([`1e3ef12`](https://github.com/vpndetection-io/sdk-python-flask/commit/1e3ef12f0279bd4de16d9aa2baa9ffeb4cce0b9e))

## 3.0.5 - 2026-12-02

### Fixes

- Require vpndetection 6.2.3: a tuple of block conditions reads as a list, and one that is no mapping is refused at build ([`ca662cb`](https://github.com/vpndetection-io/sdk-python-flask/commit/ca662cb528af5eff5d4cadb75194a6eaa8d8f492))

## 3.0.4 - 2026-12-02

### Fixes

- Require vpndetection 6.2.2: an empty block condition list is refused at build, a null member reads as absent ([`a6702f3`](https://github.com/vpndetection-io/sdk-python-flask/commit/a6702f35f8cfb806ee1f8a2efc090b513fdc17f9))

## 3.0.3 - 2026-12-01

### Fixes

- Require vpndetection 6.2.1: a middleware retry count is checked at build ([`8ef8211`](https://github.com/vpndetection-io/sdk-python-flask/commit/8ef8211164c3b6c91cd0ce9b0c1cff9cd410012b))

## 3.0.2 - 2026-12-01

### Features

- Require vpndetection 6.2.0: every request names the SDK in its User-Agent ([`846da50`](https://github.com/vpndetection-io/sdk-python-flask/commit/846da508ab84e03bf01f5f0df49327daac22a0f4))

## 3.0.1 - 2026-11-29

### Features

- Require vpndetection 6.1.0: a capped answer raises CappedAnswerError ([`0c4cced`](https://github.com/vpndetection-io/sdk-python-flask/commit/0c4cced9fa33a3f177caf158d3661370d543ab25))

## 3.0.0 - 2026-11-29

### Breaking changes

- Require vpndetection 6.0.0: a capped lookup fails open and is logged once a minute ([`969191c`](https://github.com/vpndetection-io/sdk-python-flask/commit/969191c7c32b8e438f6ce4e1fd476f06cbbc61a1))

## 2.2.7 - 2026-11-29

### Features

- Require vpndetection 5.25.0: an answer without is_vpn reads, and a condition on it is a plan gap ([`3883aea`](https://github.com/vpndetection-io/sdk-python-flask/commit/3883aea1f7cd4377b38798db70515f6aa95e94bf))

## 2.2.6 - 2026-11-27

### Features

- Require vpndetection 5.24.0: a keyless answer without the AS's type reads ([`cf3ee60`](https://github.com/vpndetection-io/sdk-python-flask/commit/cf3ee607eacf08cb22c9b6da55ca84a39c36dfd9))

## 2.2.5 - 2026-11-26

### Fixes

- Require vpndetection 5.23.1: a condition on the verdict is no plan gap for a request that sent no agent ([`da5a188`](https://github.com/vpndetection-io/sdk-python-flask/commit/da5a1880725a54125851d3fd9696ec9b6d3720e6))

## 2.2.4 - 2026-11-26

### Features

- Require vpndetection 5.23.0: allowBots sends only a crawler's User-Agent, at most four an address ([`a6f1723`](https://github.com/vpndetection-io/sdk-python-flask/commit/a6f1723e92bebe4f48a3f7b35c24ea2c5c9f1d4f))

## 2.2.3 - 2026-11-25

### Fixes

- Require vpndetection 5.22.1: doc comments name a paid plan, the entitlement example the Data plan ([`ebf3b17`](https://github.com/vpndetection-io/sdk-python-flask/commit/ebf3b177bac59fdd0637392cc21730372199e71c))

## 2.2.2 - 2026-11-24

### Fixes

- Require vpndetection 5.22.0: a condition on a list member, such as pubproxy.protocols or a web row's port, matches any element ([`a5e5c5e`](https://github.com/vpndetection-io/sdk-python-flask/commit/a5e5c5e0d20fcbd7635c8cb1f148a59b6e8f0c06))

## 2.2.1 - 2026-11-24

### Fixes

- Require vpndetection 5.21.1: a detail's first_seen or last_seen that is not a day is refused ([`60a2fe9`](https://github.com/vpndetection-io/sdk-python-flask/commit/60a2fe9665694e49050cfe488d89aa4f6d8a22b8))

## 2.2.0 - 2026-11-23

### Features

- Require vpndetection 5.21.0: a user agent with a lookup, and allow_bots in the middleware core ([`331cd9b`](https://github.com/vpndetection-io/sdk-python-flask/commit/331cd9bca18bbdec3c4c2908034f480cbdc57354))
- Let a verified crawler through with allow_bots ([`16edaf0`](https://github.com/vpndetection-io/sdk-python-flask/commit/16edaf09216a738fa015bc818ec18d524b9f40e9))

## 2.1.29 - 2026-11-22

### Features

- Require vpndetection 5.20.0: is_bot and bot, and the AS's country and RPKI status required ([`20a94e0`](https://github.com/vpndetection-io/sdk-python-flask/commit/20a94e062c87aa7aaf8fe53ccc137c2f77434e53))

## 2.1.28 - 2026-11-20

### Features

- Require vpndetection 5.19.0: the network, service, company and abuse members ([`9ac3cb7`](https://github.com/vpndetection-io/sdk-python-flask/commit/9ac3cb76bdff86438c76bc45cadefb902e8a8d52))

## 2.1.27 - 2026-11-19

### Fixes

- Require vpndetection 5.18.1: re-pinned to spec 2026.11.18 ([`1d63191`](https://github.com/vpndetection-io/sdk-python-flask/commit/1d63191b2aef8264c00a97d16c7cc7837be6b0da))

## 2.1.26 - 2026-11-18

### Fixes

- Require vpndetection 5.18.0: cap_reached past a paid plan's overage cap ([`679e8b5`](https://github.com/vpndetection-io/sdk-python-flask/commit/679e8b53bb2c892b6caf14a63fe6ca1f1d95ed17))

## 2.1.25 - 2026-11-17

### Fixes

- Require vpndetection 5.17.0: a vocabulary value it was not built with comes back as served, and the plan's name ([`c7c923d`](https://github.com/vpndetection-io/sdk-python-flask/commit/c7c923d34929c7eb32ab00c862f3c3e33b7435ca))

## 2.1.24 - 2026-11-14

### Fixes

- Require vpndetection 5.16.0: is_bogon on every answer, and provider_name beside each provider ([`8897f1b`](https://github.com/vpndetection-io/sdk-python-flask/commit/8897f1b85b26ce726ac2e49eb0c23ca3ebfccf16))

## 2.1.23 - 2026-11-11

### Fixes

- Require vpndetection 5.15.2: Unlimited, the free plan, never the Unlimited tier ([`fbfd2c7`](https://github.com/vpndetection-io/sdk-python-flask/commit/fbfd2c7ca8eb581b6c9981e61b1e189e0153790b))

## 2.1.22 - 2026-11-11

### Fixes

- Require vpndetection 5.15.1: the free plan's daily trial, never a trial key ([`ea039bb`](https://github.com/vpndetection-io/sdk-python-flask/commit/ea039bbe741abf9cd9f4d4b5d3f6db9b0862adc9))

## 2.1.21 - 2026-11-11

### Features

- Require vpndetection 5.15.0: trial_expired on a trial key's answers ([`b18d23a`](https://github.com/vpndetection-io/sdk-python-flask/commit/b18d23a67b9f873ccaf49d148d6de65578feb733))

## 2.1.20 - 2026-11-11

### Fixes

- Require vpndetection 5.14.2: the Unlimited tier and its terms ([`cd77194`](https://github.com/vpndetection-io/sdk-python-flask/commit/cd77194d0d4d41c4b0155d43a55f67742b19970f))

## 2.1.19 - 2026-11-11

### Fixes

- Require vpndetection 5.14.1: plainer words on lookups without a key ([`2e96bbb`](https://github.com/vpndetection-io/sdk-python-flask/commit/2e96bbbf311f93c6c4b14c648be1530e8e9a6d67))

## 2.1.18 - 2026-11-11

### Features

- Require vpndetection 5.14.0: a lookup without a key answers more ([`b66ab04`](https://github.com/vpndetection-io/sdk-python-flask/commit/b66ab04d2f0d1833f4510eec9762634643f302c8))

## 2.1.17 - 2026-11-11

### Fixes

- Require vpndetection 5.13.1: a client concurrency is checked where it is set ([`2b55cfa`](https://github.com/vpndetection-io/sdk-python-flask/commit/2b55cfa1a418a99a14d9d95037767de24751272b))

## 2.1.16 - 2026-11-07

### Features

- Require vpndetection 5.13.0: downloads take the build a webhook names ([`358afbf`](https://github.com/vpndetection-io/sdk-python-flask/commit/358afbf273a7807faa9b16085394d0d19c692530))

## 2.1.15 - 2026-11-06

### Fixes

- Require vpndetection 5.12.4: a device poll ends at its deadline ([`e91fb2d`](https://github.com/vpndetection-io/sdk-python-flask/commit/e91fb2dfe60b6716ff30b010d10757ea0c57f705))

## 2.1.14 - 2026-10-28

### Fixes

- Require vpndetection 5.12.3: a date-time whose T or Z is lowercase is read ([`1a0b641`](https://github.com/vpndetection-io/sdk-python-flask/commit/1a0b6417a903bb88dd022b1b5258506a34a6376a))

## 2.1.13 - 2026-10-26

### Fixes

- Require vpndetection 5.12.2: re-pinned to the 2026.10.25 spec ([`08c77c3`](https://github.com/vpndetection-io/sdk-python-flask/commit/08c77c36fce20b1a15b5815b77283532af6b6709))

## 2.1.12 - 2026-10-25

### Fixes

- Require vpndetection 5.12.1: retry counts and dates are checked ([`dd220f6`](https://github.com/vpndetection-io/sdk-python-flask/commit/dd220f68342359f7c20bd33a999080626e69ed8f))

## 2.1.11 - 2026-10-23

### Fixes

- Require vpndetection 5.12.0, which adds oauth.register ([`f884727`](https://github.com/vpndetection-io/sdk-python-flask/commit/f8847278743b8c2740f5e53ff4dea016e588d08c))

## 2.1.10 - 2026-10-22

### Fixes

- Require vpndetection 5.11.1: a wrong-typed member is a server_error ([`2213a2d`](https://github.com/vpndetection-io/sdk-python-flask/commit/2213a2d8140055b6ff793b4ba6ea7f2662ba6868))

## 2.1.9 - 2026-10-20

### Features

- Require vpndetection 5.11.0: lookup results carry location and asn ([`e347a91`](https://github.com/vpndetection-io/sdk-python-flask/commit/e347a91c3f0f9f8467487cf03b953335deb4e9fa))

## 2.1.8 - 2026-10-19

### Fixes

- Require vpndetection 5.10.0: num_ports and num_proxies in the pubproxy detail ([`c7ced24`](https://github.com/vpndetection-io/sdk-python-flask/commit/c7ced2429460f978dea05ee374919b9b8eafa2a8))

## 2.1.7 - 2026-10-18

### Fixes

- Require vpndetection 5.9.0: is_pubproxy and the pubproxy detail ([`bcf1c47`](https://github.com/vpndetection-io/sdk-python-flask/commit/bcf1c474af70b513d339f6dfec6a8d33d05d3ce6))

## 2.1.6 - 2026-10-17

### Features

- Require vpndetection 5.8.0: OauthMetadata carries registration_endpoint ([`f2af483`](https://github.com/vpndetection-io/sdk-python-flask/commit/f2af483eb0610fbfe43b1cae501fb5945636ebc7))

## 2.1.5 - 2026-10-16

### Fixes

- Require vpndetection 5.7.3: the spec re-pinned to 2026.10.15 ([`1df70b0`](https://github.com/vpndetection-io/sdk-python-flask/commit/1df70b008137578382f1ceca8b993be2725c9361))

## 2.1.4 - 2026-10-15

### Fixes

- Require vpndetection 5.7.2: Retry-After, the key, the base URL and unreadable answers ([`5cade35`](https://github.com/vpndetection-io/sdk-python-flask/commit/5cade3560e8034e61ebb06246713d3cb31ed8abd))

## 2.1.3 - 2026-10-10

### Fixes

- Require vpndetection 5.7.1: the spec re-pinned to 2026.10.09 ([`a7b2970`](https://github.com/vpndetection-io/sdk-python-flask/commit/a7b297016d96f145b571611ab1ee00fcf122d459))

## 2.1.2 - 2026-10-06

### Features

- Require vpndetection 5.7.0: the authorization code sign-in ([`84075cc`](https://github.com/vpndetection-io/sdk-python-flask/commit/84075ccacb9acca92fe38a0d843c655b6f087ba4))

## 2.1.1 - 2026-10-04

### Fixes

- Require vpndetection 5.6.1, re-pinned to spec 2026.10.03 ([`dcb9d10`](https://github.com/vpndetection-io/sdk-python-flask/commit/dcb9d10e9ccce93ba8797d70e23749601a133455))

## 2.1.0 - 2026-10-03

### Features

- Add block_if, a decorator refusing one view to a visitor matching a condition ([`a376d74`](https://github.com/vpndetection-io/sdk-python-flask/commit/a376d74867e3e8f6b785dd67bda86507554b033d))

## 2.0.9 - 2026-10-02

### Fixes

- Require vpndetection 5.5.3: a long Retry-After or timeout no longer raises OverflowError ([`438e0ed`](https://github.com/vpndetection-io/sdk-python-flask/commit/438e0ed957e5c9c918cf11e2547c5bbee43abe56))

## 2.0.8 - 2026-09-29

### Fixes

- Require vpndetection 5.5.2: 26 more reserved ranges are answered locally ([`64c2a46`](https://github.com/vpndetection-io/sdk-python-flask/commit/64c2a461290a6a9bed3db6be17a51df93950fcfb))

## 2.0.7 - 2026-09-28

### Fixes

- Require vpndetection 5.5.1: IPv4-mapped visitors are looked up, not waved through ([`a946afc`](https://github.com/vpndetection-io/sdk-python-flask/commit/a946afc6955f6261da401c03c6d418d2f678d065))

## 2.0.6 - 2026-09-27

### Features

- Require vpndetection 5.5.0: OauthMetadata carries client_id_metadata_document_supported ([`4d6b906`](https://github.com/vpndetection-io/sdk-python-flask/commit/4d6b906b30b98635d4e79c650ade22543d55799e))

## 2.0.5 - 2026-09-25

### Fixes

- Raise the base floor to vpndetection 5.4.2 ([`5edfe0e`](https://github.com/vpndetection-io/sdk-python-flask/commit/5edfe0ee9bb73000cdd658f7e31d412bb0d69e47))
