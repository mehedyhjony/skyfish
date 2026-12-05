# skyfish lab — instructor guide

A self-contained phishing-simulation exercise that runs entirely on
`127.0.0.1`. Learners see the whole chain — clone, token, lure, click, submit,
detection — without a real service, a real brand, or a real credential anywhere
in the loop.

**Scope rule for the class:** every page in `templates/pages/` is fictional
(Northwind, Acme, Contoso). Nothing in the lab touches the internet. If a learner
asks to clone a real site, the answer is the same one the tool gives: the lab
exists so you never need to.

The document lab (`skyfish doclab`) follows the same rule from the other
direction: the samples reproduce the *structure* of a weaponised file and carry
no working exploit. A real image or PDF RCE is a specific bug in a specific
parser version; handing a class a live one would be handing them a weapon with a
CVE number attached. They learn more from the structure and the scanner.

---

## Setup (5 minutes)

```sh
cd ~/skyfish
make install          # if not already installed
skyfish lab --page northwind_sso
```

Output:

```
  lab up — everything bound to 127.0.0.1
  target    http://127.0.0.1:8090/login   the real site
  clone     /home/kali/skyfish/lab/clone   0 assets, 0 scripts stripped
  phishing  http://127.0.0.1:8080/p/cf8676.../   what the learner gets
  submit    POST /s/cf8676... -> target /welcome
  database  ~/.local/share/skyfish/skyfish.db
  report    skyfish report --campaign lab
```

Three things are running:

| Component | Port | Role |
|---|---|---|
| Target app | 8090 | the "real" login page the learner will copy |
| Cloned page | 8080 | served per token at `/p/<token>/` |
| Collector | 8080 | records open / click / submit / report |

`ctrl-c` stops all three. `--page` chooses `northwind_sso` (staff portal),
`acme_pay` (card checkout), or `contoso_vpn` (gateway with OTP).

---

## Exercise 1 — clone the target (15 min)

**Objective:** see what a page clone actually is, and what it changes.

```sh
skyfish clone --url http://127.0.0.1:8090/login --out /tmp/clone-demo
cat /tmp/clone-demo/clone.json
```

Ask them to answer, from the files:

1. Which files were fetched, and which were skipped?
2. What did the tool change about the `<form>`?
3. What was stripped, and why would a real attacker strip it?

**Expected observations:** the form action became `/s/{{token}}`, `method="post"`
was added if absent, and `integrity`/`on*` attributes are gone. The
`{{token}}` is the teachable moment — a static clone cannot tell two victims
apart; a tokenised clone can.

**Debrief question:** the clone is byte-for-byte a login page. What is the only
difference between this and the real thing?

---

## Exercise 2 — the token (10 min)

**Objective:** understand per-target tracking and why it matters to a defender.

```sh
skyfish target add --campaign lab --name "Learner One" --preferred-name Learner \
  --email learner@example.test --title Analyst --team Operations
skyfish touch add --campaign lab --target "Learner One" \
  --template email_invoice --lever urgency --base-url http://127.0.0.1:8080
```

Four URLs come back: open, click, submit, report. Ask:

- Why does the open pixel exist at all? What does it prove that a click does not?
- What can a defender do with the token in the URL that they could not do with a
  shared link?

**Expected answer:** the token is an identifier. It lets the operator attribute
behaviour, and it lets the defender correlate a report to a specific lure.

---

## Exercise 3 — what the collector keeps (15 min)

**Objective:** distinguish "recorded an event" from "stole a credential".

```sh
curl -s http://127.0.0.1:8080/p/<token>/ | grep action
curl -s -o /dev/null -w '%{http_code} -> %{redirect_url}\n' \
  -X POST -d 'username=learner&password=Sup3rSecret!' http://127.0.0.1:8080/s/<token>
skyfish report --campaign lab
```

They will see `303 -> http://127.0.0.1:8090/welcome` and a submit count of 1.

Now make them prove the password is gone:

```sh
sqlite3 ~/.local/share/skyfish/skyfish.db \
  "select * from events where kind='submit';"
grep -r "Sup3rSecret" ~/.local/share/skyfish/ || echo "not stored"
```

