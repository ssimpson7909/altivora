#!/usr/bin/env python3
"""
Altivora Technologies — static site builder (no dependencies, Python 3.8+).

    python build.py

Reads page sources from src/pages/ (and service data from src/services.py),
wraps them in the shared layout, and writes finished HTML into public/.
Rates and hours come from public/assets/js/settings.js so the calculator and
the page text always agree.

Each page source starts with a JSON metadata comment:
    <!--{"title": "...", "description": "...", "path": "/pricing", "nav": "pricing"}-->
Tokens like {{icon:check}}, {{agencyRate}}, {{calc:full}}, {{form:contact}} are
expanded at build time (see TOKENS below).
"""
import datetime
import hashlib
import html
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
PUBLIC = ROOT / "public"
sys.path.insert(0, str(SRC))
from services import SERVICES, CONDITIONS  # noqa: E402

# --------------------------------------------------------------------------
# Company facts (edit here)
# --------------------------------------------------------------------------
SITE = {
    "name": "Altivora Technologies",
    "legal_name": "Altivora Technologies LLC",
    "url": "https://altivoratechnologies.org",
    "email": "deijay@altivoratechnologies.org",
    "phone": "(315) 531-0570",
    "phone_href": "+13155310570",
    "street": "418 Broadway, Ste N",
    "city": "Albany",
    "region": "NY",
    "postal": "12207",
    "country": "US",
    "founder": "Deijay Russell",
    "founder_initials": "DR",
    "founded": "2026-12-03",
    "state": "New York",
    "county": "Albany County",
    "dos_id": "8147721",
    "reply_time": "2 business days",
}

NAV = [
    ("services", "Services", "/services"),
    ("save", "How You Save", "/how-you-save"),
    ("pricing", "Pricing", "/pricing"),
    ("startups", "For Startups", "/for-startups"),
    ("process", "Process", "/process"),
    ("about", "About", "/about"),
    ("careers", "Careers", "/careers"),
]

CTA_LABEL = "Get a free estimate"

# --------------------------------------------------------------------------
# Settings (shared with the calculator)
# --------------------------------------------------------------------------
def load_settings():
    raw = (PUBLIC / "assets/js/settings.js").read_text(encoding="utf-8")
    start = raw.index("{", raw.index("ALTIVORA_SETTINGS"))
    return json.loads(raw[start: raw.rindex("}") + 1])


S = load_settings()


def usd(n):
    return "${:,.0f}".format(n)


def pct(x):
    return "{:.0f}%".format(x * 100)


def worked(hours):
    alt_h = round(hours * S["hourFactor"])
    agency = hours * S["agencyRate"]
    alt = alt_h * S["altivoraRate"]
    return {"hours": hours, "alt_hours": alt_h, "agency": agency, "alt": alt, "save": agency - alt,
            "pct": (agency - alt) / agency}


# --------------------------------------------------------------------------
# Icons (24px stroke icons, currentColor)
# --------------------------------------------------------------------------
ICONS = {
    "arrow": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "check": '<path d="M20 6 9 17l-5-5"/>',
    "upload": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m17 8-5-5-5 5"/><path d="M12 3v12"/>',
    "tag": '<path d="M12.6 2.6a2 2 0 0 0-1.4-.6H4a2 2 0 0 0-2 2v7.2a2 2 0 0 0 .6 1.4l8.8 8.8a2 2 0 0 0 2.8 0l7.2-7.2a2 2 0 0 0 0-2.8z"/><circle cx="7.5" cy="7.5" r="1.5"/>',
    "sparkles": '<path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/><path d="M19 15l.9 2.1L22 18l-2.1.9L19 21l-.9-2.1L16 18l2.1-.9z"/>',
    "shield": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/>',
    "rocket": '<path d="M4.5 16.5c-1.5 1.26-2 5-2 5s3.74-.5 5-2c.71-.84.7-2.13-.09-2.91a2.18 2.18 0 0 0-2.91-.09z"/><path d="m12 15-3-3a22 22 0 0 1 2-3.95A12.88 12.88 0 0 1 22 2c0 2.72-.78 7.5-6 11a22.35 22.35 0 0 1-4 2z"/><path d="M9 12H4s.55-3.03 2-4c1.62-1.08 5 0 5 0"/><path d="M12 15v5s3.03-.55 4-2c1.08-1.62 0-5 0-5"/>',
    "bot": '<rect x="3" y="8" width="18" height="12" rx="3"/><path d="M12 8V4M8 4h8"/><circle cx="9" cy="14" r="1.2"/><circle cx="15" cy="14" r="1.2"/>',
    "workflow": '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/><path d="M6.5 10v4a3 3 0 0 0 3 3H14"/>',
    "code": '<path d="m16 18 6-6-6-6M8 6l-6 6 6 6"/>',
    "layers": '<path d="m12 2 10 5-10 5L2 7z"/><path d="m2 17 10 5 10-5"/><path d="m2 12 10 5 10-5"/>',
    "link": '<path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7"/><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7"/>',
    "refresh": '<path d="M21 12a9 9 0 0 1-15.5 6.2L3 16"/><path d="M3 12a9 9 0 0 1 15.5-6.2L21 8"/><path d="M21 3v5h-5M3 21v-5h5"/>',
    "users": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>',
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "badge": '<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
    "lock": '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    "file": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M8 13h8M8 17h5"/>',
    "building": '<rect x="4" y="2" width="16" height="20" rx="2"/><path d="M9 22v-4h6v4M8 6h.01M12 6h.01M16 6h.01M8 10h.01M12 10h.01M16 10h.01M8 14h.01M12 14h.01M16 14h.01"/>',
    "mail": '<rect x="2" y="4" width="20" height="16" rx="2"/><path d="m22 7-10 6L2 7"/>',
    "phone": '<path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1.9.4 1.8.7 2.7a2 2 0 0 1-.5 2.1L8 9.8a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.7.7a2 2 0 0 1 1.7 2z"/>',
    "pin": '<path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0z"/><circle cx="12" cy="10" r="3"/>',
    "info": '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
    "alert": '<path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/><path d="M12 9v4M12 17h.01"/>',
    "menu": '<path d="M4 6h16M4 12h16M4 18h16"/>',
    "x": '<path d="M18 6 6 18M6 6l12 12"/>',
    "calendar": '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
    "message": '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
    "clipboard": '<rect x="8" y="2" width="8" height="4" rx="1"/><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/><path d="m9 14 2 2 4-4"/>',
    "key": '<circle cx="7.5" cy="15.5" r="5.5"/><path d="m21 2-9.6 9.6M15.5 7.5l3 3L22 7l-3-3"/>',
    "compass": '<circle cx="12" cy="12" r="10"/><path d="m16.2 7.8-2.1 6.4-6.4 2.1 2.1-6.4z"/>',
    "lifebuoy": '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="4"/><path d="m4.9 4.9 4.2 4.2M14.8 14.8l4.3 4.3M14.8 9.2l4.3-4.3M4.9 19.1l4.2-4.2"/>',
    "dollar": '<path d="M12 2v20M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/>',
    "eye": '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    "chart": '<path d="M3 3v18h18"/><path d="m7 15 4-4 3 3 5-6"/>',
}


