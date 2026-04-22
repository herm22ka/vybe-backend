# Vybe Frontend Revamp Spec

A brief for whoever picks up the frontend repo. Goal: a **bright, inviting,
share-worthy** music discovery app that makes the "draw your vibe" experience
feel playful — and sells itself on first load.

---

## 1. Brand direction

**One-line positioning:** *Music that matches the shape of your feelings.*

**Mood words:** warm, luminous, playful, hand-drawn, confident.
**Avoid:** cold tech grays, dense dashboards, corporate typography.

**Why this direction sells:**
- The draw-an-arc interaction is the hook — everything else must make it feel
  irresistible to try.
- Bright + emotional = social-share gold (screenshots and TikToks of "my
  Tuesday arc" are free marketing).
- Approachable beats clinical. We are competing with Spotify's algorithm, not
  a Bloomberg terminal.

---

## 2. Color palette

Primary surfaces are near-white with warm, hand-picked gradients used
generously as accents. Each arc shape already ships with its own gradient
(see `/api/arc/presets` response); reuse those colors for hero visuals rather
than inventing new ones.

```
Background          #FFF9F2   Warm off-white
Surface             #FFFFFF   Cards, modals
Ink (primary text)  #1B1C3A   Near-black with a violet lean
Muted text          #6C6F93
Accent              #FF6B6B   CTA primary (coral)
Accent hover        #FF4F66
Success             #4ADE80
Error               #F43F5E
```

**Shape gradients** (from `app/data/arc_presets.py` — do NOT duplicate these
values in the frontend, consume from the API):

| Shape       | Start     | End       | Emoji |
| ----------- | --------- | --------- | ----- |
| Ascent      | `#1a3a5c` | `#ff9b42` | 🌅    |
| Descent     | `#7a1fa2` | `#1a1a2e` | 🌧️    |
| Catharsis   | `#c51f5d` | `#ffd166` | ⚡     |
| Meditation  | `#7fb069` | `#2a9d8f` | 🧘    |
| Journey     | `#2b9eb3` | `#ee964b` | 🧭    |

**Usage:** background-gradient on hero / preset cards, ink on text, accent on
CTAs and the draw-tool active state.

---

## 3. Typography

- **Display** — "Fraunces" (Google Fonts) — warm, humanist serif. Large,
  confident headlines. Weights 500 / 700.
- **UI** — "Inter" — all body, buttons, form text. Weights 400 / 500 / 600.
- **Handwritten accent** — "Caveat" — only for "Your arc" labels above a
  user-drawn arc. Sparingly. Makes the app feel personal.

Scale (8-pt grid):

```
72 / 56 / 40 / 28 / 20 / 16 / 14 / 12
```

---

## 4. Key screens

### 4.1 Landing ("Draw how you feel")

- Full-bleed hero: an idle animation of a line drawing itself, rising and
  falling.
- Headline: *"Music that matches the shape of your feelings."*
- Subhead: *"Draw an arc. We'll find tracks that follow its energy."*
- Single CTA: `[ Start drawing → ]`
- Below the fold: a 4-card preset grid (Sunrise, Heartbreak, Storm, Journey)
  using real gradients from `/api/arc/presets`.

### 4.2 Draw canvas

- Center: SVG canvas, full width, ~320px tall on desktop.
- A thick, glowing line that follows the cursor/finger. Color interpolates
  between `color_start` and `color_end` along the arc in real time.
- Above the canvas, a live label: *"Feels like: Ascent 🌅"* — updates as the
  user draws. Pull from `/api/arc/search` response (`arc_label`, `emoji`).
- Below: a primary button `Find my tracks →` and a secondary `Try a preset`.
- Empty state / instruction: *"Drag up for intensity. Left is the start of
  the song; right is the end."*

### 4.3 Results

- Header band uses the returned gradient (`color_start` → `color_end`), with
  large `{emoji} {arc_label}` and the one-line `vibe`.
- A sticky "Save this arc" button → opens a one-field modal (name your arc).
- Track list: album art (80px), title, artist, a `match_score` dot (color
  intensity scales with score), and Spotify / preview buttons.
- Empty/error states:
  - No preview URL → show "Open in Spotify" instead of the play button.
  - 502 from Spotify → friendly card with a single "Try again" CTA.

### 4.4 Your vibes (returning users)

- Pulls from `GET /api/saved-arcs?user_id={id}` and `GET /api/history?user_id={id}`.
- Mini-arc thumbnails rendered from stored `arc_points` (no extra API calls
  needed — the points are on the response).
- Tap a card to re-run the search in one click.

### 4.5 Share card

- Auto-generated, 1080×1080 PNG for social: the arc, the label, the emoji,
  and the top 3 track names over the gradient. Uses `@vercel/og` or
  `html-to-image`.
- A "Share your arc" button on the results page. Every share is free
  marketing.

---

## 5. Component inventory

These are the minimum reusable pieces. Name them, build them once.

| Component         | Purpose                                              | Props (key)                              |
| ----------------- | ---------------------------------------------------- | ---------------------------------------- |
| `ArcCanvas`       | Draw / display an arc, emit `arc_points`             | `value`, `onChange`, `readOnly`          |
| `ArcThumbnail`    | Compact static arc (for saved/history cards)         | `points`, `colorStart`, `colorEnd`       |
| `PresetCard`      | Gradient tile with emoji + name                      | `preset` (from `/api/arc/presets`)       |
| `TrackRow`        | Album art + title + artist + match dot + play button | `track` (TrackResult)                    |
| `VibeHeader`      | Gradient band with emoji + label + vibe              | `arcLabel`, `emoji`, `colors`, `vibe`    |
| `ActionButton`    | Primary / secondary coral CTA                        | `variant`, `onClick`, `icon`             |
| `SaveArcModal`    | Single-field "name your arc" modal                   | `onSave`, `arc_points`                   |
| `ShareCard`       | Social-sized PNG generator                           | `arc`, `tracks`                          |

---

## 6. Copy tone

- Second person. Direct. *"Your arc"*, *"Draw how you feel."*
- Sensory verbs: *drift, rise, plunge, linger.*
- Short. Everything over 8 words, cut.
- Never apologize to the user for an empty result; suggest a preset instead.

**Sample microcopy:**

- Empty results: *"No match on this one. Try a preset — Sunrise is a nice
  place to land."*
- Saved: *"Your arc is safe. We'll keep it for next time."*
- Error: *"Something went sideways. Let's try that again."*
- CTA primary: *"Find my tracks →"*
- CTA secondary: *"Try a preset"*

---

## 7. Onboarding flow

Three screens, dismissible, shown once.

1. **"Every song has a shape."** — animated arc drawing itself over album art.
2. **"Draw yours."** — interactive mini-canvas; user draws any line to advance.
3. **"We'll find matches."** — preview of a results card sliding up.

End state drops the user straight onto the draw canvas with a prefilled
`Sunrise` preset and a pulsing *Find my tracks* button. They're one tap away
from success.

---

## 8. Revenue hooks (build for monetization from day one)

| Hook                        | Where                                        | Tier gate               |
| --------------------------- | -------------------------------------------- | ----------------------- |
| **Save > 3 arcs**           | Save modal                                   | Free: 3, Pro: unlimited |
| **Export to Spotify playlist** | Results → "Make this a playlist"          | Pro                     |
| **Text-to-arc (Claude)**    | Search by description                        | Pro                     |
| **Shareable OG cards**      | Results page → "Share"                       | Free (viral loop)       |
| **Daily vibe digest email** | Settings → email digest                      | Pro                     |

The share card stays free forever — it's the acquisition engine. Everything
that creates *output the user keeps* is the paywall.

---

## 9. Backend API contract (what the frontend should consume)

All endpoints are under `/api`. Responses are JSON.

| Method | Path                           | Purpose                          | Status |
| ------ | ------------------------------ | -------------------------------- | ------ |
| POST   | `/arc/search`                  | Draw-an-arc search               | Ready  |
| POST   | `/arc/search/mood`             | Start-mood → end-mood search     | Ready  |
| POST   | `/arc/search/text`             | Freeform text search             | Ready  |
| GET    | `/arc/presets`                 | Curated preset catalog           | Ready  |
| GET    | `/arc/presets/{slug}`          | Single preset                    | Ready  |
| POST   | `/saved-arcs`                  | Save an arc                      | Ready  |
| GET    | `/saved-arcs?user_id=...`      | List user's arcs                 | Ready  |
| GET    | `/saved-arcs/{id}`             | Fetch one                        | Ready  |
| DELETE | `/saved-arcs/{id}`             | Delete                           | Ready  |
| GET    | `/history?user_id=...`         | Recent searches                  | Ready  |
| GET    | `/spotify/auth/url`            | Start OAuth (PKCE)               | Ready  |
| GET    | `/spotify/auth/callback`       | OAuth callback                   | Ready  |
| POST   | `/spotify/playlist`            | Create playlist + add tracks     | Ready  |

**Key response shape (search):**

```json
{
  "arc_label": "Ascent",
  "arc_description": "A steady climb from quiet to radiant.",
  "emoji": "🌅",
  "color_start": "#1a3a5c",
  "color_end": "#ff9b42",
  "vibe": "A steady climb from quiet to radiant.",
  "target_energy": 0.51,
  "target_valence": 0.82,
  "results": [
    {
      "spotify_id": "...",
      "title": "...",
      "artist": "...",
      "album": "...",
      "album_art_url": "...",
      "preview_url": "...",
      "spotify_url": "...",
      "match_score": 0.94
    }
  ]
}
```

Every field the UI needs (gradient, emoji, label, vibe) is on the response.
No frontend-side theming tables needed.

---

## 10. Build order (2-week sprint suggestion)

**Week 1 — Core experience**
1. Design tokens (colors, typography, spacing) in Tailwind or CSS variables.
2. `ArcCanvas` + live label — this is the product.
3. Landing page + preset grid.
4. Results page + `VibeHeader` + `TrackRow`.

**Week 2 — Stickiness + growth**
5. Save / history (requires a lightweight user id — localStorage UUID is fine
   for v1).
6. Onboarding carousel.
7. Share card generator.
8. Spotify playlist export (Pro gate).
9. Analytics (Plausible or PostHog) — track arc draws, saves, shares.

---

## 11. What the frontend should *not* do

- Do not re-derive arc labels, colors, or emoji on the client — consume them
  from the API. If the thresholds change, only the backend changes.
- Do not store arc data in localStorage beyond a `user_id` — the backend is
  the source of truth.
- Do not call Spotify directly. Everything routes through this backend.
