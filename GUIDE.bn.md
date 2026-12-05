# skyfish — বাংলা ব্যবহার নির্দেশিকা

এই ফাইলটা `README.md`-এর বাংলা ব্যাখ্যা। ইংরেজি README-টা রেফারেন্স; এইটা শেখার
জন্য। প্রতিটা কমান্ডের পাশে আসল আউটপুট দেওয়া আছে, তাই কমান্ড চালিয়ে মিলিয়ে
দেখতে পারবেন।

> **skyfish কী:** একটা সোশ্যাল ইঞ্জিনিয়ারিং ক্যাম্পেইন প্ল্যানার। এটা ক্যাম্পেইন
> সাজায়, লুর (প্ররোচনার বার্তা) রেন্ডার করে, লিংক/পেজ হোস্ট করে, আর কে খুললো —
> কে ক্লিক করলো — কে সাবমিট করলো তা গুনে রিপোর্ট বানায়।
>
> **কী করে না:** পাসওয়ার্ড রাখে না, মেইল পাঠায় না, রেডি-মেড লগইন পেজের গ্যালারি
> নেই। এটা শুধু **অনুমোদিত (authorized) এনগেজমেন্ট** আর **ক্লাসরুম ল্যাব**-এর
> জন্য।

---

## ১. ইনস্টল

```sh
cd ~/skyfish
make install
skyfish --version
```

আউটপুট:

```
skyfish 1.5.0
```

`make install` যা করে: `~/.local/bin/skyfish` নামে একটা সিমলিংক বানায়, যেটা
প্রজেক্টের `skyfish-cli`-কে দেখায়। `~/.local/bin` সাধারণত PATH-এ থাকে, তাই
যেকোনো ডিরেক্টরি থেকে `skyfish` লিখলেই চলে।

PATH-এ না থাকলে:

```sh
export PATH="$HOME/.local/bin:$PATH"
```

### ইনস্টল ছাড়া চালানোর তিন উপায়

| উপায় | কোথা থেকে | কমান্ড |
|---|---|---|
| মডিউল | প্রজেক্ট রুট | `python3 -m skyfish` |
| লঞ্চার | প্রজেক্ট ডিরেক্টরি | `./skyfish-cli` |
| ইনস্টল করা | যেকোনো জায়গা | `skyfish` |

তিনটাই একই জিনিস চালায়। প্রথমবার শেখার সময় `skyfish` ব্যবহার করুন, কম লেখা।

---

## ২. ডেটাবেস কোথায় থাকে

ডিফল্ট পাথ:

```
~/.local/share/skyfish/skyfish.db
```

মানে — আপনি যে ডিরেক্টরি থেকেই চালান, একই ক্যাম্পেইন দেখতে পাবেন। আগে ডেটাবেস
`./skyfish.db` ছিল, তাই ডিরেক্টরি বদলালে ক্যাম্পেইন "হারিয়ে যেত"।

আলাদা ডেটাবেস চাইলে (যেমন প্রতি ব্যাচের জন্য):

```sh
skyfish --db /tmp/cohort-7.db target list --campaign lab
```

অথবা এনভায়রনমেন্ট ভেরিয়েবল:

```sh
export SKYFISH_DB=/tmp/cohort-7.db
```

> **নিয়ম:** `--db` সবসময় **সাবকমান্ডের আগে** বসে। `skyfish --db x.db report ...`
> ঠিক, `skyfish report --db x.db` ভুল।

---

## ৩. মূল শব্দগুলো আগে বুঝে নিন

এই আটটা শব্দ না বুঝলে বাকি সব এলোমেলো লাগবে।

