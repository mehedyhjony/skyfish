# skyfish

Social engineering campaign planner for authorized engagements. It plans the
targets, refuses to render a lure the dossier cannot support, logs each contact,
collects open/click/submit/report events, and reports rates with timing.

It is not a mail server: there is no transport, no SMTP, no inbox. It can host a
cloned landing page, but it never stores what a form submits — the submit route
records the event, discards the body unread, and bounces the target to the real
site.

Python 3.11+, standard library only. No dependencies to install.

## Scope

Run it against targets you have written authorization to test. The tooling
enforces dossier completeness; it cannot enforce your rules of engagement.

## Install

```sh
make install      # symlink ~/.local/bin/skyfish -> ./skyfish-cli
make uninstall
```

`~/.local/bin` is on the default PATH for most Linux user accounts; the target
prints a PATH line if it is not. Once installed, `skyfish` works from any
directory.

**বাংলায় পুরো নির্দেশিকা:** [`GUIDE.bn.md`](GUIDE.bn.md) — ইনস্টল থেকে রিপোর্ট
পর্যন্ত, প্রতিটা কমান্ডের উদাহরণ আর আসল আউটপুট সহ।

## Quickstart

Run from the project root with `python3 -m skyfish`, from the project directory
with `./skyfish-cli`, or from anywhere after `make install` with `skyfish`. The
launcher follows its own symlink chain, so an installed link still finds the
package.

The campaign database lives at `~/.local/share/skyfish/skyfish.db` by default,
so the same campaign is visible whatever directory you run from. Override with
`--db` or `$SKYFISH_DB`.

```sh
python3 -m skyfish init
python3 -m skyfish target add --campaign acme --name "Dana Whitfield" \
  --preferred-name Dana --email dana@example.test --title "Support Analyst" \
  --team "Service Desk" --manager "R. Okonjo" --tools "Okta, Jira" \
  --timezone "Europe/London" --hours "09:00-17:30" --employee-id E4412 \
  --office Leeds --start-date 2023-04-11
```

Campaign-wide values are set once and reused by every template:

```sh
python3 -m skyfish constant set --campaign acme --key sender_name --value "M. Reyes"
python3 -m skyfish constant set --campaign acme --key sender_org  --value "Northwind"
python3 -m skyfish constant set --campaign acme --key deadline    --value "14:00"
```

Check what the dossier supports before writing anything to a target:

```sh
python3 -m skyfish target check --campaign acme --name "Dana Whitfield"
python3 -m skyfish render --campaign acme --target "Dana Whitfield" --template email_invoice
```

Log the contact, which mints the tracking token:

```sh
python3 -m skyfish touch add --campaign acme --target "Dana Whitfield" \
  --template email_invoice --lever urgency --base-url http://127.0.0.1:8080
```

Run the collector and point the delivery at the printed URLs:

```sh
python3 -m skyfish serve --port 8080 --redirect https://example.test/x
```

Then the report:

```sh
python3 -m skyfish report --campaign acme --out report.md
```

`make demo` runs the whole sequence against a throwaway database.

## Cloning a landing page

`clone` fetches one page, copies its images/stylesheets/fonts into a local
bundle, rewrites every reference, and points all forms at the collector's submit
route.

```sh
python3 -m skyfish clone --url https://login.example.test/ --out site/
python3 -m skyfish serve --page site/ --redirect https://login.example.test/ --port 8080
```

Then serve the page per target at `http://127.0.0.1:8080/p/<token>/`. The token
is substituted into the form action, so a submit lands on `/s/<token>`, records
the event, and 303s the browser to `--redirect` — the real page.

What the cloner does to a modern page:

| Element | Treatment |
| --- | --- |
| `<script>` | stripped by default (`--keep-scripts` keeps and downloads them) |
| inline `on*` handlers | stripped — they rarely survive a clone and often fire |
| `integrity` / `nonce` | stripped, the bytes no longer match |
| `<base href>` | removed, it would rewrite every relative path |
| `img`, `link`, `source`, `video`, `audio`, `input[src]` | downloaded to `assets/` and rewritten |
| stylesheet `url(...)` | resolved to absolute, downloaded, referenced as a sibling |
| `<a href>` | left alone; links are not mirrored |
| `<form>` | action set to `/s/{{token}}`, `method="post"` added if missing |