def icon(name, cls=""):
    c = f' class="{cls}"' if cls else ""
    return (f'<svg{c} viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">{ICONS[name]}</svg>')


def esc(s):
    return html.escape(str(s), quote=True)


# --------------------------------------------------------------------------
# Partials
# --------------------------------------------------------------------------
def calc_html(mode):
    cid = "calc-" + mode
    sizes = S["sizes"]
    default = S["defaultSize"]
    w = worked(sizes[default]["hours"])
    full = mode == "full"
    hn = "h2"
    size_inputs = "".join(
        f'<label><input type="radio" name="{cid}-size" value="{k}"{" checked" if k == default else ""}>'
        f'<span>{esc(v["label"])}<small>{v["hours"]:,} hrs</small></span></label>'
        for k, v in sizes.items())

    extras = ""
    if full:
        pay = "".join(
            f'<label><input type="radio" name="{cid}-pay" value="{v}"{" checked" if v == "0" else ""}><span>{l}</span></label>'
            for v, l in [("0", "All cash"), ("0.3", "30% equity"), ("0.4", "40% equity"), ("0.5", "50% equity")])
        extras = f"""
      <button type="button" class="link-btn" data-custom-toggle aria-expanded="false" aria-controls="{cid}-custom">I already have an hour estimate</button>
      <div id="{cid}-custom" class="calc-custom" data-custom-wrap hidden>
        <label class="field-label" for="{cid}-hours">Estimated hours</label>
        <div class="input-group"><input id="{cid}-hours" type="number" inputmode="numeric" min="{S['minHours']}" max="{S['maxHours']}" step="10" placeholder="e.g. 1200" data-custom-hours><span class="addon addon-end">hrs</span></div>
        <p class="field-hint" data-custom-hint hidden aria-live="polite"></p>
      </div>
      <div class="calc-options">
        <div>
          <label class="field-label" for="{cid}-quote">Your current quote or rate <span class="opt">(optional)</span></label>
          <div class="input-group"><span class="addon">$</span><input id="{cid}-quote" type="text" inputmode="decimal" autocomplete="off" placeholder="e.g. 165" data-quote><select data-quote-type aria-label="Quote type"><option value="rate">per hour</option><option value="total">total</option></select></div>
          <p class="field-hint" data-quote-hint aria-live="polite">Leave blank to compare with the typical U.S. agency rate.</p>
        </div>
        <fieldset>
          <legend>Payment option</legend>
          <div class="seg seg-4 seg-compact">{pay}</div>
        </fieldset>
        <label class="switch"><span>Need an ongoing team?<small>Compare with a full-time hire</small></span><input type="checkbox" data-team><span class="track" aria-hidden="true"></span></label>
      </div>"""

    boxes = ""
    if full:
        boxes = f"""
      <div class="calc-box calc-box-equity" data-out="equity-box" hidden>
        <p><strong>Upfront cash needed: <span data-out="eq-cash"></span>.</strong> Equity portion: <span data-out="eq-equity"></span> (<span data-out="eq-pct"></span> of the fee).</p>
        <div class="calc-split" aria-hidden="true"><span class="cash" data-eq-bar="cash"></span><span class="equity" data-eq-bar="equity"></span></div>
        <p class="fine mb-0">For qualified startups only. Equity lowers upfront cash; it does not reduce the total value of the work, so the saving above stays the same. <a href="/for-startups">How the equity option works</a></p>
      </div>
      <div class="calc-box calc-box-team" data-out="team-box" hidden>
        <p><strong>Compared with hiring:</strong> one full-time engineer costs about {usd(S['fullTimeHireCost'])} a year once salary, benefits, payroll taxes and recruiting are included (our estimate). With an Altivora team you pay only for the months of work you need: no recruiting, no benefits, no idle payroll.</p>
      </div>"""

    more = "" if full else '<p class="calc-more"><a class="link-arrow" href="/how-you-save#calculator">Use your own quote, equity or hiring comparison ' + icon("arrow") + "</a></p>"

    return f"""<div class="calc" data-calculator data-mode="{mode}" id="{cid}">
      <div class="calc-head"><{hn}>{"Compare your project" if full else "See your saving"}</{hn}><span class="tag tag-teal">Illustrative estimate</span></div>
      <fieldset>
        <legend>Project size</legend>
        <div class="seg">{size_inputs}</div>
      </fieldset>{extras}
      <div class="calc-results" aria-live="polite">
        <div class="calc-bars">
          <div class="bar-row"><div class="bar-label"><span data-out="agency-label">Typical U.S. agency</span><strong data-out="agency-total">{usd(w['agency'])}</strong></div><div class="bar bar-agency"><i data-bar="agency"></i></div></div>
          <div class="bar-row"><div class="bar-label"><span>Altivora</span><strong data-out="altivora-total">{usd(w['alt'])}</strong></div><div class="bar bar-altivora"><i data-bar="altivora"></i></div></div>
        </div>
        <div class="calc-save" data-out="save-block"><span class="label">You save</span><strong data-out="save">{usd(w['save'])}</strong><span class="pct" data-out="pct">({pct(w['pct'])} less)</span></div>
        <div class="calc-box calc-box-msg" data-out="lower-msg" hidden><p><strong>Your quote is already below our illustrative estimate.</strong> Let's compare scope before anything else. We'll tell you honestly if we can't beat it.</p></div>
        <ul class="calc-breakdown">
          <li data-out="row-rate"><span>Saving from a lower rate</span><strong data-out="rate-save">{usd(w['hours'] * (S['agencyRate'] - S['altivoraRate']))}</strong></li>
          <li data-out="row-hours"><span>Saving from fewer hours</span><strong data-out="hours-save">{usd((w['hours'] - w['alt_hours']) * S['altivoraRate'])}</strong></li>
          <li data-out="row-quote" hidden><span>Your quote</span><strong data-out="quote-total"></strong></li>
          <li><span>Altivora estimate</span><strong data-out="alt-detail">{w['alt_hours']:,} hrs × {usd(S['altivoraRate'])}/hr</strong></li>
        </ul>{boxes}
      </div>
      <p class="calc-assumptions"><strong>Assumptions:</strong> typical U.S. custom-software agency rate of {usd(S['agencyRate'])}/hr (our estimate, {esc(S['rateBasisDate'])}) for <span data-out="hours">{w['hours']:,}</span> hours, compared with Altivora at {usd(S['altivoraRate'])}/hr for <span data-out="alt-hours">{w['alt_hours']:,}</span> hours ({pct(1 - S['hourFactor'])} fewer with AI-assisted development). Illustrative scenario.</p>
      <a class="btn btn-primary btn-block" href="/contact?size={default}#estimate" data-estimate-link>Get my exact estimate {icon("arrow")}</a>
      <p class="fine">Estimate for comparison only; your final price depends on scope.</p>{more}
    </div>"""