| শব্দ | বাংলায় | মানে |
|---|---|---|
| **campaign** | ক্যাম্পেইন | একটা এনগেজমেন্টের নাম-স্থান। সব ডেটা এর ভিতরে। |
| **target** | টার্গেট | একজন ব্যক্তি। নাম, পদ, ইমেইল, টিম ইত্যাদি। |
| **dossier** | ডসিয়ার | টার্গেট সম্পর্কে যত তথ্য আছে তার সব। |
| **constant** | কনস্ট্যান্ট | পুরো ক্যাম্পেইনে একই থাকা মান — প্রেরকের নাম, ডেডলাইন, সিস্টেমের নাম। |
| **template** | টেমপ্লেট | বার্তার খসড়া। ভিতরে `{{placeholder}}` থাকে। |
| **gate** | গেট | "এই টেমপ্লেট রেন্ডার করার মতো তথ্য আছে তো?" — এই যাচাই। |
| **touch** | টাচ | একটা যোগাযোগের প্রচেষ্টা। এটাই টোকেন বানায়। |
| **token** | টোকেন | ৩২ অক্ষরের ইউনিক আইডি। কোন লিংক কে পেল তা আলাদা করে। |
| **lever** | লিভার | প্ররোচনার কৌশল — urgency, authority, curiosity। |
| **channel** | চ্যানেল | মাধ্যম — email, sms, phone, in-person। |
| **event** | ইভেন্ট | open / click / submit / report — চারটা ঘটনা। |

**সবচেয়ে গুরুত্বপূর্ণ ধারণা:** `touch` বানালে একটা `token` তৈরি হয়। ওই টোকেন
দিয়ে চারটা আলাদা URL পাওয়া যায়। কেউ লিংকে ঢুকলে সেই টোকেন দিয়েই রেকর্ড হয় —
তাই ২০ জনকে একই লিংক দিলেও কে কী করলো আলাদা করা যায়।

---

## ৪. প্রথম ক্যাম্পেইন — ধাপে ধাপে

নিচের উদাহরণটা পুরোটাই কাল্পনিক (`example.test`), কপি করে চালাতে পারবেন।

### ধাপ ১ — ডেটাবেস তৈরি

```sh
skyfish init
```

```
initialised /home/kali/.local/share/skyfish/skyfish.db
```

### ধাপ ২ — টার্গেট যোগ করুন

```sh
skyfish target add --campaign acme \
  --name "Dana Whitfield" \
  --preferred-name Dana \
  --email dana@example.test \
  --title "Support Analyst" \
  --team "Service Desk" \
  --manager "R. Okonjo" \
  --office "Leeds"
```

```
added Dana Whitfield in acme
```

সব ফ্লাগ লাগবে না। শুধু `--campaign` আর `--name` বাধ্যতামূলক। বাকিগুলো পরে
`target add` আবার চালিয়ে যোগ করা যায় — একই নাম দিলে আপডেট হয়।

দেখুন:

```sh
skyfish target list --campaign acme
```

```
NAME                         PREF       TITLE                    TEAM               EMAIL
Dana Whitfield               Dana       Support Analyst          Service Desk       dana@example.test
```

### ধাপ ৩ — গেট চালান (সবচেয়ে দরকারি ধাপ)

```sh
skyfish target check --campaign acme --name "Dana Whitfield"
```

```
dossier gate: Dana Whitfield (acme)
  ready  callback_notice          constants: callback_number, case_ref, ...
  ready  email_invoice            constants: action_url, deadline, invoice_ref, ...
  ready  email_shared_doc         constants: action_url, deadline, doc_name, ...
  BLOCK  helpdesk_mfa             dossier: employee_id, start_date
  ready  in_person_contractor     constants: contact_name, sender_name, ...
  BLOCK  it_support               dossier: hours, tools
  BLOCK  smishing_delivery        dossier: phone
  BLOCK  vendor_support           dossier: tools
  ready  vishing_helpdesk         constants: deadline, extension, ...

5/9 templates ready (dossier complete)
```

(`...` দিয়ে লম্বা লাইন কাটা হয়েছে; পর্দায় পুরোটা দেখবেন।)

এখানে দুটো জিনিস আলাদা করে দেখুন:

- `dossier: ...` — টার্গেটের তথ্য কম। `target add` দিয়ে যোগ করুন
  (`--employee-id`, `--start-date`, `--tools`, `--hours`, `--phone`)।
- `constants: ...` — ক্যাম্পেইনের সাধারণ মান কম। `constant set` দিয়ে যোগ করুন।

