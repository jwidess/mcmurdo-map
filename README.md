# McMurdo Station Map

An **offline** and lightweight map for McMurdo Station, Antarctica — available as an **Android app (APK)** and an **offline-capable Web App (PWA)** for **iPhone / iOS**.

This was built primarily for first time station personnel trying to navigate town. The McMurdo intranet USAP web map is great on desktop, but doesn't work well on mobile, not to mention the lack of WiFi outside. This project brings the entire station map, facility directory, and photos right to your phone without needing a network connection.

![Map Example](example.webp)

---

## Features

- **100% Offline**: Station SVGs, building photographs, and facility details work without a network connection.
- **Touch Friendly Map Controls**
- **Category Filters**: Tap category chips to highlight station facilities:
  - ❤️ **AEDs**: Defibrillator locations across station.
  - 🍴 **Food & Drink**: Building 155 Galley, Coffee House (B076), Southern Exposure (B107), Gallagher's Club (B108).
  - 🛏️ **Dorms**: All dorms and housing units (including B155, B201–B211, B305).
  - 🔬 **Science & Labs**: Crary Science Center (B001) and other support buildings.
  - ➕ **Medical / Clinic**: Medical Clinic (B142), Recompression Chamber (B085), and Firehouse (B182).
  - 🏋️ **Gym & Fitness**: Gymnasium (B075), Aerobics Room (B078), etc.
  - 🚬 **Smoking Shelters**: B700, B701, B702.
- **Search Bar**: Search by number (`155`, `001`, `305`) or shorthand/nicknames (`DJ`, `BFC`, `Gerbil`, `Galley`, `WWTP`, `EHS`).
- **Building Info Modals**: Tap a structure to view its name, photo, built year, max occupancy, AED location, emergency muster info, and facility description.

---

## Installation

### Android (APK)
Download `McMurdoStationMap.apk` (~7.3 MB) from the [latest APK release on the GitHub releases page](https://github.com/jwidess/mcmurdo-map/releases/latest).

Copy the APK to your phone and install from a file manager or use ADB:

```bash
adb install -r McMurdoStationMap.apk
```

*(Android users who prefer not to sideload an APK can also install the Web App below from Chrome.)*

### iPhone and iOS
iPhones cannot install Android `.apk` files, so an offline-capable **Web App (PWA)** is hosted at **[https://jwidess.github.io/mcmurdo-map/](https://jwidess.github.io/mcmurdo-map/)** (~5.2 MB total; includes the interactive map, building directory, and all 103 photos):

1. Open **https://jwidess.github.io/mcmurdo-map/** in **Safari** on your iPhone (if opened from another app, switch to Safari first).
2. Tap **Share** → **Add to Home Screen** → **Add**.
3. **Important:** Open the new **McMurdo Map** icon from your Home Screen **once while still online** and wait until it shows **`Offline Ready`** (iOS keeps Safari's cache separate from Home Screen apps).
4. Once cached inside the Home Screen app, it works offline with no internet connection.

*Notes for iPhone users:*
- **Updates:** Open the Home Screen app while online (or tap **Verify / Refresh Offline Cache** in `?`) and relaunch to pull new updates.
- **Cache safety:** Clearing Safari website data or deleting the Home Screen icon deletes the offline cache; verify **`Offline Ready`** in the `?` menu before going offline.

---

## Build from Source

This project uses Gradle with Kotlin and Jetpack Compose Material 3:

```powershell
# Windows (Debug or Release APK)
.\gradlew.bat assembleDebug --offline
.\gradlew.bat assembleRelease --offline
```

Output APKs are written under `app/build/outputs/apk/` (`debug/app-debug.apk` or `release/app-release.apk`).

### Installing via ADB
```bash
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

---

## Updating Station Assets

If USAP publishes new station data or map updates in the future, you can refresh all bundled assets using the included Python scripts:

```bash
# Check for upstream map/data/photo hash changes (dry-run) or sync changes
python scripts/sync_station_assets.py --check
python scripts/sync_station_assets.py

# Verify SVG element IDs against catalog JSON
python scripts/check_ids.py

# Re-generate optimized mobile map HTML & SVG
python scripts/create_mobile_map_html.py

# Build PWA bundle locally into _site/
python scripts/build_pwa.py --output _site

# Re-generate launcher and splash icons
python scripts/generate_high_res_icons.py
```

---

## Disclaimer

This is an independent open-source project and is not affiliated with, endorsed by, or officially associated with the United States Antarctic Program (USAP) or the National Science Foundation (NSF).

---

## AI Disclaimer: 
This project was developed with significant work from AI code generation tools. However, I have done much testing to verify that the map functions and renders appropriately, however as I can't test on every Android device out there, bugs will occur.

---

*Stay warm out there!*
