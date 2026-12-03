# McMurdo Station Map

An **offline** and lightweight map for McMurdo Station, Antarctica — available as an **Android app (APK)** and an **offline-capable Web App (PWA)** for **iPhone / iOS**.

This was built primarily for first time station personnel trying to navigate town. The McMurdo intranet USAP web map is great on desktop, but doesn't work well on mobile, not to mention the lack of WiFi outside. This project brings the entire station map, facility directory, photos, and info PDFs right to your phone without needing a network connection.

![Map Example](example.webp)

---

## Features

- **100% Offline**: Station SVGs, building photographs, facility details, and (in Full APK) PDF info sheets work without a network connection.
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
- **Offline PDF Viewer** *(Full Android APK only)*: Opens building PDF info sheets in your phone's PDF viewer, all offline.

---

## Installation

### Android (APK)
Download the [latest APK release from the GitHub releases page HERE](https://github.com/jwidess/mcmurdo-map/releases/latest). Two editions are available:
- **Full** (`McMurdoStationMap-full.apk`, ~20.5 MB): Includes all station photos, full map, building directory, and all 82 building information PDFs.
- **Slim** (`McMurdoStationMap-slim.apk`, ~7.3 MB): Includes all station photos, full map, building directory, but **NO PDF building information sheets** to reduce download size.

Copy the APK to your phone and install from a file manager or use ADB:

```bash
# Install Full
adb install -r McMurdoStationMap-full.apk

# Or install Slim
adb install -r McMurdoStationMap-slim.apk
```

*(Android users who prefer not to sideload an APK can also install the Slim Web App below from Chrome.)*

### iPhone and iOS
iPhones cannot install Android `.apk` files, so an offline-capable **Slim Web App (PWA)** is hosted at **[https://jwidess.github.io/mcmurdo-map/](https://jwidess.github.io/mcmurdo-map/)** (~5.2 MB total; includes map, directory, and all 103 photos — PDFs are omitted):

1. Open **https://jwidess.github.io/mcmurdo-map/** in **Safari** on your iPhone (if opened from another app, switch to Safari first).
2. Tap **Share** → **Add to Home Screen** → **Add**.
3. **Important:** Open the new **McMurdo Map** icon from your Home Screen **once while still online** and wait until it shows **`Offline Ready`** (iOS keeps Safari's cache separate from Home Screen apps).
4. Once cached inside the Home Screen app, it works offline with no internet connection.

*Notes for iPhone users:*
- **Updates:** Open the Home Screen app while online (or tap **Verify / Refresh Offline Cache** in `?`) and relaunch to pull new updates.
- **Cache safety:** Clearing Safari website data or deleting the Home Screen icon deletes the offline cache; verify **`Offline Ready`** in the `?` menu before going offline.

---

## Build from Source

This project uses Gradle with Kotlin and Jetpack Compose Material 3. There are two app versions, `full` and `slim`:

### Build Both Versions
```powershell
# Windows
.\gradlew.bat assembleDebug --offline
```

This compiles both versions under `app/build/outputs/apk/`:
- **Full Debug**: `app/build/outputs/apk/full/debug/app-full-debug.apk`
- **Slim Debug**: `app/build/outputs/apk/slim/debug/app-slim-debug.apk`

---

### Build a Specific Version

```powershell
# Build Full only (Debug or Release)
.\gradlew.bat assembleFullDebug --offline
.\gradlew.bat assembleFullRelease --offline

# Build Slim only (Debug or Release)
.\gradlew.bat assembleSlimDebug --offline
.\gradlew.bat assembleSlimRelease --offline
```

### Installing via ADB
```bash
# Flash Full Debug
adb install -r app/build/outputs/apk/full/debug/app-full-debug.apk

# Or Flash Slim Debug
adb install -r app/build/outputs/apk/slim/debug/app-slim-debug.apk
```

---

## Updating Station Assets

If USAP publishes new station data or map updates in the future, you can refresh all bundled assets using the included Python scripts:

```bash
# Check for upstream map/data/photo/PDF hash changes (dry-run) or sync changes
python scripts/sync_station_assets.py --check
python scripts/sync_station_assets.py

# Verify SVG element IDs against catalog JSON
python scripts/check_ids.py

# Re-generate optimized mobile map HTML & SVG
python scripts/create_mobile_map_html.py

# Build Slim PWA bundle locally into _site/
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