`ready` মানে সব আছে — রেন্ডার করা যাবে। `BLOCK` মানে গেট আটকাচ্ছে। গেট পাস না
করলে `render` কাজ করবে না। এটা ইচ্ছাকৃত — অসম্পূর্ণ তথ্য দিয়ে বার্তা বানালে
সেটা ভুয়া শোনায়, আর ক্লাসে সেটাই খারাপ শেখায়।

### ধাপ ৪ — কনস্ট্যান্ট সেট করুন

```sh
skyfish constant set --campaign acme --key sender_name  --value "M. Reyes"
skyfish constant set --campaign acme --key sender_org   --value "Northwind"
skyfish constant set --campaign acme --key system_name  --value "payroll migration"
skyfish constant set --campaign acme --key deadline     --value "14:00"
```

```
constant sender_name = M. Reyes (acme)
```

দেখতে:

```sh
skyfish constant list --campaign acme
```

### ধাপ ৫ — বার্তা রেন্ডার করুন (দেখার জন্য)

```sh
skyfish render --campaign acme --target "Dana Whitfield" --template email_invoice
```

এটা শুধু পর্দায় ছাপে — কোথাও পাঠায় না। `--set key=value` দিয়ে একবারের জন্য
কোনো মান বদলাতে পারেন:

```sh
skyfish render --campaign acme --target "Dana Whitfield" \
  --template email_invoice --set deadline="আজ ১৭:০০"
```

### ধাপ ৬ — টাচ বানান, টোকেন পান

```sh
skyfish touch add --campaign acme --target "Dana Whitfield" \
  --template email_invoice --lever urgency \
  --base-url http://127.0.0.1:8080
```

```
touch  Dana Whitfield  email/email_invoice  lever=urgency
token  4fc828d886ac70214fd01e2a4b864572
open   http://127.0.0.1:8080/t/4fc828d886ac70214fd01e2a4b864572.gif
click  http://127.0.0.1:8080/c/4fc828d886ac70214fd01e2a4b864572
submit http://127.0.0.1:8080/s/4fc828d886ac70214fd01e2a4b864572
report http://127.0.0.1:8080/r/4fc828d886ac70214fd01e2a4b864572
```

চারটা URL-এর কাজ:

| URL | কী রেকর্ড করে | কে দেখে |
|---|---|---|
| `/t/<token>.gif` | **open** — বার্তা খোলা হয়েছে | ১×১ পিক্সেল, অদৃশ্য |
| `/c/<token>` | **click** — লিংকে ক্লিক | তারপর আসল সাইটে 302 |
| `/s/<token>` | **submit** — ফর্ম পূরণ হয়েছে | 303, আসল সাইটে ফেরত |
| `/r/<token>` | **report** — ব্যবহারকারী জানিয়েছে | 204, কোনো পাতা নেই |

### ধাপ ৭ — কালেক্টর চালু করুন

```sh
skyfish serve --port 8080 --redirect https://example.test/real-page
```

`--redirect` মানে — কেউ সাবমিট করলে ব্রাউজারকে আসল সাইটে পাঠিয়ে দাও। এটা
না দিলে সাবমিটের পর ব্যবহারকারী আটকে থাকবে, আর সেটাই সবচেয়ে বড় টেল।

পেজ সহ চালাতে (আগে `clone` করেছেন ধরে নিয়ে):

```sh
skyfish serve --port 8080 --page site/ --redirect https://example.test/
```

### ধাপ ৮ — রিপোর্ট

```sh
skyfish report --campaign acme
```

```
| Metric | Count | Rate |
| --- | ---: | ---: |
| Touches sent | 1 | — |
| Opened | 1 | 100.0% |
| Clicked | 1 | 100.0% |
| Submitted | 1 | 100.0% |
| Reported | 0 | 0.0% |
```

ফাইলে লিখতে:

```sh
skyfish report --campaign acme --out report.md
```

---

## ৫. পুরো কমান্ড তালিকা