Failures fail soft: an asset that cannot be fetched keeps its absolute URL and
is listed in `clone.json`, so the page still renders.

```
site/
├── index.html
├── clone.json     source, counts, assets saved, assets left remote
└── assets/        hashed filenames, one file per fetched resource
```

The page is served under `/p/<token>/` with a trailing slash so relative paths
resolve; the bare `/p/<token>` 301s to it. Requests that resolve outside the
bundle directory return 404.

Note the fetch: the cloner will request any URL you give it, including internal
addresses. Point it only at sites you are authorized to copy.

## Banner and menu

Running `skyfish` with no arguments prints the banner and the command menu:

```
##### #   # #   # ##### ##### ##### #   #
#     #  #   # #  #       #   #     #   #
####  ###     #   ####    #   ####  #####
    # #  #    #   #       #       # #   #
##### #   #   #   #     ##### ##### #   #
-----------------------------------------
  skyfish 1.1.0  social engineering campaign planner / authorized engagements only

  usage: skyfish <command> [options]
  commands
    init       create the campaign database
    ...
```

The menu is generated from the parser, so a new command appears in it without
a second edit. Colour is used only on a TTY and honours `NO_COLOR`.

| Flag | Effect |
| --- | --- |
| `--banner` | print the banner before a command (`skyfish --banner report ...`) |
| `--version` | print `skyfish <version>` |
| no arguments | banner + menu, exit 0 |

The banner never prints during a normal command, so scripts and pipelines stay
clean.

## Menu, wizard, tunnel

`skyfish menu` is a numbered front door over the same command functions:

```
  1  campaign   add or update a target
  2  constants  set campaign-wide values
  3  check      run the dossier gate
  4  clone      clone a landing page
  5  touch      log a touch and print links
  6  serve      run the collector
  7  page       run the collector with a cloned page
  8  report     write the campaign report
  9  tunnel     expose the collector through a tunnel
 10  doclab     document samples, scanner, delivery
  0  quit       exit
```

`skyfish wizard` runs the whole setup in one pass: target, campaign constants,
template, lever, then any gate gaps it still finds, then an optional clone, then
the touch. The gap list is read from the same `render.gate` the CLI uses, so the
wizard cannot mint a touch the gate would refuse.

`skyfish tunnel --port 8080` wraps a tunneler you already installed and prints
the public base URL to pass to `touch add --base-url`:

```sh
skyfish tunnel --list          # what is installed
skyfish tunnel --port 8080     # cloudflared / ngrok / bore, first found
```

Supported: `cloudflared`, `ngrok`, `bore`. Nothing is bundled, downloaded, or
installed on your behalf.

## Teaching lab

`skyfish lab` stands up the whole chain on loopback: a fictional target login
page, a clone of it, a seeded token, and the collector. One command, nothing
leaves the machine.

```sh
skyfish lab --page northwind_sso      # or acme_pay, contoso_vpn
```

```
  target    http://127.0.0.1:8090/login   the real site
  clone     /home/kali/skyfish/lab/clone
  phishing  http://127.0.0.1:8080/p/<token>/   what the learner gets
  submit    POST /s/<token> -> target /welcome
  report    skyfish report --campaign lab
```

The three shipped pages are fictional brands — Northwind staff portal, Acme Pay
checkout, Contoso VPN gateway — each self-contained with inline CSS, so a clone
needs no network at all. `LAB.md` is the instructor guide: six exercises,
detection table, hardening matrix, debrief questions, marking scheme.

## Document lab

`skyfish doclab` covers the other half of the delivery chain: the file, not the
link. Seven samples, a static indicator scanner, and a loopback server that
records a document fetch as an open event.

```sh
skyfish doclab --write ./doclab          # write the sample set
skyfish doclab --scan ./doclab/launch_action.pdf
skyfish doclab --port 8099               # write + serve + record fetches
```

