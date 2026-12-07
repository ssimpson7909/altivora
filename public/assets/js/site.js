/* Altivora Technologies — site behaviour (no dependencies). */
(function () {
  "use strict";

  var S = window.ALTIVORA_SETTINGS || {};
  var money = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
  var num = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
  function $(sel, ctx) { return (ctx || document).querySelector(sel); }
  function $$(sel, ctx) { return Array.prototype.slice.call((ctx || document).querySelectorAll(sel)); }

  /* ---------- Cookie consent ----------
   * Analytics loads only after the visitor clicks "Accept".
   * "Dismiss" = essential storage only. The choice is stored in localStorage
   * (strictly necessary to remember it) and asked again after 6 months.
   */
  var CONSENT_KEY = "altivora-consent";
  var CONSENT_MAX_AGE = 1000 * 60 * 60 * 24 * 182; // ~6 months
  var analyticsLoaded = false;

  function readConsent() {
    try {
      var v = JSON.parse(localStorage.getItem(CONSENT_KEY) || "null");
      if (!v || (v.choice !== "accepted" && v.choice !== "dismissed")) return null;
      if (!v.ts || Date.now() - v.ts > CONSENT_MAX_AGE) return null;
      return v.choice;
    } catch (e) { return null; }
  }
  function saveConsent(choice) {
    try { localStorage.setItem(CONSENT_KEY, JSON.stringify({ choice: choice, ts: Date.now(), v: 1 })); } catch (e) { /* private mode */ }
  }
  function loadAnalytics() {
    if (analyticsLoaded) return;
    analyticsLoaded = true;
    window.va = window.va || function () { (window.vaq = window.vaq || []).push(arguments); };
    var s = document.createElement("script");
    s.src = "/_vercel/insights/script.js";
    s.defer = true;
    document.head.appendChild(s);
  }
  function track(name, data) {
    if (!analyticsLoaded) return;
    try { window.va("event", { name: name, data: data || {} }); } catch (e) { /* ignore */ }
  }

  var banner = $("#cookie-banner");
  var returnFocus = null;
  function showBanner(fromSettings) {
    if (!banner) return;
    returnFocus = fromSettings ? document.activeElement : null;
    banner.hidden = false;
    requestAnimationFrame(function () { banner.classList.add("is-visible"); });
    if (fromSettings) { var first = $("[data-consent]", banner); if (first) first.focus(); }
  }
  function hideBanner() {
    if (!banner) return;
    banner.classList.remove("is-visible");
    banner.hidden = true;
    if (returnFocus && returnFocus.focus) returnFocus.focus();
    returnFocus = null;
  }
  if (banner) {
    $$("[data-consent]", banner).forEach(function (btn) {
      btn.addEventListener("click", function () {
        var choice = btn.getAttribute("data-consent");
        var wasLoaded = analyticsLoaded;
        saveConsent(choice);
        hideBanner();
        if (choice === "accepted") loadAnalytics();
        else if (wasLoaded) location.reload(); // withdraw consent: reload without analytics
      });
    });
    banner.addEventListener("keydown", function (e) { if (e.key === "Escape" && readConsent()) hideBanner(); });
  }
  $$("[data-cookie-settings]").forEach(function (btn) {
    btn.addEventListener("click", function () { showBanner(true); });
  });
  var consent = readConsent();
  if (consent === "accepted") loadAnalytics();
  else if (!consent) showBanner(false);
  document.addEventListener("click", function (e) {
    var el = e.target.closest ? e.target.closest("[data-track]") : null;
    if (el) track(el.getAttribute("data-track"), { page: location.pathname });
  });

  /* ---------- Header ---------- */
  var header = $(".site-header");
  if (header) {
    var onScroll = function () { header.classList.toggle("is-scrolled", window.scrollY > 4); };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
  }

  var toggle = $(".nav-toggle");
  var mobileNav = $("#mobile-nav");
  function setNav(open) {
    if (!toggle || !mobileNav) return;
    toggle.setAttribute("aria-expanded", open ? "true" : "false");
    toggle.setAttribute("aria-label", open ? "Close menu" : "Open menu");
    mobileNav.hidden = !open;
    document.body.classList.toggle("nav-open", open);
  }
  if (toggle && mobileNav) {
    toggle.addEventListener("click", function () { setNav(toggle.getAttribute("aria-expanded") !== "true"); });
    mobileNav.addEventListener("click", function (e) { if (e.target.closest("a")) setNav(false); });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && toggle.getAttribute("aria-expanded") === "true") { setNav(false); toggle.focus(); }
    });
    window.addEventListener("resize", function () { if (window.innerWidth >= 1080) setNav(false); });
  }

  /* ---------- Savings calculator ---------- */
  function initCalculator(root) {
    var mode = root.getAttribute("data-mode") || "simple";
    var sizes = S.sizes || {};
    var state = { size: S.defaultSize || "mid", customHours: null, quote: null, quoteType: "rate", equity: 0, team: false };
    var touched = false;

    var out = function (key) { return $('[data-out="' + key + '"]', root); };
    var customWrap = $("[data-custom-wrap]", root);
    var customBtn = $("[data-custom-toggle]", root);
    var customInput = $("[data-custom-hours]", root);
    var customHint = $("[data-custom-hint]", root);
    var quoteInput = $("[data-quote]", root);
    var quoteType = $("[data-quote-type]", root);
    var quoteHint = $("[data-quote-hint]", root);

    function setText(key, text) { var el = out(key); if (el) el.textContent = text; }
    function show(key, visible) { var el = out(key); if (el) el.hidden = !visible; }

    function hint(el, text, warn) {
      if (!el) return;
      el.textContent = text || "";
      el.hidden = !text;
      el.classList.toggle("is-warn", !!warn);
    }

    function compute() {
      var Ra = S.agencyRate, Rb = S.altivoraRate, f = S.hourFactor;
      var H = (sizes[state.size] || sizes.mid).hours;
      var usingCustom = false;
      if (state.customHours != null) { H = state.customHours; usingCustom = true; }

      var agencyLabel = "Typical U.S. agency";
      var agencyRate = Ra;
      var agencyTotal = H * Ra;
      var quoteMode = null;
      if (state.quote != null) {
        if (state.quoteType === "rate") {
          agencyRate = state.quote; agencyTotal = H * state.quote; agencyLabel = "Your quoted rate"; quoteMode = "rate";
        } else {
          agencyTotal = state.quote; agencyRate = state.quote / H; agencyLabel = "Your current quote"; quoteMode = "total";
        }
      }
      var altHours = Math.round(H * f);
      var altTotal = altHours * Rb;
      var save = agencyTotal - altTotal;
      var pct = agencyTotal > 0 ? (save / agencyTotal) * 100 : 0;
      return {
        H: H, usingCustom: usingCustom, agencyLabel: agencyLabel, agencyRate: agencyRate, agencyTotal: agencyTotal,
        quoteMode: quoteMode, altHours: altHours, altTotal: altTotal, save: save, pct: pct,
        rateSave: H * (agencyRate - Rb), hourSave: (H - altHours) * Rb
      };
    }

    function render() {
      var r = compute();
      var max = Math.max(r.agencyTotal, r.altTotal, 1);
      setText("agency-label", r.agencyLabel);
      setText("agency-total", money.format(r.agencyTotal));
      setText("altivora-total", money.format(r.altTotal));
      var ab = $('[data-bar="agency"]', root), bb = $('[data-bar="altivora"]', root);
      if (ab) ab.style.width = (r.agencyTotal / max * 100).toFixed(1) + "%";
      if (bb) bb.style.width = (r.altTotal / max * 100).toFixed(1) + "%";

      var positive = r.save > 0;
      show("save-block", positive);
      show("lower-msg", !positive);
      if (positive) {
        setText("save", money.format(r.save));
        setText("pct", "(" + Math.round(r.pct) + "% less)");
      }

      // Breakdown
      var showSplit = positive && !r.quoteMode || (positive && r.quoteMode === "rate" && r.rateSave >= 0);
      show("row-rate", showSplit);
      show("row-hours", showSplit);
      show("row-quote", positive && !showSplit);
      setText("rate-save", money.format(Math.max(r.rateSave, 0)));
      setText("hours-save", money.format(r.hourSave));
      setText("quote-total", money.format(r.agencyTotal));
      setText("alt-detail", num.format(r.altHours) + " hrs × " + money.format(S.altivoraRate) + "/hr");
      setText("agency-detail", num.format(r.H) + " hrs × " + money.format(Math.round(r.agencyRate)) + "/hr");
      setText("hours", num.format(r.H));
      setText("alt-hours", num.format(r.altHours));

      // Equity box
      if (state.equity > 0) {
        var eq = r.altTotal * state.equity;
        setText("eq-cash", money.format(r.altTotal - eq));
        setText("eq-equity", money.format(eq));
        setText("eq-pct", Math.round(state.equity * 100) + "%");
        var c = $('[data-eq-bar="cash"]', root), e = $('[data-eq-bar="equity"]', root);
        if (c) c.style.width = (100 - state.equity * 100) + "%";
        if (e) e.style.width = (state.equity * 100) + "%";
      }
      show("equity-box", state.equity > 0);
      show("team-box", state.team);

      // Estimate link carries the selection into the contact form
      var link = $("[data-estimate-link]", root);
      if (link) {
        var p = new URLSearchParams();
        p.set("size", state.size);
        if (r.usingCustom) p.set("hours", String(r.H));
        if (state.equity > 0) p.set("equity", String(Math.round(state.equity * 100)));
        if (state.team) p.set("team", "1");
        if (r.quoteMode) p.set("quote", r.quoteMode === "rate" ? "$" + state.quote + "/hr" : money.format(state.quote));
        link.setAttribute("href", "/contact?" + p.toString() + "#estimate");
      }
    }

    function touch() {
      if (!touched) { touched = true; track("Calculator used", { page: location.pathname }); }
    }

    $$('input[name$="-size"]', root).forEach(function (input) {
      if (input.checked) state.size = input.value;
      input.addEventListener("change", function () {
        state.size = input.value;
        if (customInput && state.customHours != null) {
          state.customHours = null; customInput.value = ""; hint(customHint, "");
        }
        touch(); render();
      });
    });

    if (customBtn && customWrap) {
      customBtn.addEventListener("click", function () {
        var open = customWrap.hidden;
        customWrap.hidden = !open;
        customBtn.setAttribute("aria-expanded", open ? "true" : "false");
        if (open && customInput) customInput.focus();
        if (!open && customInput) { customInput.value = ""; state.customHours = null; hint(customHint, ""); render(); }
      });
    }
    if (customInput) {
      customInput.addEventListener("input", function () {
        var v = parseFloat(customInput.value);
        touch();
        if (!customInput.value) { state.customHours = null; hint(customHint, ""); }
        else if (!isFinite(v) || v < S.minHours) {
          state.customHours = null;
          hint(customHint, "Projects under about " + S.minHours + " hours see only a small saving — tell us about it and we'll quote it directly.", true);
        } else if (v > S.maxHours) {
          state.customHours = null;
          hint(customHint, "For more than " + num.format(S.maxHours) + " hours, let's scope it together.", true);
        } else { state.customHours = Math.round(v); hint(customHint, ""); }
        render();
      });
    }

    function readQuote() {
      if (!quoteInput) return;
      var raw = quoteInput.value.replace(/[^0-9.]/g, "");
      var v = parseFloat(raw);
      var type = quoteType ? quoteType.value : "rate";
      state.quoteType = type;
      if (!raw) { state.quote = null; hint(quoteHint, "Leave blank to compare with the typical U.S. agency rate."); render(); return; }
      var H = state.customHours != null ? state.customHours : (sizes[state.size] || sizes.mid).hours;
      var impliedRate = type === "rate" ? v : v / H;
      if (!isFinite(v) || v <= 0) { state.quote = null; hint(quoteHint, "Enter a number.", true); }
      else if (impliedRate < S.minQuoteRate || impliedRate > S.maxQuoteRate) {
        state.quote = null;
        hint(quoteHint, type === "rate"
          ? "Enter an hourly rate between $" + S.minQuoteRate + " and $" + S.maxQuoteRate + "."
          : "That total works out to about " + money.format(impliedRate) + "/hr for " + num.format(H) + " hours. Check the project size or hours above.", true);
      } else { state.quote = v; hint(quoteHint, "Comparing with your quote instead of the benchmark."); }
      touch(); render();
    }
    if (quoteInput) quoteInput.addEventListener("input", readQuote);
    if (quoteType) quoteType.addEventListener("change", readQuote);
    // re-validate the quote when hours change
    root.addEventListener("change", function (e) { if (quoteInput && quoteInput.value && e.target !== quoteType && e.target !== quoteInput) readQuote(); });

    $$('input[name$="-pay"]', root).forEach(function (input) {
      if (input.checked) state.equity = parseFloat(input.value) || 0;
      input.addEventListener("change", function () { state.equity = parseFloat(input.value) || 0; touch(); render(); });
    });
    var team = $("[data-team]", root);
    if (team) team.addEventListener("change", function () { state.team = team.checked; touch(); render(); });

    var estimateLink = $("[data-estimate-link]", root);
    if (estimateLink) estimateLink.addEventListener("click", function () { track("Get my exact estimate", { page: location.pathname, size: state.size, mode: mode }); });

    render();
  }
  $$("[data-calculator]").forEach(initCalculator);

  /* ---------- Pricing: "which fits me?" helper ---------- */
  var helper = $("[data-model-helper]");
  if (helper) {
    var result = $("[data-helper-result]");
    var names = {
      fixed: "Fixed price", capped: "Capped time and materials", team: "Dedicated team",
      discovery: "Paid discovery sprint", equity: "Part-equity (qualified startups)"
    };
    var why = {
      fixed: "Your scope is clear, so you can know the full price before we start and pay by milestone.",
      capped: "Your scope may still move, so you pay only for hours used, never above an agreed ceiling.",
      team: "You need steady capacity for months, so a monthly team fee beats hiring and idle payroll.",
      discovery: "Your idea isn't fully defined yet. A short paid sprint produces a written scope and a fixed estimate, and the fee is credited toward the build.",
      equity: "Cash is your main constraint. Start with a discovery sprint, then we can discuss paying part of the fee in equity if you qualify."
    };
    var update = function () {
      var scope = ($('input[name="q-scope"]:checked', helper) || {}).value;
      var length = ($('input[name="q-length"]:checked', helper) || {}).value;
      var cash = ($('input[name="q-cash"]:checked', helper) || {}).value;
      if (!scope || !length || !cash) return;
      var pick = scope === "no" ? "discovery" : "fixed";
      if (scope === "some") pick = "capped";
      if (length === "ongoing" && scope !== "no") pick = "team";
      if (cash === "startup") pick = "equity";
      $$(".model-card").forEach(function (c) { c.classList.toggle("is-match", c.getAttribute("data-model") === pick); });
      result.hidden = false;
      result.innerHTML = "";
      var p = document.createElement("p");
      p.className = "mb-0";
      var s = document.createElement("strong");
      s.textContent = "Suggested: " + names[pick] + ". ";
      p.appendChild(s);
      p.appendChild(document.createTextNode(why[pick] + " "));
      var a = document.createElement("a");
      a.href = "#model-" + pick;
      a.textContent = "See the details";
      p.appendChild(a);
      result.appendChild(p);
      track("Pricing helper used", { model: pick });
    };
    helper.addEventListener("change", update);
  }

  /* ---------- Estimate form ---------- */
  function setRole(form, role) {
    var sel = $('[name="role"]', form);
    if (sel && role && $('option[value="' + role + '"]', sel)) sel.value = role;
  }
  $$("[data-apply-role]").forEach(function (a) {
    a.addEventListener("click", function (e) {
      var form = $('form[data-estimate-form] [name="role"]');
      if (!form) return;
      e.preventDefault();
      setRole(form.form, a.getAttribute("data-apply-role"));
      var target = $("#apply");
      if (target) target.scrollIntoView({ behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
      history.replaceState(null, "", "?role=" + encodeURIComponent(a.getAttribute("data-apply-role")) + "#apply");
      setTimeout(function () { var n = $('[name="name"]', form.form); if (n) n.focus({ preventScroll: true }); }, 400);
    });
  });

  function prefill(form) {
    var q = new URLSearchParams(location.search);
    setRole(form, q.get("role"));
    var size = q.get("size");
    var sizeSelect = $('[name="projectSize"]', form);
    if (sizeSelect && size && $('option[value="' + size + '"]', sizeSelect)) sizeSelect.value = size;
    var equity = q.get("equity");
    var eqBox = $('[name="equityInterest"]', form);
    if (eqBox && equity) eqBox.checked = true;
    var notes = [];
    if (q.get("hours")) notes.push("Hours: " + q.get("hours"));
    if (equity) notes.push("Equity: " + equity + "% of fee");
    if (q.get("team")) notes.push("Interested in an ongoing team");
    if (q.get("quote")) notes.push("Current quote: " + q.get("quote"));
    var calc = $('[name="calculator"]', form);
    if (calc && (size || notes.length)) calc.value = ["Calculator size: " + (size || "n/a")].concat(notes).join("; ");
  }

  function setError(field, message) {
    var wrap = field.closest(".field") || field.closest(".check-wrap");
    if (!wrap) return;
    var id = field.id + "-error";
    var el = document.getElementById(id);
    if (message) {
      field.setAttribute("aria-invalid", "true");
      if (!el) {
        el = document.createElement("p");
        el.className = "field-error"; el.id = id;
        wrap.appendChild(el);
      }
      el.textContent = message;
      field.setAttribute("aria-describedby", id);
    } else {
      field.removeAttribute("aria-invalid");
      if (el) el.remove();
      field.removeAttribute("aria-describedby");
    }
  }

  var RESUME_EXT = /\.(pdf|docx?)$/i;
  function fileError(f) {
    var file = f.files && f.files[0];
    if (!file) return "Please upload your resume.";
    if (!RESUME_EXT.test(file.name)) return "Please upload a PDF, DOC or DOCX file.";
    var max = Number(f.getAttribute("data-max-bytes")) || 3145728;
    if (file.size > max) return "This file is " + formatBytes(file.size) + ". Please upload a file up to " + formatBytes(max) + ".";
    if (file.size === 0) return "This file appears to be empty.";
    return "";
  }
  function formatBytes(n) {
    return n >= 1048576 ? (n / 1048576).toFixed(1).replace(/\.0$/, "") + " MB" : Math.max(1, Math.round(n / 1024)) + " KB";
  }

  function validate(form) {
    var first = null;
    var seenRadio = {};
    $$("[required]", form).forEach(function (f) {
      var msg = "";
      if (f.type === "radio") {
        if (seenRadio[f.name]) return;
        seenRadio[f.name] = true;
        var group = $$('input[type="radio"][name="' + f.name + '"]', form);
        if (!group.some(function (r) { return r.checked; })) msg = "Please choose an answer.";
        setError(group[0], msg);
        if (msg && !first) first = group[0];
        return;
      }
      if (f.type === "file") {
        msg = fileError(f);
        setError(f, msg);
        if (msg && !first) first = f;
        return;
      }
      if (f.type === "url" && f.value.trim() && !/^https?:\/\//i.test(f.value.trim())) f.value = "https://" + f.value.trim();
      if (f.type === "checkbox" && !f.checked) msg = "Please confirm to continue.";
      else if (f.type === "url" && f.value.trim() && !/^https?:\/\/[^\s.]+\.[^\s]{2,}$/i.test(f.value.trim())) msg = "Please enter a full link, like linkedin.com/in/yourname.";
      else if (f.type !== "checkbox" && !f.value.trim()) msg = "This field is required.";
      else if (f.type === "email" && !/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(f.value.trim())) msg = "Please enter a valid email address.";
      else if (f.type === "tel" && f.value.replace(/\D/g, "").length < 10) msg = "Please enter a phone number with area code.";
      setError(f, msg);
      if (msg && !first) first = f;
    });
    $$('input[type="url"]:not([required])', form).forEach(function (f) {
      var v = f.value.trim();
      if (v && !/^https?:\/\//i.test(v)) { v = "https://" + v; f.value = v; }
      var msg = v && !/^https?:\/\/[^\s.]+\.[^\s]{2,}$/i.test(v) ? "Please enter a full link, like linkedin.com/in/yourname." : "";
      setError(f, msg);
      if (msg && !first) first = f;
    });
    if (first) first.focus();
    return !first;
  }

  /* ---------- File upload (resume) ---------- */
  $$("[data-dropzone]").forEach(function (zone) {
    var input = $("input[type=file]", zone);
    var empty = $("[data-dropzone-empty]", zone);
    var filled = $("[data-dropzone-file]", zone);
    function render() {
      var file = input.files && input.files[0];
      var msg = file ? fileError(input) : "";
      if (file && !msg) {
        $("[data-dropzone-name]", zone).textContent = file.name;
        $("[data-dropzone-size]", zone).textContent = formatBytes(file.size);
        empty.hidden = true; filled.hidden = false;
      } else {
        if (file) input.value = "";
        empty.hidden = false; filled.hidden = true;
      }
      if (msg || input.getAttribute("aria-invalid") === "true") setError(input, msg);
    }
    input.addEventListener("change", render);
    $("[data-dropzone-remove]", zone).addEventListener("click", function () {
      input.value = ""; render(); input.focus();
    });
    ["dragenter", "dragover"].forEach(function (ev) {
      zone.addEventListener(ev, function (e) { e.preventDefault(); zone.classList.add("is-over"); });
    });
    ["dragleave", "drop"].forEach(function (ev) {
      zone.addEventListener(ev, function (e) { e.preventDefault(); zone.classList.remove("is-over"); });
    });
    zone.addEventListener("drop", function (e) {
      if (!e.dataTransfer || !e.dataTransfer.files.length) return;
      try { input.files = e.dataTransfer.files; } catch (err) { return; }
      render();
    });
  });

  function readFile(file) {
    return new Promise(function (resolve, reject) {
      var r = new FileReader();
      r.onload = function () { resolve(String(r.result).split(",")[1] || ""); };
      r.onerror = function () { reject(r.error); };
      r.readAsDataURL(file);
    });
  }

  $$("form[data-estimate-form]").forEach(function (form) {
    prefill(form);
    var started = Date.now();
    var startedField = $('[name="startedAt"]', form);
    if (startedField) startedField.value = String(started);
    var status = $("[data-form-status]", form.parentNode) || $("[data-form-status]");
    var button = $('button[type="submit"]', form);
    var original = button ? button.innerHTML : "";

    $$("[required]", form).forEach(function (f) {
      if (f.type === "file") return; // the upload widget shows its own errors
      f.addEventListener(/^(checkbox|radio|select-one)$/.test(f.type) ? "change" : "blur", function () {
        var g = f.type === "radio" ? $('input[name="' + f.name + '"]', form) : f;
        if (g.getAttribute("aria-invalid") === "true") validate(form);
      });
    });

    form.addEventListener("submit", function (e) {
      e.preventDefault();
      if (!validate(form)) return;
      var data = {};
      new FormData(form).forEach(function (v, k) {
        if (typeof v !== "string") return;
        v = v.trim();
        data[k] = data[k] ? data[k] + ", " + v : v;
      });
      if (!data.name && (data.firstName || data.lastName)) data.name = [data.firstName, data.lastName].filter(Boolean).join(" ");
      var fileInput = $('input[type="file"]', form);
      var file = fileInput && fileInput.files && fileInput.files[0];
      data.equityInterest = !!(form.elements.equityInterest && form.elements.equityInterest.checked);
      data.consent = !!(form.elements.consent && form.elements.consent.checked);
      data.page = location.pathname;

      if (button) { button.setAttribute("aria-busy", "true"); button.innerHTML = '<span class="spinner" aria-hidden="true"></span> Sending…'; }
      status.hidden = true;

      (file ? readFile(file).then(function (b64) {
        data.resumeName = file.name;
        data.resumeType = file.type || "";
        data.resumeData = b64;
      }) : Promise.resolve()).then(function () {
        return fetch("/api/contact", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(data)
        });
      }).then(function (res) {
        return res.json().catch(function () { return {}; }).then(function (body) { return { ok: res.ok, body: body }; });
      }).then(function (r) {
        if (!r.ok) throw new Error(r.body && r.body.error || "send_failed");
        if (data.kind === "careers") track("Job application submitted", { role: data.role || "n/a" });
        else track("Estimate form submitted", { page: location.pathname, size: data.projectSize || "n/a", equity: data.equityInterest ? "yes" : "no" });
        form.hidden = true;
        status.className = "form-status is-success";
        status.innerHTML = "";
        var h = document.createElement("p");
        var strong = document.createElement("strong");
        strong.textContent = data.kind === "careers" ? "Thanks — your application is in." : "Thanks — your request is in.";
        h.appendChild(strong);
        var p = document.createElement("p");
        p.textContent = form.getAttribute("data-success") ||
          ("We reply within 2 business days with next steps or questions about your project. A copy of your request is on its way to " + (data.email || "your inbox") + ".");
        status.appendChild(h); status.appendChild(p);
        status.hidden = false;
        status.focus();
      }).catch(function () {
        var to = form.getAttribute("data-fallback-email");
        var isCareers = data.kind === "careers";
        var subject = encodeURIComponent((form.getAttribute("data-mail-subject") ? form.getAttribute("data-mail-subject") + " from " : isCareers ? "Job application from " : "Estimate request from ") + (data.name || "website"));
        var lines = [];
        var done = {};
        $$("input, select, textarea", form).forEach(function (el) {
          if (!el.name || done[el.name] || el.type === "hidden" || el.name === "website" || el.name === "consent" || el.name === "message") return;
          if (el.type === "file") { done[el.name] = true; lines.push("Resume: attached to this email"); return; }
          var wrap = el.closest(".field");
          var legend = wrap && $("legend", wrap);
          var label = legend || (wrap && $("label", wrap));
          var name = label ? label.textContent.replace(/\*|\((optional[^)]*)\)/g, "").trim() : el.name;
          var value;
          if (el.type === "radio" || (el.type === "checkbox" && legend)) {
            done[el.name] = true;
            value = $$('input[name="' + el.name + '"]', form).filter(function (r) { return r.checked; }).map(function (r) { return r.value; }).join(", ");
          } else if (el.type === "checkbox") {
            value = el.checked ? "Yes" : "No";
            if (!wrap || !$("label:not(.check)", wrap)) name = "Equity option";
          } else {
            value = el.tagName === "SELECT" && el.selectedIndex > 0 ? el.options[el.selectedIndex].text : el.value;
          }
          lines.push(name + ": " + (value || ""));
        });
        var body = encodeURIComponent(lines.join("\n") + "\n\n" + (data.message || ""));
        status.className = "form-status is-error";
        status.innerHTML = "";
        var p = document.createElement("p");
        p.appendChild(document.createTextNode("Sorry, the form couldn't be sent just now. Your details are still filled in — please "));
        var a = document.createElement("a");
        a.href = "mailto:" + to + "?subject=" + subject + "&body=" + body;
        a.textContent = "send them by email";
        p.appendChild(a);
        p.appendChild(document.createTextNode((file ? " (please attach your resume)" : "") + " or call " + (form.getAttribute("data-fallback-phone") || "us") + "."));
        status.appendChild(p);
        status.hidden = false;
        status.focus();
      }).then(function () {
        if (button) { button.removeAttribute("aria-busy"); button.innerHTML = original; }
      });
    });
  });

  /* ---------- Footer year ---------- */
  $$("[data-year]").forEach(function (el) { el.textContent = String(new Date().getFullYear()); });
})();
