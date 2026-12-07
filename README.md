# Altivora Technologies — website

Static site with one serverless function, built to deploy on Vercel with no build step.

```
altibora/
├── public/              ← the website Vercel serves (generated HTML + assets)
│   └── assets/js/settings.js   ← ALL rates and hours (calculator + page text)
├── api/contact.js       ← Vercel function: emails estimate requests (no npm packages)
├── src/pages/*.html     ← page content (edit these)
├── src/services.py      ← the 6 service pages + the 8 savings conditions
├── build.py             ← turns src/ into public/ (Python 3, no packages)
├── tools/serve.py       ← local preview server (clean URLs + mock form API)
└── vercel.json          ← output folder, clean URLs, security & cache headers
```

## Preview locally

```
python build.py
python tools/serve.py        # open http://localhost:8080
```

The local form endpoint is a mock: submissions are printed in the terminal.

## Deploy to Vercel

**Option A: GitHub (recommended, auto-deploys on every change)**
1. Create a new GitHub repository and upload the contents of this `altibora` folder.
2. In Vercel, click **Add New → Project** and import the repository.
3. Framework preset: **Other**. Leave the build and install commands empty. `vercel.json` already sets the output directory to `public`.
4. Click **Deploy**.

**Option B: Vercel CLI** (requires Node.js): run `npx vercel` in this folder, then `npx vercel --prod`.

### After the first deploy

1. **Form email:** create a free account at https://resend.com, verify the domain `altivoratechnologies.org` (add the DNS records Resend shows), and create an API key.
   In Vercel → Project → Settings → Environment Variables, add:
   | Name | Value |
   |---|---|
   | `RESEND_API_KEY` | your Resend API key |
   | `CONTACT_FROM_EMAIL` | `Altivora Technologies <hello@altivoratechnologies.org>` (any address on the verified domain) |
   | `CONTACT_TO_EMAIL` | *(optional)* defaults to `deijay@altivoratechnologies.org` |
   | `CONTACT_WEBHOOK_URL` | *(optional)* a Google Sheets Apps Script, Zapier or Make webhook to log every request in a tracker |

   Then redeploy. Until the key is set, the form shows visitors a pre-filled "send by email" link instead, so no request is lost.
2. **Analytics:** Vercel → Project → Analytics → Enable Web Analytics. It loads only for visitors who click **Accept** in the cookie banner. The choice is remembered for about 6 months, and "Cookie settings" in the footer reopens the banner. The site sends events for calculator use, "Get my exact estimate" clicks and form submissions.
3. **Domain:** Vercel → Project → Settings → Domains → add `altivoratechnologies.org` (and `www`, set to redirect to the apex). The canonical URLs, sitemap and social previews already use `https://altivoratechnologies.org`. If you use a different domain, change `SITE["url"]` in `build.py` and rebuild.
4. Submit `https://altivoratechnologies.org/sitemap.xml` in Google Search Console.

## Cookie consent

- The banner appears on a visitor's first visit, with **Accept** and **Dismiss** buttons of equal size.
- **Accept** loads Vercel Web Analytics. **Dismiss** keeps essential storage only, and no analytics script is loaded.
- The choice is stored in `localStorage` under `altivora-consent` and asked again after about 6 months.
- Text: `footer_html()` in `build.py`. Behaviour: the "Cookie consent" section of `public/assets/js/site.js`. Policy: `src/pages/privacy.html` (the `#cookies` section).
- If you add other tools that use cookies (ads, chat widgets, embedded videos), load them only after Accept, in the same place as `loadAnalytics()`, and list them in the Privacy Policy.

## Editing

- **Rates or hours:** edit `public/assets/js/settings.js`, then run `python build.py`.
- **Page text:** edit `src/pages/*.html` or `src/services.py`, then run `python build.py`.
- **Company facts** (email, phone, address, founder): `SITE` at the top of `build.py`.
- **Founder photo:** save a square photo as `public/assets/img/founder.jpg` and replace the `DR` initials avatar in `src/pages/index.html` and `src/pages/about.html` with `<img src="/assets/img/founder.jpg" alt="Deijay Russell" width="112" height="112">` inside the `avatar` span.
- Commit or upload the regenerated `public/` folder. Vercel serves it as-is.
