/*
 * POST /api/contact — receives the estimate and careers forms and emails them.
 *
 * Environment variables (set in Vercel → Project → Settings → Environment Variables):
 *   RESEND_API_KEY      required  API key from https://resend.com (free tier is enough)
 *   CONTACT_TO_EMAIL    optional  inbox that receives requests (default: deijay@altivoratechnologies.org)
 *   CONTACT_FROM_EMAIL  optional  verified sender, e.g. "Altivora Technologies <hello@altivoratechnologies.org>"
 *   CONTACT_WEBHOOK_URL optional  also POST each request as JSON to a tracker (Google Sheets via Apps Script, Zapier, Make…)
 *
 * No dependencies: uses the fetch() built into Vercel's Node.js runtime.
 */

const TO_DEFAULT = "deijay@altivoratechnologies.org";
const FROM_DEFAULT = "Altivora Technologies <onboarding@resend.dev>";

const LIMITS = { name: 120, email: 200, company: 160, message: 5000, projectSize: 40, budget: 60, timeline: 60, calculator: 400, page: 120, role: 40, location: 120, link: 500, kind: 20 };
const SIZE_LABELS = { mvp: "Small MVP", mid: "Mid-size SaaS", enterprise: "Enterprise platform", "not-sure": "Not sure yet" };
const ROLE_LABELS = {
  fullstack: "Senior Full-Stack Engineer",
  ai: "AI Engineer (LLM applications)",
  design: "Product Designer (UX/UI)",
  pm: "Technical Project Manager",
  general: "General application",
};

function clean(value, max) {
  if (typeof value !== "string") return "";
  return value.replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/g, "").trim().slice(0, max);
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function isEmail(s) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(s) && s.length <= LIMITS.email;
}

async function sendEmail(apiKey, payload) {
  const res = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: { Authorization: `Bearer ${apiKey}`, "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`Resend ${res.status}: ${text.slice(0, 300)}`);
  }
  return res.json();
}