| কমান্ড | কাজ | উদাহরণ |
|---|---|---|
| `init` | ডেটাবেস তৈরি | `skyfish init` |
| `target add` | টার্গেট যোগ/আপডেট | `skyfish target add --campaign acme --name "Dana"` |
| `target list` | তালিকা | `skyfish target list --campaign acme` |
| `target show` | পুরো ডসিয়ার | `skyfish target show --campaign acme --name "Dana"` |
| `target check` | গেট চালানো | `skyfish target check --campaign acme --name "Dana"` |
| `constant set` | ক্যাম্পেইন মান | `skyfish constant set --campaign acme --key sender_org --value "X"` |
| `constant list` | মানের তালিকা | `skyfish constant list --campaign acme` |
| `template list` | টেমপ্লেট তালিকা | `skyfish template list` |
| `template show` | টেমপ্লেটের সোর্স | `skyfish template show email_invoice` |
| `render` | বার্তা তৈরি (শুধু পর্দায়) | `skyfish render --campaign acme --target "Dana" --template email_invoice` |
| `touch add` | টাচ + টোকেন | `skyfish touch add --campaign acme --target "Dana" --template email_invoice --lever urgency` |
| `touch list` | টাচের তালিকা | `skyfish touch list --campaign acme` |
| `event add` | হাতে ইভেন্ট (ফোন, সামনাসামনি) | `skyfish event add --token <t> --kind click` |
| `serve` | কালেক্টর চালানো | `skyfish serve --port 8080 --redirect https://...` |
| `clone` | ল্যান্ডিং পেজ কপি | `skyfish clone --url http://127.0.0.1:8090/login --out site/` |
| `report` | রিপোর্ট লেখা | `skyfish report --campaign acme --out r.md` |
| `export` | JSON-এ ক্যাম্পেইন | `skyfish export --campaign acme` |
| `menu` | নাম্বার-মেনু | `skyfish menu` |
| `wizard` | গাইডেড সেটআপ | `skyfish wizard` |
| `tunnel` | পাবলিক URL | `skyfish tunnel --port 8080` |
| `lab` | ক্লাসরুম ল্যাব | `skyfish lab --page northwind_sso` |
| `doclab` | ডকুমেন্ট ল্যাব | `skyfish doclab --port 8099` |

`event add`-এর `--kind` চারটার একটা: `open`, `click`, `submit`, `report`। ফোনে
বা সামনাসামনি কথা বলে কেউ ক্লিক করলে এটা দিয়ে হাতে রেকর্ড করবেন।

---

## ৬. `lab` — ক্লাসরুম ডেমো (এক কমান্ড)

শিক্ষকের জন্য সবচেয়ে দরকারি অংশ। এক কমান্ডে পুরো চেইন চালু হয়, সব
`127.0.0.1`-এ।

```sh
skyfish lab --page northwind_sso
```

```
  lab up — everything bound to 127.0.0.1
  target    http://127.0.0.1:8090/login   the real site
  clone     /home/kali/skyfish/lab/clone   0 assets, 0 scripts stripped
  phishing  http://127.0.0.1:8080/p/cf8676.../   what the learner gets
  submit    POST /s/cf8676... -> target /welcome
  database  /home/kali/.local/share/skyfish/skyfish.db
  report    skyfish report --campaign lab

  ctrl-c to stop
```

তিনটা জিনিস চলে:

| অংশ | পোর্ট | কাজ |
|---|---|---|
| টার্গেট অ্যাপ | 8090 | "আসল" লগইন পেজ, যা ক্লোন করা হবে |
| ক্লোন করা পেজ | 8080 | `/p/<token>/`-এ শিক্ষার্থী যা পায় |
| কালেক্টর | 8080 | open / click / submit রেকর্ড করে |

`--page` দিয়ে তিনটা কাল্পনিক পেজ বাছবেন:

| পেজ | দেখতে কেমন | ফিল্ড |
|---|---|---|
| `northwind_sso` | অফিসের স্টাফ পোর্টাল | ইউজারনেম, পাসওয়ার্ড |
| `acme_pay` | কার্ড চেকআউট, £184.00 | নাম, কার্ড, এক্সপায়ারি, CVC |
| `contoso_vpn` | রিমোট গেটওয়ে | ডোমেইন ইউজার, পাসওয়ার্ড, OTP |