```
  doclab — 7 samples in /home/kali/skyfish/doclab

  openaction_js.pdf  pdf  781 bytes
          54  /OpenAction    action on open
         293  /JavaScript    JavaScript action
         305  /JS            JS action
  polyglot.gif.zip  gif  187 bytes
          43  PK           appended zip archive
  script.svg  svg  329 bytes
         245  <script        inline script
```

| Sample | Demonstrates |
|---|---|
| `openaction_js.pdf` | `/OpenAction` → `/JavaScript` — code path on open |
| `launch_action.pdf` | `/Launch` — the class that ran a local binary |
| `embedded_file.pdf` | `/EmbeddedFile` — carrier for a second stage |
| `uri_action.pdf` | `/URI` — outbound callback, delivery confirmation |
| `polyglot.gif.zip` | valid GIF and valid ZIP in one file |
| `script.svg` | inline script; runs on navigation, not as `<img>` |
| `comment.jpg` | JPEG COM segment carrying a URL, no pixel data |

Every sample is structurally real and functionally inert: the only payload in the
set is an `alert()` dialog, and `test_no_sample_contains_a_real_exploit_primitive`
asserts no shellcode, no `/bin/sh`, no encoded PowerShell. They teach what a
weaponised document *looks like* to a scanner, which is the skill that transfers;
they do not carry a working exploit, which is the thing that does not.

`--port` serves the set on `127.0.0.1` and writes an `open` event per sample
fetch, so a document campaign lands in the same report as a link campaign:

```sh
skyfish doclab --port 8099
curl -s -o /dev/null http://127.0.0.1:8099/openaction_js.pdf
skyfish report --campaign lab        # Opened 1 / 100.0%
```

## What it does not do

- **No bundled clones of third-party login pages.** `clone` fetches the URL you
  give it. There is no gallery of consumer-service templates to pick from.
- **No credential storage.** The submit route records that a form was completed
  and discards the body unread; a test asserts a posted password never reaches
  the database.
- **No working document exploit.** `doclab` ships the structure of a weaponised
  file — auto-run actions, launch actions, embedded payloads, polyglot trailers —
  with an `alert()` where the payload would be. A real image or PDF RCE is a bug
  in one parser version; shipping it would be shipping a weapon, not a lesson.
- **No mail transport.** Delivery is yours — this box plans, hosts, and measures.

## Commands

| Command | Purpose |
| --- | --- |
| `init` | create the campaign database |
| `target add` | add or update a dossier (`--name` plus any dossier flags) |
| `target list` / `target show` | inspect dossiers |
| `target check` | run the dossier gate against every template |
| `constant set` / `constant list` | campaign-wide template values |
| `template list` / `template show` | inspect the template library |
| `render` | render a lure or pretext sheet for one target |
| `touch add` / `touch list` | log a contact attempt and mint a token |
| `event add` | record an event by hand (phone, in-person) |
| `report` | write the markdown campaign report |
| `serve` | run the event collector (and optionally the cloned page) |
| `clone` | fetch a landing page into a local bundle |
| `menu` | interactive menu over the same commands |
| `wizard` | guided setup: target, constants, gaps, clone, touch |
| `tunnel` | expose the collector through an installed tunneler |
| `lab` | local teaching lab: target app, clone, collector, token |
| `doclab` | malicious-document lab: samples, indicator scanner, local delivery |
| `export` | dump a campaign as JSON |

Global flags: `--db` (default `$SKYFISH_DB` or
`~/.local/share/skyfish/skyfish.db`), `--templates` (default
`$SKYFISH_TEMPLATES` or `./templates`), `--banner`, `--version`.

## Dossier fields

`name`, `preferred_name`, `email`, `phone`, `title`, `tenure_months`, `manager`,
`team`, `tools`, `timezone`, `hours`, `recent_activity`, `comm_style`,
`employee_id`, `office`, `start_date`.

The gate unions the manifest's `fields` with every `{{placeholder}}` in the
template file. A missing dossier field blocks the template; a missing
engagement constant is listed so it can be set once per campaign.

## Template anatomy

```
templates/
  manifest.json          kind, path, channel, levers, dossier fields
  pretext/*.json         role, reason, pressure, answers, exit, abort
  lure/*.txt             email bodies, SMS, call and in-person scripts
```

