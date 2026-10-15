# Mobile ↔ Render Dashboard Sync — Setup

Server: `https://bsi-engine.onrender.com` (Render web service, repo root of this project).

## Server side (dashboard owner)
1. Render → service → Settings → **Start Command**:
   `gunicorn dashboard.app:app`
   (`gunicorn.conf.py` binds `0.0.0.0:$PORT`, 1 worker, 8 threads.)
2. Optional but recommended (paid plan): add a Disk mounted at `/var/data` and set env
   `BSI_ARTIFACT_DIR=/var/data/artifacts`, otherwise state resets on every deploy.
3. Check `https://bsi-engine.onrender.com/api/v1/health` returns JSON and
   `https://bsi-engine.onrender.com/api/mobile/status` shows `round_id: 1`.
4. The server runs in live-only mode (`BSI_LIVE_ONLY=1`, default): the dashboard shows
   only data uploaded by real phones.
5. Free tier sleeps after idle — open the health URL ~30 s before a demo.

## Mobile side (Flutter app owner)
Do **not** change code. Build with the Render URL:

```
cd BSI_Engine-aditans-flutter-app/mobile_flutter
flutter pub get
flutter run --dart-define=BSI_API_BASE_URL=https://bsi-engine.onrender.com
# release APK:
flutter build apk --dart-define=BSI_API_BASE_URL=https://bsi-engine.onrender.com
```
(`https`, no trailing slash, no port. The default URL in the source is a LAN IP and
will not reach Render.)

On each phone, in order:
1. Grant SMS permission → **Read SMS** (real messages, no dummy data).
2. **Train** (local training on-device).
3. **Upload summary** → dashboard updates.
4. **Upload update** (clipped + noised delta).
5. With ≥ 2 phones having uploaded an update in the same round → **Advance round**.
   If a phone gets a 400 error, tap **Refresh bootstrap** and train/upload again
   (round_id / model_version must match the server).

**Required app fix (only code change):** `lib/main.dart` hardcodes
`EdgeDevice(deviceId: 'flutter-phone', ...)` (line ~211) and `lib/api.dart` uses
`'flutter-phone'`. The server stores one row per `device_id`, so every phone overwrites
the others and rounds never reach 2 updates. Generate a random id once per install
(e.g. `phone-<8 random hex>`, saved in the Hive settings box) and use it for
`deviceId`. Same for `region` if you want real regions (must be one of
Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune).