**সব পেজ কাল্পনিক ব্র্যান্ড।** কোনো আসল সার্ভিস নেই, ইন্টারনেটে কিছু যায় না।
শিক্ষার্থী আসল সাইট ক্লোন করতে চাইলে উত্তর একটাই — ল্যাবটা এই জন্যই আছে, যাতে
আসল সাইট লাগাই না।

বিস্তারিত অনুশীলন (৬টা), ডিটেকশন টেবিল, হার্ডেনিং ম্যাট্রিক্স, মার্কিং স্কিম —
সব `LAB.md`-তে আছে।

### প্রতি ব্যাচের জন্য আলাদা ডেটাবেস

```sh
skyfish lab --page northwind_sso --db /tmp/cohort-7.db
```

ল্যাব প্রতি বার চালু হলে আগের ল্যাব-টাচ মুছে নতুন টোকেন বানায়, কিন্তু অন্য
ক্যাম্পেইনের হিস্ট্রি থেকে যায়। শেয়ার্ড ল্যাপটপে `--db` না দিলে পুরোনো ডেটা
জমতে থাকবে।

---

## ৭. `doclab` — ডকুমেন্ট ল্যাব (ইমেজ / PDF)

লিংকের বদলে **ফাইল** দিয়ে ডেলিভারি — এটাই এই অংশ।

```sh
skyfish doclab --write ./doclab
```

```
/tmp/opencode/dl/openaction_js.pdf
/tmp/opencode/dl/launch_action.pdf
/tmp/opencode/dl/embedded_file.pdf
/tmp/opencode/dl/uri_action.pdf
/tmp/opencode/dl/polyglot.gif.zip
/tmp/opencode/dl/script.svg
/tmp/opencode/dl/comment.jpg
/tmp/opencode/dl/README.txt

7 samples + README.txt
```

স্ক্যান করুন:

```sh
skyfish doclab --scan ./doclab/openaction_js.pdf
```

```
  openaction_js.pdf  pdf  781 bytes
          54  /OpenAction    action on open
         293  /JavaScript    JavaScript action
         305  /JS            JS action
```

সাতটা নমুনা কী দেখায়:

| নমুনা | যে কাঠামো দেখায় |
|---|---|
| `openaction_js.pdf` | `/OpenAction` → `/JavaScript`, খোলার সাথে সাথে কোড |
| `launch_action.pdf` | `/Launch`, লোকাল প্রোগ্রাম চালানোর ক্লাস |
| `embedded_file.pdf` | `/EmbeddedFile`, ভিতরে দ্বিতীয় ফাইল |
| `uri_action.pdf` | `/URI`, বাইরের সার্ভারে কলব্যাক |
| `polyglot.gif.zip` | একসাথে বৈধ GIF আর বৈধ ZIP |
| `script.svg` | ইনলাইন স্ক্রিপ্ট |
| `comment.jpg` | JPEG COM সেগমেন্টে URL, পিক্সেল ছাড়াই |

**সৎ কথা:** এগুলোতে কোনো কাজ করা এক্সপ্লয়েট নেই। `/Launch` সব আধুনিক ভিউয়ার
ব্লক করে, `/JavaScript` নমুনাটা শুধু একটা `alert()` দেখায়। কারণটাও ক্লাসে বলার
জিনিস — ইমেজ বা PDF দিয়ে ফোনে RCE মানে কোনো **একটা নির্দিষ্ট পার্সারের একটা
বাগ**; জেনেরিক "ইমেজ এক্সপ্লয়েট" বলে কিছু হয় না। কাজ করার মতো একটা বানালে
সেটা CVE নম্বরসহ অস্ত্র হয়ে যেত, আর পরের প্যাচেই মরে যেত।

যেটা শেখানো যায় সেটা হলো কাঠামো আর স্ক্যানার। `LAB.md`-এর অনুশীলন ৮-এ আসল
CVE-গুলোর সাথে মিলিয়ে দেওয়া আছে:

| CVE | কোন পার্সার | কোন নমুনার মতো |
|---|---|---|
| CVE-2021-30860 (FORCEDENTRY) | Apple CoreGraphics, PDF-এ JBIG2 | `embedded_file.pdf` |
| CVE-2023-41064 (BLASTPASS) | Apple ImageIO, মেসেজে আসা ইমেজ | `comment.jpg` |
| CVE-2023-4863 | libwebp ডিকোড | যেকোনো ইমেজ নমুনা |
| CVE-2020-15999 | PDF-এ FreeType ফন্ট | `embedded_file.pdf` |