**Teaching point:** the metric is *that* a form was completed, not *what* was in
it. This is the design decision that separates a simulation platform from a
harvesting kit, and it is the first thing to check in any tool you are asked to
run.

---

## Exercise 4 — detection (20 min)

**Objective:** find the lure from the defender's side.

Give learners the phishing URL only, plus access to the collector's stdout. Ask
them to list, in order, every observable signal:

| Signal | Where it shows |
|---|---|
| Host differs from the real service | URL bar, `Referer` header |
| Path shape `/p/<32 hex>/` | request log |
| Form action points at a different host | page source, `action=` |
| POST to `/s/<token>` with no session cookie | request log |
| Redirect to the real site after submit | 303 in the log |
| Open pixel fetched before the page | `/t/<token>.gif` in the log |

**Debrief:** which of these would a user see? Which only a defender sees? Which
survive a polished clone (hint: the URL and the POST body, not the pixels).

---

## Exercise 5 — hardening (20 min)

**Objective:** map each stage to a control that stops it.

| Stage | Control | What the learner should be able to say |
|---|---|---|
| Clone exists | Brand monitoring, takedown | How would you find it before a user does? |
| Link delivered | Mail authentication (SPF/DKIM/DMARC), link rewriting | Which header proves the sender? |
| Page visited | DNS/URL filtering, certificate pinning | Why does a lookalike domain still get a valid padlock? |
| Credential entered | FIDO2 / passkeys | Why does a cloned page fail against a passkey but succeed against a password + OTP? |
| Session used | Device binding, conditional access | What makes a stolen cookie useless? |
| User unsure | Report button, MFA fatigue policy | What is the cost of a false report vs a missed one? |

The passkey row is the one worth dwelling on: the clone relays a password
because a password is replayable. A passkey is bound to the origin and is not.

---

## Exercise 6 — the report (15 min)

```sh
skyfish report --campaign lab --out lab-report.md
```

Have each learner write three sentences: what was sent, what happened, what
control would have caught it. Reject any sentence that says "could potentially".
The report is the deliverable; the click rate is only evidence.

---

## Exercise 7 — the file is the delivery vehicle (30 min)

**Objective:** move from link-based to document-based delivery, and see that the
file itself carries the attack.

```sh
skyfish doclab --write ./doclab
skyfish doclab --scan ./doclab/openaction_js.pdf
skyfish doclab --scan ./doclab/polyglot.gif.zip
```

Then serve the set and open it from a phone on the same network — or an emulator:

```sh
skyfish doclab --port 8099
```

Have learners fill this in from `--scan` output alone, before opening anything:

| Sample | Indicator | What it would do if the viewer honoured it |
|---|---|---|
| `openaction_js.pdf` | `/OpenAction` → `/JavaScript` | run script on open |
| `launch_action.pdf` | `/Launch` | start a local program |
| `embedded_file.pdf` | `/EmbeddedFile` | carry a second file |
| `uri_action.pdf` | `/URI` | call out to an attacker host |
| `polyglot.gif.zip` | `PK\x03\x04` at offset 43 | pass an extension check, unpack as an archive |
| `script.svg` | `<script>` | execute in the viewer's origin on navigation |
| `comment.jpg` | COM segment with a URL | beacon without any image data |

**Debrief:** which of these need a memory-corruption bug to be dangerous, and
which are dangerous with no bug at all? (Answer: only the first four *as
exploits* need a bug; the SVG script and the polyglot need none — they abuse
trust, not memory.)

**The honest part of the lesson:** none of these samples exploit anything. The
`/Launch` sample is blocked by every current viewer. The `/JavaScript` sample
raises an alert. That is the point — a document with the *shape* of a weapon is
still just a document. The scanner flags structure; only a specific unpatched
bug turns structure into execution.

---

## Exercise 8 — what real document RCE looks like (25 min)

**Objective:** map the sample structure onto real, named vulnerabilities, so the
class recognises the pattern instead of memorising a payload.