def form_html(variant):
    mini = variant == "mini"
    startup = variant == "startup"
    size_default = "mvp" if startup else ""
    opts = [("", "Choose one"), ("mvp", "Small MVP"), ("mid", "Mid-size SaaS"), ("enterprise", "Enterprise platform"), ("not-sure", "Not sure yet")]
    size_opts = "".join(f'<option value="{v}"{" selected" if v == size_default else ""}>{l}</option>' for v, l in opts)
    budget_opts = "".join(f"<option>{b}</option>" for b in ["", "Under $25,000", "$25,000–$50,000", "$50,000–$100,000", "$100,000–$250,000", "$250,000+", "Not sure yet"])
    budget_opts = budget_opts.replace("<option></option>", '<option value="">Choose one</option>', 1)
    timeline_opts = "".join(f"<option>{t}</option>" for t in ["", "As soon as possible", "Within 1–3 months", "In 3–6 months", "Just exploring"])
    timeline_opts = timeline_opts.replace("<option></option>", '<option value="">Choose one</option>', 1)
    button = "Apply for a startup estimate" if startup else CTA_LABEL
    dark = " form-dark" if mini else ""

    if mini:
        detail = '<input type="hidden" name="projectSize" value="not-sure">'
    else:
        detail = f"""
      <div class="form-row form-row-3">
        <div class="field"><label for="f-size">Project size<span class="req" aria-hidden="true">*</span></label><select id="f-size" name="projectSize" required>{size_opts}</select></div>
        <div class="field"><label for="f-budget">Budget range <span class="opt">(optional)</span></label><select id="f-budget" name="budget">{budget_opts}</select></div>
        <div class="field"><label for="f-timeline">Timeline <span class="opt">(optional)</span></label><select id="f-timeline" name="timeline">{timeline_opts}</select></div>
      </div>
      <label class="check"><input type="checkbox" name="equityInterest"{" checked" if startup else ""}><span><strong>I'm interested in the part-equity option</strong> For qualified startups: pay part of the fee in equity. <a href="/for-startups">How it works</a></span></label>"""

    company = "" if mini else """
      <div class="field"><label for="f-company">Company <span class="opt">(optional)</span></label><input id="f-company" name="company" type="text" autocomplete="organization" maxlength="160"></div>"""

    return f"""<form class="form{dark}" data-estimate-form novalidate data-fallback-email="{SITE['email']}" data-fallback-phone="{SITE['phone']}">
      <div class="form-row form-row-2">
        <div class="field"><label for="f-name">Name<span class="req" aria-hidden="true">*</span></label><input id="f-name" name="name" type="text" autocomplete="name" maxlength="120" required></div>
        <div class="field"><label for="f-email">Work email<span class="req" aria-hidden="true">*</span></label><input id="f-email" name="email" type="email" autocomplete="email" maxlength="200" required></div>
      </div>{company}
      <div class="field"><label for="f-message">What do you want to build?<span class="req" aria-hidden="true">*</span></label><textarea id="f-message" name="message" rows="4" maxlength="5000" required placeholder="A few lines is plenty: the problem, who will use it, and any systems it must connect to."></textarea></div>{detail}
      <div class="field check-wrap"><label class="check"><input id="f-consent" type="checkbox" name="consent" required><span>I agree that Altivora may use these details to reply to my request, as described in the <a href="/privacy">Privacy Policy</a>.<span class="req" aria-hidden="true">*</span></span></label></div>
      <div class="hp-field" aria-hidden="true"><label for="f-website">Website</label><input id="f-website" name="website" type="text" tabindex="-1" autocomplete="off"></div>
      <input type="hidden" name="startedAt" value="">
      <input type="hidden" name="calculator" value="">
      <div><button type="submit" class="btn btn-primary{" btn-block" if mini else ""}">{button} {icon("arrow")}</button></div>
      <p class="fine mb-0">We reply within {SITE['reply_time']}. Your details are used only to answer your request.</p>
    </form>
    <div class="form-status" data-form-status tabindex="-1" role="status" hidden></div>"""