Placeholders are `{{snake_case}}`. Pretext sheets are JSON and render
recursively, so nested `answers` blocks fill too.

Adding a template: drop the file in, add a manifest entry, run
`target check`. Every shipped template is exercised by
`tests/test_render.py`, which fails if any placeholder survives rendering.

## Metrics

| Metric | Definition |
| --- | --- |
| Sent | touches logged |
| Opened | first `open` event per token |
| Clicked | first `click` event per token |
| Submitted | first `submit` event per token |
| Reported | first `report` event, or `reported_at` set on the touch |
| Time to first click | median of `click.at − sent_at` |
| Time to first report | median of `report.at − sent_at` |

Repeat events never inflate counts; only the earliest per token and kind is
used. Report rate is the control metric the report leads with.

## Collector routes

| Route | Method | Event | Response |
| --- | --- | --- | --- |
| `/t/<token>.gif` | GET | open | 1×1 GIF, `no-store` |
| `/c/<token>` | GET | click | 302 to `--redirect` |
| `/p/<token>/` | GET | — | cloned `index.html`, `{{token}}` filled |
| `/p/<token>/<file>` | GET | — | bundle asset, path confined to the bundle |
| `/s/<token>` | POST | submit | 303 to `--redirect`, body discarded unread |
| `/r/<token>` | POST | report | 204 |
| `/healthz` | GET | — | 200 |

Unknown tokens return 404 so scanners cannot pollute the campaign. The server
binds `127.0.0.1` by default; `--host 0.0.0.0` exposes it deliberately.
`--quiet` drops per-request logging.

## Layout

```
skyfish/
  cli.py       argument parsing and command bodies
  banner.py    startup banner (five-row block font, ASCII)
  clone.py     landing-page fetch, rewrite, and local bundle
  db.py        schema, connection, dossier field list
  doclab.py    malicious-document samples, indicator scanner, delivery server
  lab.py       local teaching lab (target, clone, token, collector)
  menu.py      numbered interactive front door
  wizard.py    guided campaign setup
  render.py    template loading, placeholder resolution, dossier gate
  metrics.py   rates, medians, per-lever and per-channel breakdowns
  report.py    markdown report
  server.py    token-scoped event collector and cloned-page host
  tunnel.py    wrapper over an installed tunneler
skyfish-cli    launcher, runs from any directory
templates/     manifest, pretext sheets, lure templates, lab pages
LAB.md         instructor guide: exercises, detection, hardening
GUIDE.bn.md    বাংলা ব্যবহার নির্দেশিকা (full walkthrough in Bangla)
tests/         gate, metrics, banner, clone, collector, menu, wizard, tunnel, lab, doclab
scripts/demo.py
```

## Tests

```sh
make test     # unittest suite, 87 cases
make check    # byte-compile every module
```

CI runs both on Python 3.11, 3.12, and 3.13 — see `.github/workflows/tests.yml`.

## Publish

```sh
./scripts/publish.sh --private     # default
./scripts/publish.sh --public
```

Creates the repository under your account and pushes `main`. It needs a token
with the `repo` scope; either export `GITHUB_TOKEN` or paste it at the hidden
prompt. The token reaches git through an askpass helper, so it never lands in
`.git/config` or the remote URL.

`--name` and `--desc` override the repository name and description. Re-running
the script pushes into the existing repository instead of failing.

## Troubleshooting

**`ImportError: attempted relative import with no known parent package`** — you
ran `python3 cli.py` from inside `skyfish/` with an older copy, or with the
package path shadowed. Use `python3 -m skyfish` from the project root, or
`./skyfish-cli`. The module shims direct execution, so a fresh `python3 cli.py`
works too.

**`unknown template`** — the name must match a key in `templates/manifest.json`.
`template list` prints them.

**`gate: ... missing ...`** — the dossier or the campaign constants cannot fill
every placeholder. `target check` separates the two: dossier gaps block, constant
gaps are set once with `constant set`.

**`no such target`** — `target add` keys on campaign plus exact `--name`.
`target list` shows the stored spelling.

**Report shows `no touches`** — events attach to touches, not to targets. Log the
contact with `touch add` first.
