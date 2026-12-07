/*
 * ALTIVORA SITE SETTINGS — the single source of truth for every rate and hour
 * figure on the website (calculator, fine print, rate card, worked examples).
 *
 * Edit the values below, then run `python build.py` so the pre-rendered page
 * text matches. Keep this valid JSON between the first "{" and the last "}"
 * (double quotes, no trailing commas, no comments inside the braces).
 */
window.ALTIVORA_SETTINGS = {
  "agencyRate": 150,
  "altivoraRate": 120,
  "hourFactor": 0.8,
  "rateBasisDate": "December 2026",
  "fullTimeHireCost": 190000,
  "minHours": 40,
  "maxHours": 20000,
  "minQuoteRate": 40,
  "maxQuoteRate": 400,
  "defaultSize": "mid",
  "sizes": {
    "mvp": { "label": "Small MVP", "hours": 400 },
    "mid": { "label": "Mid-size SaaS", "hours": 1000 },
    "enterprise": { "label": "Enterprise platform", "hours": 3000 }
  },
  "rateCard": [
    { "role": "Lead engineer", "altivora": 140, "typical": 175 },
    { "role": "Software engineer", "altivora": 120, "typical": 150 },
    { "role": "Product designer", "altivora": 110, "typical": 135 },
    { "role": "Project manager", "altivora": 95, "typical": 120 }
  ]
};