module.exports = async function handler(req, res) {
  res.setHeader("Cache-Control", "no-store");

  if (req.method !== "POST") {
    res.setHeader("Allow", "POST");
    return res.status(405).json({ error: "method_not_allowed" });
  }

  // Same-origin check (blocks other sites posting to this endpoint from a browser).
  const origin = req.headers.origin;
  const host = req.headers["x-forwarded-host"] || req.headers.host;
  if (origin && host) {
    try {
      if (new URL(origin).host !== host) return res.status(403).json({ error: "forbidden" });
    } catch (e) {
      return res.status(403).json({ error: "forbidden" });
    }
  }

  let body = req.body;
  if (typeof body === "string") {
    try { body = JSON.parse(body); } catch (e) { body = null; }
  }
  if (!body || typeof body !== "object") return res.status(400).json({ error: "invalid_body" });

  // Spam protection without puzzles: a hidden honeypot field and a minimum fill time.
  // Bots get a normal-looking success so they don't adapt.
  const startedAt = Number(body.startedAt);
  if (clean(body.website, 200) || (Number.isFinite(startedAt) && Date.now() - startedAt < 2500)) {
    return res.status(200).json({ ok: true });
  }

  const data = {
    name: clean(body.name, LIMITS.name),
    email: clean(body.email, LIMITS.email),
    company: clean(body.company, LIMITS.company),
    message: clean(body.message, LIMITS.message),
    projectSize: clean(body.projectSize, LIMITS.projectSize),
    budget: clean(body.budget, LIMITS.budget),
    timeline: clean(body.timeline, LIMITS.timeline),
    calculator: clean(body.calculator, LIMITS.calculator),
    page: clean(body.page, LIMITS.page),
    kind: clean(body.kind, LIMITS.kind) === "careers" ? "careers" : "estimate",
    role: clean(body.role, LIMITS.role),
    location: clean(body.location, LIMITS.location),
    link: clean(body.link, LIMITS.link),
    equityInterest: body.equityInterest === true,
    consent: body.consent === true,
  };

  const errors = {};
  if (!data.name) errors.name = "required";
  if (!isEmail(data.email)) errors.email = "invalid";
  if (!data.message) errors.message = "required";
  if (!data.consent) errors.consent = "required";
  const isCareers = data.kind === "careers";
  if (isCareers) {
    if (!ROLE_LABELS[data.role]) errors.role = "required";
    if (!/^https?:\/\/[^\s]+\.[^\s]+$/i.test(data.link)) errors.link = "invalid";
  }
  if (Object.keys(errors).length) return res.status(422).json({ error: "validation", fields: errors });

  const apiKey = process.env.RESEND_API_KEY;
  if (!apiKey) {
    console.error("RESEND_API_KEY is not set; form submission could not be emailed.");
    return res.status(503).json({ error: "not_configured" });
  }

  const to = process.env.CONTACT_TO_EMAIL || TO_DEFAULT;
  const from = process.env.CONTACT_FROM_EMAIL || FROM_DEFAULT;
  const sizeLabel = SIZE_LABELS[data.projectSize] || data.projectSize || "Not given";
  const submittedAt = new Date().toISOString();

  const roleLabel = ROLE_LABELS[data.role] || "";
  const rows = isCareers ? [
    ["Name", data.name],
    ["Email", data.email],
    ["Role", roleLabel],
    ["Location", data.location || "—"],
    ["Portfolio / LinkedIn", data.link],
    ["Submitted from", data.page || "—"],
    ["Submitted at (UTC)", submittedAt],
  ] : [
    ["Name", data.name],
    ["Email", data.email],
    ["Company", data.company || "—"],
    ["Project size", sizeLabel],
    ["Budget range", data.budget || "—"],
    ["Timeline", data.timeline || "—"],
    ["Equity option", data.equityInterest ? "Yes — route to startup review" : "No"],
    ["Calculator", data.calculator || "—"],
    ["Submitted from", data.page || "—"],
    ["Submitted at (UTC)", submittedAt],
  ];

  const messageLabel = isCareers ? "About their work" : "What they want to build";
  const html = `
    <div style="font-family:Arial,Helvetica,sans-serif;font-size:15px;color:#0b1628;line-height:1.5">
      <h2 style="margin:0 0 16px">${isCareers ? "New job application" : "New estimate request"}</h2>
      <table cellpadding="6" style="border-collapse:collapse">
        ${rows.map(([k, v]) => `<tr><td style="color:#5b6b82;vertical-align:top;padding-right:16px">${escapeHtml(k)}</td><td><strong>${escapeHtml(v)}</strong></td></tr>`).join("")}
      </table>
      <h3 style="margin:24px 0 8px">${messageLabel}</h3>
      <p style="white-space:pre-wrap;margin:0">${escapeHtml(data.message)}</p>
    </div>`;
  const text = rows.map(([k, v]) => `${k}: ${v}`).join("\n") + `\n\n${messageLabel}:\n${data.message}`;

  try {
    await sendEmail(apiKey, {
      from,
      to: [to],
      reply_to: data.email,
      subject: isCareers
        ? `Job application: ${data.name} — ${roleLabel}`
        : `Estimate request: ${data.name}${data.company ? ` (${data.company})` : ""} — ${sizeLabel}`,
      html,
      text,
    });
  } catch (err) {
    console.error("Failed to send notification email:", err.message);
    return res.status(502).json({ error: "send_failed" });
  }

  // Confirmation copy to the visitor (best effort; never blocks success).
  const what = isCareers
    ? (data.role === "general" ? "application" : `application for the ${roleLabel} role`)
    : "estimate request";
  const replyWithin = isCareers ? "5 business days" : "2 business days";
  const confirmText =
    `Hi ${data.name},\n\nThanks for contacting Altivora Technologies. We received your ${what} and will reply within ${replyWithin}.\n\n` +
    `Here is a copy of what you sent:\n\n${text}\n\n` +
    `If anything changes, just reply to this email.\n\nAltivora Technologies LLC\n418 Broadway, Ste N, Albany, NY 12207\n(315) 531-0570\n`;
  const confirmHtml = `
    <div style="font-family:Arial,Helvetica,sans-serif;font-size:15px;color:#0b1628;line-height:1.6;max-width:560px">
      <p>Hi ${escapeHtml(data.name)},</p>
      <p>Thanks for contacting Altivora Technologies. We received your ${escapeHtml(what)} and will reply within <strong>${replyWithin}</strong>.</p>
      <p style="margin-top:24px;color:#5b6b82">A copy of what you sent:</p>
      <table cellpadding="4" style="border-collapse:collapse;font-size:14px">
        ${rows.slice(0, isCareers ? 5 : 7).map(([k, v]) => `<tr><td style="color:#5b6b82;padding-right:16px">${escapeHtml(k)}</td><td>${escapeHtml(v)}</td></tr>`).join("")}
      </table>
      <p style="white-space:pre-wrap;font-size:14px;background:#f6f8fb;padding:12px;border-radius:8px">${escapeHtml(data.message)}</p>
      <p>If anything changes, just reply to this email.</p>
      <p style="color:#5b6b82;font-size:13px">Altivora Technologies LLC · 418 Broadway, Ste N, Albany, NY 12207 · (315) 531-0570</p>
    </div>`;

  const extras = [
    sendEmail(apiKey, {
      from,
      to: [data.email],
      reply_to: to,
      subject: isCareers ? "We received your application — Altivora Technologies" : "We received your estimate request — Altivora Technologies",
      html: confirmHtml,
      text: confirmText,
    }).catch((err) => console.error("Confirmation email failed:", err.message)),
  ];

  if (process.env.CONTACT_WEBHOOK_URL) {
    extras.push(
      fetch(process.env.CONTACT_WEBHOOK_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...data, projectSizeLabel: isCareers ? "" : sizeLabel, roleLabel, submittedAt }),
      }).catch((err) => console.error("Tracker webhook failed:", err.message))
    );
  }

  await Promise.all(extras);
  return res.status(200).json({ ok: true });
};