সার্ভ করে ফেচ রেকর্ড করাতে:

```sh
skyfish doclab --port 8099
```

```
  serving   http://127.0.0.1:8099/
  token     <৩২ অক্ষর>
  open      openaction_js.pdf from 127.0.0.1
```

প্রতিটা নমুনা ফেচ হলে একটা **open** ইভেন্ট লেখা হয়, তাই ডকুমেন্ট ক্যাম্পেইনও
লিংক ক্যাম্পেইনের মতোই একই রিপোর্টে আসে।

> **সীমাবদ্ধতা:** স্ক্যানারটা বাইট মিলায়, পার্সার নয়। `skyfish doclab --scan
> README.md` চালালে ডকুমেন্টের ভিতরের টেবিলটাও ধরা পড়বে। ক্লাসে এটা দেখানোই
> ভালো — শুধু সিগনেচার দেখলে false positive হয়, এটা তার জীবন্ত উদাহরণ।

---

## ৮. `menu` আর `wizard`

মেনু পছন্দ হলে:

```sh
skyfish menu
```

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

মেনুর ভিতরে যেটা হয়, সেটা CLI-রই একই কমান্ড — আলাদা কিছু নয়। তাই মেনু দিয়ে
কাজ করলে ডেটাবেসেও একই জিনিস লেখা হয়।

পুরো সেটআপ একসাথে চাইলে:

```sh
skyfish wizard
```

টার্গেট → কনস্ট্যান্ট → টেমপ্লেট → গেটের বাকি ঘর → ক্লোন → টাচ, সব এক ধাপে।
গেটের ঘরগুলো আসল `render.gate` থেকেই আসে, তাই উইজার্ড এমন টাচ বানাতে পারে না
যেটা গেট আটকাবে।

---

## ৯. রিপোর্ট কীভাবে পড়বেন

```
| Metric | Count | Rate |
| --- | ---: | ---: |
| Touches sent | 1 | — |
| Opened | 1 | 100.0% |
| Clicked | 1 | 100.0% |
| Submitted | 1 | 100.0% |
| Reported | 0 | 0.0% |
```

- **Opened** সবসময় সত্যি নয় — ইমেজ ব্লক করা মেইল ক্লায়েন্টে খোলা গোনা হয় না।
- **Clicked** এর পর **Submitted** কমলে বোঝা যায় পেজটা বিশ্বাসযোগ্য হয়নি।
- **Reported** হলো আসল সাফল্যের মাপকাঠি। যে টার্গেট রিপোর্ট করে, সে ডিটেকশন
  পথটা ব্যবহার করেছে। শুধু ক্লিক-রেট দেখানো মানে হেডলাইন, ফাইন্ডিং নয়।

কেউ একই টোকেনে দুইবার ক্লিক করলে **প্রথম ঘটনাটাই** গোনা হয়, তাই সংখ্যা ফুলে
ওঠে না।

---

## ১০. সমস্যা ও সমাধান

| সমস্যা | কারণ | সমাধান |
|---|---|---|
| `skyfish: command not found` | ইনস্টল হয়নি | `make install` |
| `No module named skyfish` | PATH-এ ভুল লঞ্চার | `cd ~/skyfish && make install` |
| `unrecognized arguments: --db` | `--db` সাবকমান্ডের পরে | `skyfish --db x.db report ...` |
| টার্গেট "হারিয়ে গেছে" | অন্য ডিরেক্টরি থেকে অন্য ডেটাবেস | `skyfish --db ~/skyfish/skyfish.db target list ...` |
| `BLOCK ... dossier:` | টার্গেটের তথ্য কম | `target add` দিয়ে সেই ফিল্ড দিন |
| `BLOCK ... constants:` | ক্যাম্পেইন মান কম | `constant set` |
| `Address already in use` | পোর্ট ব্যস্ত | `--port 8081` দিন |
| `/p/<token>/` → 404 | `--page` দেওয়া হয়নি বা টোকেন ভুল | `serve --page site/` |
| পেজের CSS/ছবি আসছে না | `--page` পাথ ভুল | `clone`-এর আউটপুট ডিরেক্টরি দিন |
| সাবমিটের পর সাদা পাতা | `--redirect` দেওয়া হয়নি | `--redirect https://...` |

