# biyirbu-data

Public data for the apps **ב-י ירבו ימיך** (service app) and **ב-י ירבו ימיך- ניהול** (admin app).
Nothing secret is stored here.

| File | Content | Who changes it |
|---|---|---|
| `youtube.json` | Channel, statistics, playlists (+ classification and video list) | Sync (YouTube data) + admin app (classification, order) |
| `content.json` | Texts, images, settings and styles for each section | Admin app |
| `media/` | Images (header, footer, logo, ...) | Admin app |
| `scripts/sync_youtube.py` | Port of youtubeAPI.php | — |
| `.github/workflows/sync.yml` | Manual sync from YouTube | — |

## Secrets (Settings → Secrets and variables → Actions)
* `YT_API_KEY` – YouTube Data API key
* `YT_CHANNEL_ID` – channel id

The sync runs only manually: the "סנכרן עכשיו" button in the admin app, or Actions → YouTube sync → Run workflow.