HOURS_OPTIONS = ["10–20 hours per week", "20–30 hours per week", "30–40 hours per week"]
START_OPTIONS = ["Immediately", "Within 2 weeks", "Within 1 month", "In more than 1 month"]
EDUCATION_OPTIONS = ["High school diploma or GED", "Some college", "Associate degree", "Bachelor's degree", "Master's degree", "Doctorate or professional degree (PhD, JD, MD)"]
EXPERTISE_OPTIONS = ["Healthcare or medicine", "Law", "Finance or accounting", "Education or teaching", "Science or math", "Software or coding", "Writing or editing", "A language other than English"]
SOURCE_OPTIONS = ["LinkedIn", "Indeed", "Google search", "Referred by someone", "Other"]


def _options(placeholder, values):
    return f'<option value="">{esc(placeholder)}</option>' + "".join(
        f'<option value="{esc(v)}">{esc(v)}</option>' for v in values)


def _yes_no(name, question):
    return f"""<fieldset class="field choice-group">
          <legend class="label">{question}<span class="req" aria-hidden="true">*</span></legend>
          <div class="radio-row">
            <label class="check"><input id="f-{name}" type="radio" name="{name}" value="Yes" required><span>Yes</span></label>
            <label class="check"><input type="radio" name="{name}" value="No" required><span>No</span></label>
          </div>
        </fieldset>"""


def careers_form_html():
    req = '<span class="req" aria-hidden="true">*</span>'
    expertise = "".join(
        f'<label class="check"><input type="checkbox" name="expertise" value="{esc(v)}"><span>{esc(v)}</span></label>'
        for v in EXPERTISE_OPTIONS)
    return f"""<form class="form form-apply" data-estimate-form novalidate data-fallback-email="{SITE['email']}" data-fallback-phone="{SITE['phone']}"
      data-mail-subject="Job application: AI Trainer"
      data-success="Thanks for applying. We review every application and reply within 5 business days. A copy of your application is on its way to your inbox.">
      <input type="hidden" name="kind" value="careers">
      <input type="hidden" name="role" value="ai-trainer">

      <div class="form-section">
        <h3 class="form-section-title"><span>1</span> Personal information</h3>
        <div class="form-row form-row-2">
          <div class="field"><label for="f-first">First name{req}</label><input id="f-first" name="firstName" type="text" autocomplete="given-name" maxlength="60" required></div>
          <div class="field"><label for="f-last">Last name{req}</label><input id="f-last" name="lastName" type="text" autocomplete="family-name" maxlength="60" required></div>
        </div>
        <div class="form-row form-row-2">
          <div class="field"><label for="f-email">Email{req}</label><input id="f-email" name="email" type="email" autocomplete="email" maxlength="200" required></div>
          <div class="field"><label for="f-phone">Phone{req}</label><input id="f-phone" name="phone" type="tel" autocomplete="tel" maxlength="30" required placeholder="(555) 123-4567"></div>
        </div>
        <div class="form-row form-row-2">
          <div class="field"><label for="f-location">City and state{req}</label><input id="f-location" name="location" type="text" autocomplete="address-level2" maxlength="120" required placeholder="e.g. Albany, NY"></div>
          <div class="field"><label for="f-link">LinkedIn profile <span class="opt">(optional)</span></label><input id="f-link" name="link" type="url" inputmode="url" maxlength="300" placeholder="https://linkedin.com/in/yourname"></div>
        </div>
      </div>

      <div class="form-section">
        <h3 class="form-section-title"><span>2</span> Résumé</h3>
        <div class="field">
          <span class="label" id="f-resume-label">Résumé or CV{req}</span>
          <div class="dropzone" data-dropzone>
            <input id="f-resume" class="dropzone-input" name="resume" type="file" required aria-labelledby="f-resume-label" aria-describedby="f-resume-hint"
              accept=".pdf,.doc,.docx,application/pdf,application/msword,application/vnd.openxmlformats-officedocument.wordprocessingml.document" data-max-bytes="3145728">
            <label for="f-resume" class="dropzone-label" data-dropzone-empty>
              <span class="dropzone-icon" aria-hidden="true">{icon("upload")}</span>
              <span><strong>Upload a file</strong> or drag and drop it here</span>
              <span class="dropzone-hint" id="f-resume-hint">PDF, DOC or DOCX, up to 3 MB</span>
            </label>
            <div class="dropzone-file" data-dropzone-file hidden>
              <span class="dropzone-icon" aria-hidden="true">{icon("file")}</span>
              <span class="dropzone-meta"><strong data-dropzone-name></strong><span data-dropzone-size></span></span>
              <button type="button" class="btn btn-outline btn-sm" data-dropzone-remove>Remove</button>
            </div>
          </div>
        </div>
      </div>

      <div class="form-section">
        <h3 class="form-section-title"><span>3</span> Experience and availability</h3>
        <div class="form-row form-row-2">
          <div class="field"><label for="f-hours">Weekly availability{req}</label><select id="f-hours" name="hours" required>{_options("Choose hours", HOURS_OPTIONS)}</select></div>
          <div class="field"><label for="f-start">Earliest start date{req}</label><select id="f-start" name="startDate" required>{_options("Choose a start", START_OPTIONS)}</select></div>
        </div>
        <div class="field"><label for="f-education">Highest level of education{req}</label><select id="f-education" name="education" required>{_options("Choose one", EDUCATION_OPTIONS)}</select></div>
        <fieldset class="field choice-group">
          <legend class="label">Areas of expertise <span class="opt">(optional, choose any)</span></legend>
          <div class="check-grid">{expertise}</div>
        </fieldset>
      </div>

      <div class="form-section">
        <h3 class="form-section-title"><span>4</span> A few questions</h3>
        {_yes_no("workAuth", "Are you legally authorized to work in the United States?")}
        {_yes_no("adult", "Are you 18 years of age or older?")}
        <div class="field"><label for="f-source">How did you hear about this role? <span class="opt">(optional)</span></label><select id="f-source" name="source">{_options("Choose one", SOURCE_OPTIONS)}</select></div>
        <div class="field"><label for="f-message">Anything else you'd like us to know? <span class="opt">(optional)</span></label><textarea id="f-message" name="message" rows="4" maxlength="3000" placeholder="For example, relevant experience with AI tools, data labeling, editing or teaching."></textarea></div>
      </div>

      <div class="field check-wrap"><label class="check"><input id="f-consent" type="checkbox" name="consent" required><span>I confirm the information I've provided is accurate, and I agree that Altivora may use it and my résumé to review my application, as described in the <a href="/privacy#applicants">Privacy Policy</a>.<span class="req" aria-hidden="true">*</span></span></label></div>
      <div class="hp-field" aria-hidden="true"><label for="f-website">Website</label><input id="f-website" name="website" type="text" tabindex="-1" autocomplete="off"></div>
      <input type="hidden" name="startedAt" value="">
      <div><button type="submit" class="btn btn-primary">Submit application {icon("arrow")}</button></div>
      <p class="fine mb-0">Fields marked <span class="req">*</span> are required. We reply to every application within 5 business days.</p>
    </form>
    <div class="form-status" data-form-status tabindex="-1" role="status" hidden></div>"""