### নিজে যাচাই করার তিনটা কমান্ড

```sh
skyfish --version                                  # ইনস্টল ঠিক আছে?
skyfish target check --campaign acme --name "Dana" # গেট কী চায়?
skyfish report --campaign acme                     # কিছু রেকর্ড হয়েছে?
```

---

## ১১. নৈতিক সীমা — ক্লাসে এটাই প্রথম কথা

1. **শুধু অনুমোদিত এনগেজমেন্ট বা নিজের ল্যাব।** অন্যের সাইট, অন্যের ব্র্যান্ড,
   অন্যের কর্মী — লিখিত অনুমতি ছাড়া কিছু নয়।
2. **আসল ব্র্যান্ডের ক্লোন নয়।** PayPal, Google, ব্যাংকের লগইন পেজ ক্লোন করা
   মানে সেটা তৈরি হওয়ার মুহূর্তেই জালিয়াতির সরঞ্জাম। ল্যাবের পেজগুলো তাই
   কাল্পনিক — Northwind, Acme, Contoso।
3. **পাসওয়ার্ড রাখা হয় না।** `/s/` রুটে ফর্ম সাবমিট হলে শুধু "ফর্ম পূরণ হয়েছে"
   লেখা হয়, বডিটা পড়াই হয় না। একটা টেস্ট নিশ্চিত করে `password=hunter2`
   ডেটাবেসে ঢোকে না। এটাই সিমুলেশন প্ল্যাটফর্ম আর ক্রেডেনশিয়াল হারভেস্টারের
   পার্থক্য।
4. **টানেল ক্লাসে নয়।** `skyfish tunnel` অনুমোদিত রিমোট এনগেজমেন্টের জন্য।
   ক্লাসে লিংকটা `127.0.0.1` থাকলে শেখাটা বেশি, কারণ শিক্ষার্থী নিজেই দেখতে
   পায় এটা লোকাল।
5. **কোনো আসল এক্সপ্লয়েট নেই।** `doclab`-এ যা আছে তা কাঠামো, অস্ত্র নয়।

---

## ১২. দ্রুত রেফারেন্স কার্ড

```sh
# নতুন ক্যাম্পেইন
skyfish init
skyfish target add --campaign acme --name "Dana" --preferred-name Dana \
  --email dana@example.test --title "Support Analyst"
skyfish constant set --campaign acme --key sender_org --value "Northwind"
skyfish target check --campaign acme --name "Dana"

# টাচ + লিংক
skyfish touch add --campaign acme --target "Dana" \
  --template email_invoice --lever urgency --base-url http://127.0.0.1:8080

# হোস্ট
skyfish serve --port 8080 --redirect https://example.test/

# রিপোর্ট
skyfish report --campaign acme --out report.md

# ক্লাসরুম (সবচেয়ে সহজ)
skyfish lab --page northwind_sso --db /tmp/cohort-7.db
skyfish doclab --port 8099

# গাইডেড
skyfish wizard
skyfish menu
```

---

## ১৩. আরও পড়ার জন্য

| ফাইল | কী আছে |
|---|---|
| `README.md` | ইংরেজি রেফারেন্স — সব ফ্লাগ, সব রুট, সব বিস্তারিত |
| `LAB.md` | শিক্ষকের গাইড — ৯টা অনুশীলন, ডিটেকশন টেবিল, মার্কিং স্কিম |
| `templates/manifest.json` | কোন টেমপ্লেটের কী কী ফিল্ড লাগে |
| `templates/pages/` | ল্যাবের তিনটা কাল্পনিক পেজের HTML |

শেখার ক্রম: এই ফাইল → `skyfish lab` চালিয়ে দেখা → `LAB.md`-এর অনুশীলন ১-৩ →
তারপর নিজের ক্যাম্পেইন।
