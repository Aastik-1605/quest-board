# Changes in this version

1. **Auth removed, replaced with a simple lock**
   - No more username/password accounts. The app is single-player and local.
   - First run asks you to set a PIN or password (4+ characters).
   - After that, opening the app asks you to enter that PIN to unlock.
   - New endpoints: `POST /api/setup-pin`, `POST /api/unlock`, `POST /api/lock`.
   - Old endpoints removed: `/api/setup`, `/api/login`, `/api/logout`.

2. **Logout button → Lock button**
   - The top-right icon button now locks the app (padlock icon) instead of
     logging out. Click it any time you step away; you'll need your PIN to
     get back in.

3. **Rewards get small images**
   - Every reward card now shows a small icon matched to its category
     (e.g. 🎨 Creative, 🍔 Food, 🎮 Gaming, 🎁 Mystery, 👑 Premium, etc.)
     next to the title, without changing the overall card layout.

4. **Recent Loot clears automatically**
   - The backend now deletes any purchase record from a previous day the
     next time the app loads state, so "Recent Loot" always reflects only
     today's claims.

5. **New Rule Book page**
   - A third sidebar tab, "Rule Book," lists the fair-play rules for the
     game (complete quests honestly, don't backdate tasks, rate difficulty
     honestly, etc.) so you have a clear reference to keep yourself honest.

No other UI structure, layout, or styling was changed — the new pieces
(lock screen, lock icon, reward images, Rule Book) reuse the existing
design system (colors, cards, spacing) already in `styles.css`.

## Deploying to Render (free, simple, single-user)

Since this is just for you, we're keeping it as simple as possible: plain
Render free web service, no extra moving parts. The one tradeoff is that
Render's free tier has an ephemeral filesystem, so `questboard.db` resets
whenever the service restarts, redeploys, or spins down after 15 minutes
of no traffic. That's an accepted tradeoff for zero setup.

### Step 1 — Push the code to GitHub

1. Go to [github.com/new](https://github.com/new) and create a new repo
   (private is fine, e.g. `quest-board`).
2. On your machine, inside the `QuestBoard` folder:
   ```
   git init
   git add .
   git commit -m "Quest Board"
   git branch -M main
   git remote add origin https://github.com/<your-username>/quest-board.git
   git push -u origin main
   ```
   (Replace `<your-username>` and the repo name with your own. If `git`
   isn't installed, get it from [git-scm.com](https://git-scm.com/downloads)
   first, or just drag-and-drop the files into the repo via GitHub's web
   UI under **Add file → Upload files**.)

### Step 2 — Create the Render service

1. Go to [render.com](https://render.com) and sign up / log in (free, no
   card required for this).
2. Click **New → Blueprint**.
3. Click **Connect account** to link GitHub if you haven't already, then
   select the `quest-board` repo you just pushed.
4. Render reads `render.yaml` automatically and shows a `quest-board`
   service on the **Free** plan. Click **Apply** / **Create**.
5. Render builds and deploys — this takes a minute or two the first time.
   Watch the **Logs** tab; you're looking for `Quest Board running at
   http://127.0.0.1:<port>/`.

### Step 3 — Use it

1. Once deployed, Render shows you a URL like
   `https://quest-board-xxxx.onrender.com`. Open it.
2. First visit asks you to set your PIN — that's expected, fresh database.
3. Bookmark it / install it to your phone's home screen (see the PWA
   section below).

### What to expect on the free tier

- The service spins down after 15 minutes with no traffic. The next visit
  takes about a minute to "wake up" — that's just a cold start, you'll see
  Render's loading page while it happens.
- Every time it spins down (or you push a new deploy), the SQLite database
  resets, so your quests/XP/PIN go back to a blank slate. You'll need to
  set your PIN again after that happens.
- If later on you decide you'd rather have your progress stick around
  permanently, there are two ways to add that without touching your app
  code: (1) a **free** approach using Litestream + Cloudflare R2 to
  continuously back up and restore the SQLite file, or (2) paying Render
  $7/month for a "Starter" instance with a persistent Disk. Just ask and
  I'll set either one up.

## Installing on your phone (PWA)

## Installing on your phone (PWA)

Once deployed, open the Render URL on your phone's browser:
- **Android (Chrome)**: tap the menu (⋮) → **Add to Home screen** /
  **Install app**. You'll get a real home-screen icon that opens in its own
  window, no browser bar.
- **iPhone (Safari)**: tap the Share icon → **Add to Home Screen**.

This works because the app now ships a `manifest.json`, a service worker
(`sw.js`), and icons (`/icons`), so the browser recognizes it as an
installable app. The API (your quests, tasks, rewards, PIN) is never
cached — only the static app shell is, so offline installs still show the
current UI even without a signal, though you'll need connectivity to
actually load/save data.

## Running it

```
pip install -r requirements.txt   # no-op, stdlib only
python3 server.py
```

Then open http://127.0.0.1:8766/ in your browser. On first run you'll be
asked to set a PIN/password; after that you'll unlock with it each time.