def sizes_table():
    rows = ""
    for k, v in S["sizes"].items():
        w = worked(v["hours"])
        rows += (f'<tr><th scope="row">{esc(v["label"])}</th>'
                 f'<td data-label="Typical agency" class="num">{w["hours"]:,} hrs / {usd(w["agency"])}</td>'
                 f'<td data-label="Altivora" class="num">{w["alt_hours"]:,} hrs / {usd(w["alt"])}</td>'
                 f'<td data-label="Saving" class="num hl">{usd(w["save"])} ({pct(w["pct"])})</td></tr>')
    return f"""<div class="table-wrap"><table class="table">
      <thead><tr><th scope="col">Project size</th><th scope="col">Typical agency (hrs / total)</th><th scope="col">Altivora (hrs / total)</th><th scope="col">Saving</th></tr></thead>
      <tbody>{rows}</tbody>
      <caption>Illustrative scenarios: {usd(S['agencyRate'])}/hr typical U.S. agency rate (our estimate, {esc(S['rateBasisDate'])}) vs. {usd(S['altivoraRate'])}/hr Altivora, with {pct(1 - S['hourFactor'])} fewer hours.</caption>
    </table></div>"""


def rate_card():
    rows = ""
    for r in S["rateCard"]:
        diff = 1 - r["altivora"] / r["typical"]
        rows += (f'<tr><th scope="row">{esc(r["role"])}</th><td data-label="Altivora" class="num hl">{usd(r["altivora"])}/hr</td>'
                 f'<td data-label="Typical U.S. rate" class="num">{usd(r["typical"])}/hr</td><td data-label="Difference" class="num">{pct(diff)} lower</td></tr>')
    return f"""<div class="table-wrap"><table class="table">
      <thead><tr><th scope="col">Role</th><th scope="col">Altivora</th><th scope="col">Typical U.S. rate</th><th scope="col">Difference</th></tr></thead>
      <tbody>{rows}</tbody>
      <caption>Illustrative rate card. Typical U.S. rates are our estimate for U.S. custom-software agencies as of {esc(S['rateBasisDate'])}. Your estimate confirms the exact rates for your project.</caption>
    </table></div>"""


def service_cards(cols="grid-3"):
    cards = "".join(
        f'<a class="card card-link" href="/services/{s["slug"]}"><span class="icon-badge">{icon(s["icon"])}</span>'
        f'<h3>{esc(s["name"])}</h3><p>{esc(s["short"])}</p><span class="link-arrow">Learn more {icon("arrow")}</span></a>'
        for s in SERVICES)
    return f'<div class="grid {cols}">{cards}</div>'


def address_html(sep="<br>"):
    return f"{SITE['street']}{sep}{SITE['city']}, {SITE['region']} {SITE['postal']}"


def condition_cards():
    out = []
    for c in CONDITIONS:
        out.append(f"""<article class="card condition-card anchor-target" id="{c['id']}">
          <span class="num">CONDITION {c['n']}</span>
          <h3>{esc(c['name'])}</h3>
          <p class="quote">“{esc(c['line'])}”</p>
          <dl>
            <div><dt>When it applies</dt><dd>{c['trigger']}</dd></div>
            <div><dt>Illustrative example</dt><dd>{c['example']}</dd></div>
          </dl>
          <p class="applies"><strong>Does this apply to me?</strong> {c['applies']}</p>
        </article>""")
    return '<div class="grid grid-2">' + "".join(out) + "</div>"


TOKENS = {
    "agencyRate": lambda a: usd(S["agencyRate"]),
    "altivoraRate": lambda a: usd(S["altivoraRate"]),
    "rateBasisDate": lambda a: esc(S["rateBasisDate"]),
    "rateDiscount": lambda a: pct(1 - S["altivoraRate"] / S["agencyRate"]),
    "hourReduction": lambda a: pct(1 - S["hourFactor"]),
    "hourFactor": lambda a: f"{S['hourFactor']:g}",
    "combined": lambda a: pct(1 - S["hourFactor"] * S["altivoraRate"] / S["agencyRate"]),
    "hireCost": lambda a: usd(S["fullTimeHireCost"]),
    "icon": lambda a: icon(a),
    "calc": lambda a: calc_html(a),
    "form": lambda a: careers_form_html() if a == "careers" else form_html(a),
    "sizes_table": lambda a: sizes_table(),
    "rate_card": lambda a: rate_card(),
    "service_cards": lambda a: service_cards(),
    "condition_cards": lambda a: condition_cards(),
    "site": lambda a: esc(SITE[a]),
    "address": lambda a: address_html(", " if a == "inline" else "<br>"),
    "cta": lambda a: CTA_LABEL,
}
TOKEN_RE = re.compile(r"\{\{([a-zA-Z_]+)(?::([^}]+))?\}\}")


def expand(text):
    def rep(m):
        key, arg = m.group(1), m.group(2)
        if key not in TOKENS:
            raise KeyError(f"Unknown token {{{{{key}}}}}")
        return TOKENS[key](arg)
    prev = None
    while prev != text:  # tokens may produce tokens
        prev, text = text, TOKEN_RE.sub(rep, text)
    return text


