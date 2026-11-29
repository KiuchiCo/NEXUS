# NEXUS on your iPhone

Your phone and your Mac use **the same NEXUS**: the same database, memory, agents and graph, running on the Mac.
The phone is a second screen onto it, not a copy. Nothing is hosted in the cloud.

## How it works

```
iPhone (Safari / Home Screen app) ──HTTPS over Tailscale (WireGuard, private)──► Mac: tailscale serve :443
                                                                                    └─► NEXUS on 127.0.0.1:8000
```

- **Tailscale** links your own devices into a private, encrypted network (a "tailnet"). Only devices signed in to your
  Tailscale account can reach NEXUS. It works at home, on other Wi-Fi and on mobile data, with no router changes.
- `tailscale serve` gives NEXUS a real HTTPS address, `https://<your-mac>.<your-tailnet>.ts.net`, and forwards it to
  NEXUS, which itself still listens only on `127.0.0.1`. The database (port 5433) is never reachable from outside.
- NEXUS's own sign-in still applies on top. Being on the tailnet is not enough to see anything.
- **Not used, on purpose:** `tailscale funnel` (that would publish NEXUS to the whole internet), opening NEXUS on your
  Wi-Fi address (plain HTTP on a shared network), and public hosting (your data would leave the Mac).

The Mac must be on and awake (with NEXUS running) for the phone to reach it.

## One-time setup

1. **Mac:** install Tailscale from https://tailscale.com/download/mac or the Mac App Store, open it from the menu bar
   and sign in (a free personal account is enough).
2. **Tailscale admin console** (https://login.tailscale.com/admin/dns): make sure **MagicDNS** and **HTTPS
   Certificates** are on. The first time you run step 3, Tailscale may print a link to enable HTTPS instead.
3. **Mac, in Terminal:**
   ```bash
   ~/NEXUS/scripts/nexus-remote.sh
   ```
   It prints your NEXUS address. This setting survives restarts. `nexus-remote.sh off` turns it off,
   `nexus-remote.sh status` shows it.
4. **iPhone:** install **Tailscale** from the App Store, sign in with the **same** account, and allow the VPN profile.
5. **iPhone:** open the printed address in **Safari** and sign in to NEXUS.

To keep the Mac reachable while it's idle: System Settings → Energy (or Battery → Options) → turn on "Prevent automatic
sleeping when the display is off" (on a laptop, this applies while it's plugged in).

## Install it on your Home Screen

1. In Safari, on your NEXUS address, tap **Share** (the square with the arrow).
2. Choose **Add to Home Screen**, keep the name "NEXUS", tap **Add**.
3. Open NEXUS from the Home Screen icon. It runs full-screen, without Safari's address bar.

## Notifications

1. Open NEXUS **from the Home Screen icon** (iOS only allows push for installed web apps, iOS 16.4 or later).
2. More → Settings → Notifications → **Turn on for this device**, and allow notifications.
3. Tap **Send a test**.

What gets sent is decided by the "Notify me when" switches on the same page (approvals, failures, deadlines, reviews,
workflow and integration problems, optionally every completed agent run). Tapping a notification opens the related
task, memory, decision or project. Messages are encrypted to your device (Web Push); Apple's push service only
relays them. Titles and short summaries are included, never whole documents or conversations. Remove a device from
the list on that page to stop it.

## Using it on the phone

- **Tab bar:** Home, Intelligence, Tasks, Memory, and **More** (Projects, Documents, Decisions, Knowledge graph,
  Agents, Automations, Activity, Connections, Settings).
- **Intelligence:** your sessions (searchable), the Action Centre, briefings, Resume work and the planner. A
  conversation uses the whole screen; "← Back" returns. Unsent text is kept if you leave or lose connection.
  Answers can be copied; a failed answer has **Retry**; a running one has **Stop**.
- **Knowledge graph:** pinch to zoom, drag to pan, tap a node for its details and relationships, double-tap to
  expand its neighbourhood. Use search to jump to a node.
- Everything else (projects, tasks, documents, decisions, agents, automations, settings) is the same app, laid out for
  the screen.

## Same data on both devices

- Changes made anywhere are pushed to every open NEXUS screen within a second or two over a live connection.
- When the phone comes back from the background or regains signal, it reconnects at once and reloads what changed.
- **Edit conflicts:** if a task, memory, project or decision was changed on the other device after you opened it, saving
  is refused with "This was changed elsewhere…". Reload and make the edit again; nothing is silently overwritten.
- Agents and automations run on the Mac only. Opening NEXUS on the phone never starts anything by itself.

## Offline

The app's own files are cached so it opens without a connection and says so: "No internet connection…" or
"Reconnecting to NEXUS…". What's on screen is the last loaded data; changes can't be saved until the connection is
back. Your memories, chats and documents are **never** stored in the phone's cache (the service worker skips `/api`).

## Security summary

- Reachable only from your tailnet, over HTTPS; the database and API are bound to the Mac's loopback interface.
- NEXUS sign-in on top, with sign-in rate limits. Every sign-in and failed attempt is recorded under Activity with the
  device it came from.
- **Lost phone:** Settings → Security & access → **Sign out of every other device** (or change your password). In the
  Tailscale admin console you can also remove the phone from your tailnet.
- Sessions last 7 days. Signing out also clears unsent chat drafts on that device.
- The push signing key is generated on the Mac, stored encrypted, and never returned by the API.

## Troubleshooting

| Problem | What to check |
|---|---|
| Phone can't open the address | Tailscale is on (VPN icon) on the phone and connected on the Mac; the Mac is awake; `nexus-remote.sh status` shows the serve rule. |
| "This site can't provide a secure connection" | HTTPS certificates aren't enabled for your tailnet (setup step 2), or the first certificate is still being issued: wait a minute. |
| Address works but NEXUS shows "Reconnecting" | NEXUS isn't running on the Mac: `curl http://127.0.0.1:8000/api/health`. Start it with `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.nexus.app.plist`. |
| Signed out on the phone | Sessions end after 7 days, after a password change, or after "Sign out of every other device". Sign in again. |
| No "Add to Home Screen" | Use Safari (not an in-app browser), on the https address. |
| Notifications button says the browser can't receive them | Open NEXUS from the Home Screen icon, not Safari; iOS 16.4 or later. |
| Test notification never arrives | iPhone Settings → Notifications → NEXUS is allowed; Focus mode; remove the device in Settings and turn it on again. |
| AI answers fail on the phone | Same cause as on the Mac: the AI provider (e.g. Ollama) must be running on the Mac. Settings → System health. |
| Phone shows old data | Pull to refresh (reload) or switch apps and back; the app reloads after reconnecting. |
| Phone shows an old version of NEXUS | Close and reopen the app; it always loads the newest version when online. |
