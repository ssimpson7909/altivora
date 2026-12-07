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
 *
 * Job applications may include a résumé (PDF, DOC or DOCX, up to 3 MB) sent as base64 in the JSON body.
 * It is checked here and attached to the notification email; it is never stored on the server.
 */

const TO_DEFAULT = "deijay@altivoratechnologies.org";
const FROM_DEFAULT = "Altivora Technologies <onboarding@resend.dev>";

const LIMITS = { name: 120, email: 200, company: 160, message: 5000, projectSize: 40, budget: 60, timeline: 60, calculator: 400, page: 120, role: 40, location: 120, link: 500, kind: 20, hours: 40,
  firstName: 60, lastName: 60, phone: 30, startDate: 40, education: 80, expertise: 400, source: 60, yesNo: 3, resumeName: 160 };
const RESUME_MAX_BYTES = 3 * 1024 * 1024;
const RESUME_TYPES = {
  pdf: { mime: "application/pdf", magic: [0x25, 0x50, 0x44, 0x46] },                       // %PDF
  docx: { mime: "application/vnd.openxmlformats-officedocument.wordprocessingml.document", magic: [0x50, 0x4b, 0x03, 0x04] }, // ZIP
  doc: { mime: "application/msword", magic: [0xd0, 0xcf, 0x11, 0xe0] },                     // OLE2
};
const SIZE_LABELS = { mvp: "Small MVP", mid: "Mid-size SaaS", enterprise: "Enterprise platform", "not-sure": "Not sure yet" };
const ROLE_LABELS = { "ai-trainer": "AI Trainer" };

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

function yesNo(v) {
  return v === "Yes" || v === "No" ? v : "";
}

// Returns { attachment } for a valid résumé, { error } otherwise.
function checkResume(body) {
  const name = clean(body.resumeName, LIMITS.resumeName).replace(/[\\/:*?"<>|]/g, "_");
  const b64 = typeof body.resumeData === "string" ? body.resumeData.replace(/\s/g, "") : "";
  if (!name || !b64) return { error: "required" };
  const ext = (name.match(/\.([a-z0-9]+)$/i) || [])[1];
  const type = ext && RESUME_TYPES[ext.toLowerCase()];
  if (!type) return { error: "type" };
  if (b64.length > Math.ceil(RESUME_MAX_BYTES / 3) * 4 + 4 || !/^[A-Za-z0-9+/]+={0,2}$/.test(b64)) return { error: "size" };
  const buf = Buffer.from(b64, "base64");
  if (!buf.length || buf.length > RESUME_MAX_BYTES) return { error: "size" };
  if (!type.magic.every((byte, i) => buf[i] === byte)) return { error: "type" };
  return { attachment: { filename: name, content: b64, content_type: type.mime }, size: buf.length };
}

function formatBytes(n) {
  return n >= 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`;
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

  const fullName = [clean(body.firstName, LIMITS.firstName), clean(body.lastName, LIMITS.lastName)].filter(Boolean).join(" ");
  const data = {
    name: clean(body.name, LIMITS.name) || fullName,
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
    hours: clean(body.hours, LIMITS.hours),
    phone: clean(body.phone, LIMITS.phone),
    startDate: clean(body.startDate, LIMITS.startDate),
    education: clean(body.education, LIMITS.education),
    expertise: clean(body.expertise, LIMITS.expertise),
    workAuth: yesNo(clean(body.workAuth, LIMITS.yesNo)),
    adult: yesNo(clean(body.adult, LIMITS.yesNo)),
    source: clean(body.source, LIMITS.source),
    equityInterest: body.equityInterest === true,
    consent: body.consent === true,
  };

  const errors = {};
  if (!data.name) errors.name = "required";
  if (!isEmail(data.email)) errors.email = "invalid";
  const isCareers = data.kind === "careers";
  if (!data.message && !isCareers) errors.message = "required";
  if (!data.consent) errors.consent = "required";
  let resume = null;
  if (isCareers) {
    if (data.phone.replace(/\D/g, "").length < 10) errors.phone = "invalid";
    if (!data.startDate) errors.startDate = "required";
    if (!data.education) errors.education = "required";
    if (!data.workAuth) errors.workAuth = "required";
    if (!data.adult) errors.adult = "required";
    resume = checkResume(body);
    if (resume.error) errors.resume = resume.error;
    if (!ROLE_LABELS[data.role]) errors.role = "required";
    if (!data.hours) errors.hours = "required";
    if (!data.location) errors.location = "required";
    if (data.link && !/^https?:\/\/[^\s]+\.[^\s]+$/i.test(data.link)) errors.link = "invalid";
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
    ["Phone", data.phone],
    ["Role", roleLabel],
    ["Location", data.location],
    ["LinkedIn", data.link || "—"],
    ["Résumé", resume && resume.attachment ? `${resume.attachment.filename} (${formatBytes(resume.size)}, attached)` : "—"],
    ["Weekly availability", data.hours],
    ["Earliest start", data.startDate],
    ["Education", data.education],
    ["Areas of expertise", data.expertise || "—"],
    ["Authorized to work in the U.S.", data.workAuth],
    ["18 or older", data.adult],
    ["How they heard", data.source || "—"],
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

  const messageLabel = isCareers ? "Additional information" : "What they want to build";
  const messageText = data.message || "—";
  const html = `
    <div style="font-family:Arial,Helvetica,sans-serif;font-size:15px;color:#0b1628;line-height:1.5">
      <h2 style="margin:0 0 16px">${isCareers ? "New job application" : "New estimate request"}</h2>
      <table cellpadding="6" style="border-collapse:collapse">
        ${rows.map(([k, v]) => `<tr><td style="color:#5b6b82;vertical-align:top;padding-right:16px">${escapeHtml(k)}</td><td><strong>${escapeHtml(v)}</strong></td></tr>`).join("")}
      </table>
      <h3 style="margin:24px 0 8px">${messageLabel}</h3>
      <p style="white-space:pre-wrap;margin:0">${escapeHtml(messageText)}</p>
    </div>`;
  const text = rows.map(([k, v]) => `${k}: ${v}`).join("\n") + `\n\n${messageLabel}:\n${messageText}`;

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
      ...(resume && resume.attachment ? { attachments: [resume.attachment] } : {}),
    });
  } catch (err) {
    console.error("Failed to send notification email:", err.message);
    return res.status(502).json({ error: "send_failed" });
  }

  // Confirmation copy to the visitor (best effort; never blocks success).
  const what = isCareers ? `application for the ${roleLabel} role` : "estimate request";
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
        ${(isCareers ? rows.slice(0, -2) : rows.slice(0, 7)).map(([k, v]) => `<tr><td style="color:#5b6b82;padding-right:16px">${escapeHtml(k)}</td><td>${escapeHtml(v)}</td></tr>`).join("")}
      </table>
      <p style="white-space:pre-wrap;font-size:14px;background:#f6f8fb;padding:12px;border-radius:8px">${escapeHtml(messageText)}</p>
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
        body: JSON.stringify({ ...data, projectSizeLabel: isCareers ? "" : sizeLabel, roleLabel, resumeFile: resume && resume.attachment ? resume.attachment.filename : "", submittedAt }),
      }).catch((err) => console.error("Tracker webhook failed:", err.message))
    );
  }

  await Promise.all(extras);
  return res.status(200).json({ ok: true });
};