# --------------------------------------------------------------------------
# Layout
# --------------------------------------------------------------------------
def asset_version(rel):
    return hashlib.sha1((PUBLIC / rel).read_bytes()).hexdigest()[:10]


def org_schema():
    return {
        "@context": "https://schema.org",
        "@type": "Organization",
        "@id": SITE["url"] + "/#organization",
        "name": SITE["name"],
        "legalName": SITE["legal_name"],
        "url": SITE["url"],
        "logo": SITE["url"] + "/assets/img/icon-512.png",
        "image": SITE["url"] + "/assets/img/og-image.png",
        "email": SITE["email"],
        "telephone": "+1-315-531-0570",
        "foundingDate": SITE["founded"],
        "founder": {"@type": "Person", "name": SITE["founder"]},
        "address": {"@type": "PostalAddress", "streetAddress": SITE["street"], "addressLocality": SITE["city"],
                    "addressRegion": SITE["region"], "postalCode": SITE["postal"], "addressCountry": SITE["country"]},
        "areaServed": {"@type": "Country", "name": "United States"},
        "contactPoint": {"@type": "ContactPoint", "contactType": "sales", "email": SITE["email"],
                         "telephone": "+1-315-531-0570", "areaServed": "US", "availableLanguage": "English"},
    }


def strip_tags(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()


def faq_schema(body):
    items = re.findall(r"<summary>(.*?)</summary>\s*<div class=\"answer\">(.*?)</div>\s*</details>", body, re.S)
    if not items:
        return None
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": strip_tags(q), "acceptedAnswer": {"@type": "Answer", "text": strip_tags(a)}}
        for q, a in items]}


def breadcrumb_schema(crumbs):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": SITE["url"] + (p if p != "/" else "")}
        for i, (n, p) in enumerate(crumbs)]}


def header_html(active):
    cur = ' aria-current="page"'
    items = "".join(
        f'<li><a href="{href}"{cur if key == active else ""}>{label}</a></li>'
        for key, label, href in NAV)
    mobile_items = "".join(
        f'<li><a href="{href}"{cur if key == active else ""}>{label} {icon("arrow")}</a></li>'
        for key, label, href in NAV)
    return f"""<a class="skip-link" href="#main">Skip to content</a>
<header class="site-header">
  <div class="container header-inner">
    <a class="brand" href="/" aria-label="Altivora Technologies home"><img src="/assets/img/logo-dark.png" width="520" height="122" alt="Altivora Technologies"></a>
    <nav class="primary-nav" aria-label="Main"><ul>{items}</ul></nav>
    <a class="btn btn-primary btn-sm header-cta" href="/contact" data-track="Header CTA">{CTA_LABEL}</a>
    <a class="btn btn-primary header-cta-mobile" href="/contact" data-track="Header CTA">{CTA_LABEL}</a>
    <button class="nav-toggle" type="button" aria-expanded="false" aria-controls="mobile-nav" aria-label="Open menu">{icon("menu", "icon-open")}{icon("x", "icon-close")}</button>
  </div>
</header>
<div id="mobile-nav" class="mobile-nav" hidden>
  <nav aria-label="Mobile"><ul><li><a href="/">Home {icon("arrow")}</a></li>{mobile_items}<li><a href="/contact">Contact {icon("arrow")}</a></li></ul></nav>
  <a class="btn btn-primary btn-block" href="/contact" data-track="Mobile menu CTA">{CTA_LABEL}</a>
  <p class="mobile-nav-contact">Prefer to talk? <a href="tel:{SITE['phone_href']}">{SITE['phone']}</a><br><a href="mailto:{SITE['email']}">{SITE['email']}</a></p>
</div>"""


def cta_band(title, text):
    return f"""<section class="cta-band section" aria-labelledby="cta-title">
  <div class="container">
    <span class="eyebrow">Free estimate</span>
    <h2 id="cta-title">{title}</h2>
    <p>{text}</p>
    <div class="btn-row">
      <a class="btn btn-primary" href="/contact" data-track="CTA band">{CTA_LABEL} {icon("arrow")}</a>
      <a class="btn btn-outline-light btn-outline" href="/how-you-save">See how you save</a>
    </div>
    <p class="cta-meta">Or call <a href="tel:{SITE['phone_href']}">{SITE['phone']}</a> · <a href="mailto:{SITE['email']}">{SITE['email']}</a></p>
  </div>
</section>"""


def footer_html():
    svc = "".join(f'<li><a href="/services/{s["slug"]}">{esc(s["name"])}</a></li>' for s in SERVICES)
    pages = "".join(f'<li><a href="{h}">{l}</a></li>' for _, l, h in NAV) + '<li><a href="/contact">Contact</a></li>'
    return f"""<footer class="site-footer">
  <div class="container">
    <div class="footer-grid">
      <div class="footer-brand">
        <a href="/" aria-label="Altivora Technologies home"><img src="/assets/img/logo-white.png" width="520" height="122" alt="Altivora Technologies" loading="lazy"></a>
        <p>Custom AI software for U.S. businesses at about {TOKENS['rateDiscount'](None)} below typical U.S. agency rates, with AI-assisted development that also reduces the hours.</p>
      </div>
      <nav aria-labelledby="ft-services"><h2 id="ft-services">Services</h2><ul>{svc}</ul></nav>
      <nav aria-labelledby="ft-company"><h2 id="ft-company">Company</h2><ul>{pages}</ul></nav>
      <div>
        <h2>Contact</h2>
        <ul>
          <li><a href="mailto:{SITE['email']}">{SITE['email']}</a></li>
          <li><a href="tel:{SITE['phone_href']}">{SITE['phone']}</a></li>
          <li><address>{SITE['legal_name']}<br>{address_html()}<br>USA</address></li>
        </ul>
      </div>
    </div>
    <div class="footer-bottom">
      <p class="mb-0">© <span data-year>{datetime.date.today().year}</span> {SITE['legal_name']}. A {SITE['state']} limited liability company.</p>
      <ul><li><a href="/privacy">Privacy Policy</a></li><li><a href="/terms">Terms of Use</a></li><li><button type="button" class="link-plain" data-cookie-settings>Cookie settings</button></li><li><a href="/contact">Contact</a></li></ul>
    </div>
  </div>
</footer>
<div class="cookie-banner" id="cookie-banner" role="region" aria-labelledby="cookie-title" hidden>
  <div class="cookie-inner">
    <p class="cookie-title" id="cookie-title">We value your privacy</p>
    <p class="cookie-text">We use cookies and similar technologies for anonymous analytics that help us improve this site. <strong>Accept</strong> to allow them, or <strong>Dismiss</strong> to use essential storage only. You can change this anytime in “Cookie settings”. <a href="/privacy#cookies">Privacy Policy</a></p>
    <div class="cookie-actions">
      <button type="button" class="btn btn-outline btn-sm" data-consent="dismissed">Dismiss</button>
      <button type="button" class="btn btn-primary btn-sm" data-consent="accepted">Accept</button>
    </div>
  </div>
</div>"""