| CVE | Target | Mechanism | Sample analogue |
|---|---|---|---|
| CVE-2021-30860 (FORCEDENTRY) | Apple CoreGraphics | integer overflow parsing a crafted PDF/JBIG2 stream | `embedded_file.pdf` + `/JBIG2Decode` |
| CVE-2023-41064 (BLASTPASS) | Apple ImageIO | buffer overflow in image parsing, triggered by an image received in a message | `comment.jpg` (image arrives with no user action) |
| CVE-2023-4863 | libwebp (Chrome, Electron, many apps) | heap buffer overflow decoding a WebP image | any image sample — the payload is the decoder |
| CVE-2020-15999 | FreeType, via embedded font | heap buffer overflow in font handling inside a PDF | `embedded_file.pdf` |

Ask them to answer, in writing:

1. In each row, what did the victim *do*? (Open a message. Nothing else.)
2. What did the vendor have to patch — the document, or the parser?
3. Why does "don't open untrusted files" fail as the only control for BLASTPASS?

**Expected conclusion:** the file is not the vulnerability. The parser is. A
document-format control that only looks at extensions misses every one of these,
because the file is a valid image or a valid PDF right up to the byte that
overflows.

---

## Exercise 9 — mobile-side detection and response (20 min)

**Objective:** what a defender can actually see on a phone, where there is no
EDR and no proxy.

Run `skyfish doclab --port 8099` and fetch a sample from a phone on the lab
network while watching the server log. Then have learners list what is
observable at each layer:

| Layer | Observable on a phone | Observable on the server |
|---|---|---|
| Network | connection to a bare IP or odd port | source IP, User-Agent, timestamp |
| Request | URL path and file name | which sample, in what order |
| File | quarantine, "download complete" prompt | — |
| Viewer | crash, restart, heat, battery drain | — |
| Post-exploit | new profile, unknown app, reauth prompt | callback if the sample has one |

**Debrief:** the server sees the fetch; the phone sees almost nothing. That
asymmetry is why image-based delivery is favoured — it produces one log line on
the attacker side and zero on the victim side. The controls that survive are
platform-level: message filtering, Lockdown Mode, and rapid patching, not user
vigilance.

**Hardening matrix for this exercise:**

| Stage | Control | Why it works here |
|---|---|---|
| Delivery | message filtering, attachment stripping | removes the file before the parser sees it |
| Parse | OS and app patching | the bug is in the decoder, so the patch is the fix |
| Exploit mitigation | Lockdown Mode, hardened runtime, sandbox | narrows what a successful parse can reach |
| Persistence | MDM app inventory, profile alerts | a new profile is visible; a new app is visible |
| Detection | network egress monitoring, crash telemetry | the callback and the crash are the only loud signals |

---

## Instructor notes

- **Reset between cohorts.** `skyfish lab` clears the previous lab touches and
  mints a fresh token on every start; the database keeps the history of other
  campaigns, so use a throwaway `--db` if you want a clean slate:
  `skyfish lab --db /tmp/cohort-7.db`.
- **Do not tunnel.** `skyfish tunnel` exists for authorized remote engagements.
  In a classroom the exercise is stronger when the link is obviously loopback.
- **Never substitute a real brand** to make the demo "more realistic". The
  realism comes from the form, the flow, and the token — not the logo. A clone of
  a real payment provider is a fraud artifact the moment it exists, whatever the
  lesson plan says.
- **Marking scheme suggestion:** 40% correct observation from artifacts, 30%
  detection table, 30% report quality. Click rate is not marked — it measures the
  lure, not the learner.

---

## Learning outcomes

By the end, a learner can:

1. Explain the difference between a clone, a lure, and a collector.
2. Trace a submission from form action to event record and back to the redirect.
3. List six detection signals and say which are user-visible.
4. Explain why a password + OTP is replayable and a passkey is not.
5. Read a document's structure with a scanner and name what each indicator does.
6. Explain why a document RCE is a parser bug, not a file-type problem.
7. Write a finding with impact, evidence, and a control that closes it.
