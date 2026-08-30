# Shipping Eridian to Google Play

Everything between the code in this repo and a live listing. Work top to
bottom; each section assumes the ones above it are done.

---

## 1. What you need before starting

| Thing | Cost | Where |
|---|---|---|
| Google Play developer account | $25 once | [play.google.com/console](https://play.google.com/console) |
| Expo account (for EAS builds) | Free tier works to start | [expo.dev](https://expo.dev) |
| Railway service for the API | ~$5/mo to start | Existing Railway account |
| Postgres for the API | Included in Railway plan | Railway plugin |

New Play developer accounts opened as an **individual** must run a closed test
with **12 testers for 14 consecutive days** before they can apply for
production access. Organisation accounts are exempt. This is the single
longest pole in the launch — start the closed test early, and recruit the 12
testers before you need them.

---

## 2. Deploy the API

The app is useless without it, and the app's build config bakes in the API URL,
so this comes first.

1. Railway → **New Project** → **Deploy from GitHub repo** → this repo.
2. **Settings → Service → Root Directory**: `api`
3. **New → Database → Postgres** in the same project. Railway injects
   `DATABASE_URL` automatically.
4. **Variables**:

   | Variable | Value |
   |---|---|
   | `ENV` | `production` |
   | `JWT_SECRET` | `python3 -c "import os; print(os.urandom(32).hex())"` |
   | `OPENROUTER_API_KEY` | Same key the Discord bots use |
   | `MODEL` | `x-ai/grok-4.20` |
   | `ANDROID_PACKAGE_NAME` | `com.eridianhouse.app` |
   | `GOOGLE_PLAY_SERVICE_ACCOUNT_JSON` | Filled in at step 4 below |
   | `MEDIA_BASE_URL` | Your CDN base, once you have one |

5. Deploy, then confirm: `curl https://<your-service>.up.railway.app/health`

   Expect `{"status":"ok", "chat_configured":true, ...}`. If
   `chat_configured` is false, the OpenRouter key did not land.

6. Put the deployed URL into `mobile/eas.json` under the `production` profile's
   `EXPO_PUBLIC_API_URL`.

> The API seeds a demo catalog on first boot. Replace it with real episodes by
> editing rows, not code — `api/seed.py` only runs when the series table is
> empty.

---

## 3. Create the app in Play Console

1. **Create app** — name `Eridian`, language, **App**, **Free** (purchases are
   in-app, the download is free; this cannot be changed later).
2. **Set up your app** checklist — work through every section. The ones that
   matter for this app:

### Content rating

Answer the questionnaire honestly. Given suggestive themes and AI-generated
romantic dialogue, expect **Mature 17+** (ESRB) / **PEGI 16–18**. Under-declaring
here is the most common cause of a removal *after* a successful launch.

### Data safety

The app is deliberately thin on data collection. Declare:

| Question | Answer |
|---|---|
| Does your app collect or share user data? | Yes |
| Data types collected | **App activity** → other user-generated content (chat messages); **Purchases** (via Play) |
| Personal info (name, email, phone) | **None** |
| Location, contacts, photos, files | **None** |
| Device or other IDs | **None** — the app generates its own random UUID, not an ad ID or hardware ID |
| Is data encrypted in transit? | Yes |
| Can users request deletion? | **Yes** — in-app, You tab → Delete account |
| Is data used for tracking or advertising? | No |

If you later add a rewarded-ad SDK, this table changes — most ad SDKs collect
the advertising ID, and you must re-declare before shipping that build.

### AI-generated content declaration

Play's Generative AI policy applies to this app. You must declare it, and you
must have all three of:

1. **In-app reporting** for offensive AI output — implemented; long-press any
   message, or the Report control on an episode.
2. **Safeguards against prohibited content** — implemented in
   `api/personas.py` (`APP_CONDUCT`) and `api/chat.py` (message screening).
3. **A documented policy** — `mobile/app/legal/[doc].tsx` → "How AI is used here".

Reports land in the `report` table. **Actually read them.** Play has removed
apps for having a report button that went nowhere.

### App access

Reviewers must be able to reach everything. The app has no login, so tick
"All functionality is available without special access", but add a note:

> No account is required. Tap "I am 18 or older" on launch. Coin purchases use
> Google Play Billing; test accounts receive 60 starting coins, which is enough
> to unlock several episodes without a purchase.

### Privacy policy

Play needs a **publicly reachable URL**, not just the in-app copy. Host the
text from `docs/privacy-policy.md` at `https://eridianhouse.com/app/privacy`
and paste that URL into the console. The in-app screens link to the same
addresses — update them together if the URLs change.

---

## 4. Wire up billing

### Create the in-app products

**Monetise → Products → In-app products → Create product.** The IDs must match
`api/billing.py` exactly, or verification rejects the purchase:

| Product ID | Coins | Suggested price |
|---|---|---|
| `coins_100` | 100 | $0.99 |
| `coins_300` | 330 | $2.99 |
| `coins_700` | 805 | $5.99 |
| `coins_1500` | 1800 | $11.99 |
| `coins_4000` | 5000 | $29.99 |

Set each to **Active**. Coin amounts come from the server, never the client —
the price is the only thing Play owns.

### Create the service account (so the server can verify purchases)

1. Play Console → **Setup → API access** → link a Google Cloud project.
2. In Google Cloud, create a **service account**, then create a **JSON key**.
3. Back in Play Console → **Users and permissions** → invite the service
   account email → grant **View financial data** and **Manage orders and
   subscriptions** for this app.
4. Paste the whole JSON file as the `GOOGLE_PLAY_SERVICE_ACCOUNT_JSON` variable
   on Railway, and redeploy.
5. Verify: `/health` should now report `"billing_configured": true`.

Permissions can take a few hours to propagate. Until then, verification returns
503 and the store shows "we could not confirm that purchase" — which is the
correct behaviour, not a bug.

---

## 5. Build and upload

```bash
cd mobile
npm install
npx eas login
npx eas build:configure     # writes the real projectId into app.json
npm run build:production    # produces a signed .aab
```

EAS generates and holds the upload keystore. **Back it up:**
`npx eas credentials` → Android → download. Losing it without Play App Signing
enrolment means you can never update the app again.

First upload: **Testing → Internal testing → Create release** → upload the
`.aab`. Internal testing reaches your own devices in minutes and is where you
verify the purchase flow end to end.

### Test purchases without spending money

**Setup → License testing** → add your Google account. Licensed testers see
real purchase dialogs, get charged nothing, and their tokens verify normally
against the Android Publisher API — so this exercises the true code path, not
a mock.

---

## 6. Release path

```
Internal testing  →  Closed testing (the 12×14 requirement)  →  Open testing  →  Production
```

Do not skip to production even if the console lets you. Each track surfaces
crashes on device models you do not own.

---

## 7. Before you hit publish

- [ ] `/health` returns ok, with both `chat_configured` and `billing_configured` true
- [ ] Purchase completes and coins appear (licensed test account)
- [ ] Force-quit mid-purchase, reopen → coins still arrive (replay path)
- [ ] Episode unlock deducts the right number of coins
- [ ] Chat replies arrive; free-message allowance decrements; coins charge after it
- [ ] Report flow submits and a row appears in the `report` table
- [ ] Delete account works and the app returns to the age gate
- [ ] Privacy policy URL loads publicly
- [ ] Store listing: 2 screenshots minimum (up to 8), 512×512 icon, 1024×500 feature graphic
- [ ] `mobile/assets/*` replaced with real artwork — the scaffold placeholders are still in there
- [ ] Content rating completed and returns 17+/Mature
- [ ] Data safety form matches the table in section 3

---

## Common rejection reasons for this category

| Reason | Avoid it by |
|---|---|
| Sexually explicit AI output | `APP_CONDUCT` in `api/personas.py` — do not loosen it for the app build |
| Missing AI content reporting | Already implemented; keep it reachable from every message |
| Content rating too low | Declare 17+/Mature, not Teen |
| Data safety mismatch | Re-check the form after adding any SDK |
| Payments outside Play Billing | Never add Stripe for coins; digital goods must use Play |
| Broken privacy policy link | Host it before submitting, not after |