def render_page(meta, body):
    path = meta["path"]
    url = SITE["url"] + ("" if path == "/" else path)
    title = meta["title"]
    desc = meta["description"]
    css_v = asset_version("assets/css/site.css")
    js_v = asset_version("assets/js/site.js")
    set_v = asset_version("assets/js/settings.js")

    schemas = [org_schema()]
    if path == "/":
        schemas.append({"@context": "https://schema.org", "@type": "WebSite", "name": SITE["name"], "url": SITE["url"],
                        "publisher": {"@id": SITE["url"] + "/#organization"}})
    if meta.get("crumbs"):
        schemas.append(breadcrumb_schema([("Home", "/")] + [tuple(c) for c in meta["crumbs"]]))
    fs = faq_schema(body)
    if fs:
        schemas.append(fs)
    for extra in meta.get("schema", []):
        schemas.append(extra)
    ld = "\n".join(
        '<script type="application/ld+json">' + json.dumps(s, ensure_ascii=False).replace("</", "<\\/") + "</script>"
        for s in schemas)

    robots = '<meta name="robots" content="noindex">\n' if meta.get("noindex") else ""
    cta = ""
    if meta.get("cta", True):
        cta = cta_band(meta.get("cta_title", "Tell us what you want to build."),
                       meta.get("cta_text", f"Get a free, written estimate with the savings breakdown, usually within {SITE['reply_time']}."))

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
{robots}<link rel="canonical" href="{url}">
<meta name="theme-color" content="#0b1628">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{SITE['name']}">
<meta property="og:locale" content="en_US">
<meta property="og:title" content="{esc(meta.get('og_title', title))}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE['url']}/assets/img/og-image.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="Altivora Technologies: custom AI software, built for about 20% less.">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.ico" sizes="32x32">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/assets/img/apple-touch-icon.png">
<link rel="manifest" href="/site.webmanifest">
<link rel="preload" href="/assets/fonts/inter-latin-var.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/assets/css/site.css?v={css_v}">
<script src="/assets/js/settings.js?v={set_v}" defer></script>
<script src="/assets/js/site.js?v={js_v}" defer></script>
{ld}
</head>
<body>
{header_html(meta.get("nav"))}
<main id="main">
{body}
</main>
{cta}
{footer_html()}
</body>
</html>
"""


def parse_source(text, name):
    m = re.match(r"\s*<!--(\{.*?\})-->\s*", text, re.S)
    if not m:
        raise ValueError(f"{name}: missing <!--{{json meta}}--> header")
    return json.loads(m.group(1)), text[m.end():]


def page_hero(crumbs, eyebrow, h1, lead, buttons=True):
    bc = ""
    if crumbs:
        parts = '<li><a href="/">Home</a></li>'
        for i, (n, p) in enumerate(crumbs):
            parts += f'<li><a href="{p}">{esc(n)}</a></li>' if i < len(crumbs) - 1 else f'<li aria-current="page">{esc(n)}</li>'
        bc = f'<nav class="breadcrumbs" aria-label="Breadcrumb"><ol>{parts}</ol></nav>'
    btns = ""
    if buttons:
        btns = (f'<div class="btn-row"><a class="btn btn-primary" href="/contact" data-track="Hero CTA">{CTA_LABEL} {icon("arrow")}</a>'
                f'<a class="btn btn-outline" href="/how-you-save">See how you save</a></div>')
    return f"""<section class="hero page-hero">
  <div class="container">
    {bc}
    <span class="eyebrow">{eyebrow}</span>
    <h1>{h1}</h1>
    <p class="lead">{lead}</p>
    {btns}
  </div>
</section>"""


def service_page(s):
    crumbs = [["Services", "/services"], [s["name"], f"/services/{s['slug']}"]]
    who = "".join(f"<li>{w}</li>" for w in s["who"])
    deliver = "".join(f"<li>{d}</li>" for d in s["deliverables"])
    ex_rows = "".join(
        f'<tr><th scope="row">{esc(e[0])}</th><td data-label="Timeline" class="num">{e[1]}</td>'
        f'<td data-label="Illustrative range" class="num hl">{e[2]}</td><td data-label="What moves the price">{e[3]}</td></tr>'
        for e in s["examples"])
    conds = {c["n"]: c for c in CONDITIONS}
    cond_cards = "".join(
        f'<a class="card card-link" href="/how-you-save#{conds[n]["id"]}"><span class="num tag tag-teal">Condition {n}</span>'
        f'<h3 class="mt-1">{esc(conds[n]["name"])}</h3><p>{why}</p><span class="link-arrow">See the arithmetic {icon("arrow")}</span></a>'
        for n, why in s["conditions"])
    tech = "".join(f"<li>{esc(t)}</li>" for t in s["tech"])
    faqs = "".join(f'<details><summary>{q}</summary><div class="answer"><p>{a}</p></div></details>' for q, a in s["faqs"])
    others = "".join(
        f'<li><a href="/services/{o["slug"]}">{esc(o["name"])}</a></li>' for o in SERVICES if o["slug"] != s["slug"])

    body = page_hero(crumbs, esc(s["name"]), s["headline"], s["intro"]) + f"""
<section class="section">
  <div class="container split">
    <div>
      <span class="eyebrow">Who it's for</span>
      <h2>Sound familiar?</h2>
      <ul class="check-list">{who}</ul>
    </div>
    <div class="card card-soft">
      <span class="icon-badge">{icon(s["icon"])}</span>
      <h3>What you get</h3>
      <ul class="check-list">{deliver}</ul>
    </div>
  </div>
</section>
<section class="section section-alt section-line">
  <div class="container">
    <div class="section-head">
      <span class="eyebrow">Typical projects</span>
      <h2>What projects like this cost</h2>
      <p>Ranges are illustrative. Your written estimate gives a fixed price or a capped budget for your exact scope.</p>
    </div>
    <div class="table-wrap"><table class="table">
      <thead><tr><th scope="col">Project</th><th scope="col">Timeline</th><th scope="col">Illustrative range</th><th scope="col">What moves the price</th></tr></thead>
      <tbody>{ex_rows}</tbody>
      <caption>Illustrative scenarios, not quotes. Based on Altivora's illustrative rate of {usd(S['altivoraRate'])}/hr.</caption>
    </table></div>
    <div class="note mt-2">{icon("target")}<p><strong>A good first project:</strong> {s["first_project"]}</p></div>
  </div>
</section>
<section class="section">
  <div class="container">
    <div class="section-head">
      <span class="eyebrow">How you save</span>
      <h2>Where the saving comes from here</h2>
      <p>{s["saving_angle"]}</p>
    </div>
    <div class="grid grid-3">{cond_cards}</div>
  </div>
</section>
<section class="section section-alt section-line">
  <div class="container split">
    <div>
      <span class="eyebrow">For technical buyers</span>
      <h2>Technology we use</h2>
      <p class="muted">We pick tools that fit your existing stack and that your team can maintain after handover. You own the code and the accounts.</p>
      <ul class="tech-list">{tech}</ul>
    </div>
    <div>
      <span class="eyebrow">Related questions</span>
      <h2>Questions buyers ask</h2>
      <div class="faq">{faqs}</div>
    </div>
  </div>
</section>
<section class="section-sm">
  <div class="container">
    <p class="muted mb-0"><strong>Other services:</strong></p>
    <ul class="tech-list mt-1">{others}</ul>
  </div>
</section>"""
    meta = {"title": s["title"], "description": s["description"], "path": f"/services/{s['slug']}", "nav": "services",
            "crumbs": crumbs,
            "schema": [{"@context": "https://schema.org", "@type": "Service", "name": s["name"], "description": s["description"],
                        "provider": {"@id": SITE["url"] + "/#organization"}, "areaServed": {"@type": "Country", "name": "United States"},
                        "url": SITE["url"] + f"/services/{s['slug']}"}],
            "cta_title": s.get("cta_title", "Start with one small, fixed-price project."),
            "cta_text": f"Tell us what you need and get a written estimate with the savings breakdown within {SITE['reply_time']}."}
    return meta, body


# --------------------------------------------------------------------------
# Build
# --------------------------------------------------------------------------
def write(rel, content):
    out = PUBLIC / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(content, encoding="utf-8", newline="\n")


def make_favicon_ico():
    png = (PUBLIC / "assets/img/favicon-32.png").read_bytes()
    header = struct.pack("<HHH", 0, 1, 1)
    entry = struct.pack("<BBBBHHII", 32, 32, 0, 0, 1, 32, len(png), 6 + 16)
    (PUBLIC / "favicon.ico").write_bytes(header + entry + png)


def build():
    pages = []
    for src in sorted((SRC / "pages").rglob("*.html")):
        meta, body = parse_source(src.read_text(encoding="utf-8"), src.name)
        if meta.get("hero"):
            h = meta["hero"]
            body = page_hero(meta.get("crumbs"), h["eyebrow"], h["h1"], h["lead"], h.get("buttons", True)) + body
        pages.append((meta, body))
    for s in SERVICES:
        pages.append(service_page(s))

    sitemap = []
    for meta, body in pages:
        body = expand(body)
        for k in ("title", "description"):
            meta[k] = expand(meta[k])
        html_out = render_page(meta, body)
        path = meta["path"]
        rel = "index.html" if path == "/" else path.lstrip("/") + ".html"
        write(rel, html_out)
        if not meta.get("noindex"):
            sitemap.append(path)
        print(f"  built {rel}")

    today = datetime.date.today().isoformat()
    prio = {"/": "1.0", "/how-you-save": "0.9", "/services": "0.9", "/pricing": "0.9", "/contact": "0.8"}
    urls = "".join(
        f"<url><loc>{SITE['url'] + ('' if p == '/' else p)}</loc><lastmod>{today}</lastmod><priority>{prio.get(p, '0.7')}</priority></url>"
        for p in sorted(sitemap, key=lambda p: (p != "/", p)))
    write("sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n')
    write("robots.txt", f"User-agent: *\nAllow: /\nDisallow: /api/\n\nSitemap: {SITE['url']}/sitemap.xml\n")
    write("site.webmanifest", json.dumps({
        "name": SITE["name"], "short_name": "Altivora", "start_url": "/", "display": "standalone",
        "background_color": "#ffffff", "theme_color": "#0b1628",
        "icons": [{"src": "/assets/img/icon-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "/assets/img/icon-512.png", "sizes": "512x512", "type": "image/png"}]}, indent=2) + "\n")
    write("favicon.svg", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"><rect width="512" height="512" rx="112" fill="#0b1628"/>'
          '<rect x="115" y="277" width="84" height="115" rx="24" fill="#fff"/><rect x="225" y="196" width="84" height="196" rx="24" fill="#fff"/>'
          '<rect x="335" y="120" width="84" height="272" rx="24" fill="#14b8a6"/></svg>\n')
    make_favicon_ico()
    print(f"Done: {len(pages)} pages -> {PUBLIC}")


if __name__ == "__main__":
    build()
