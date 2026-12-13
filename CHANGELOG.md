# Changelog

All notable changes to Captura are documented here. This project follows
[Semantic Versioning](https://semver.org): MAJOR.MINOR.PATCH.

## [1.1.6] — 2026-12-13

The first release developed on Windows: a redesigned toolbar, a text bar, and
three fixes to the editor. Windows is now the main target; macOS and Linux get
the same changes.

### Added
- **New icon set.** Bold outlines that turn solid when a tool is active.
- **Motion on every control.** Icons lift on hover, press down and spring back,
  and the blue highlight slides to the tool you pick. Color chips get a ring
  that eases in when selected; the custom-color chip is now a rainbow wheel so
  it no longer looks like a sixth preset.
- **Size control.** A dot icon showing the current size opens a vertical wedge
  slider, thin to thick (1–16). The mouse wheel works on it too.
- **Active objects.** With the select tool, a selected shape, line, arrow,
  highlighter stroke or text is "active": the toolbar shows its color and size,
  and changing either restyles it as one undo step.
- **Text bar.** While the text tool is active or text is selected, a small bar
  offers four fonts (Sans, Serif, Mono, Hand) and a size stepper.

### Changed
- Text is typed and edited only with the text tool. With the select tool it is
  an object you can move, not edit.

### Fixed
- Switching tools left the text box focused, with its caret, highlight and
  dashed frame still showing.
- The inside of the selection flickered while dragging a region at fractional
  display scaling (for example 125%).

### Security
- Includes the Pillow 13.0.0 update from 1.1.5, which was never published as its
  own release.

## [1.1.5] — 2026-10-29 (not released separately; shipped in 1.1.6)

A security update. Nothing about how Captura behaves has changed.

### Security
- **Pillow 12.3.0 → 13.0.0.** GitHub's dependency scan listed 82 advisories
  against Pillow 12.3.0 (10 critical, 46 high, 26 moderate), and 13.0.0 is the
  first patched release for every one of them. Captura's only runtime use of
  Pillow is converting a region you captured into an image for OCR, so practical
  exposure was narrow, but the installers bundle Pillow, so the fix only reaches
  you with a new build. Checked on 13.0.0 before release: OCR output through the
  app's own code path is identical to 12.3.0, the module import smoke test
  passes, and the `.ico` packing used by `scripts/make_icons.py` still works.

### Fixed
- The release notes no longer tell macOS users to grant Input Monitoring, which
  Captura has not needed since 1.1.4.

## [1.1.4] — 2026-09-18

The real fix for "the hotkey randomly stops working" on macOS — and it turned
out to also remove two of the three permissions.

### Fixed
- **The global hotkey no longer dies when another app holds Secure Keyboard
  Entry.** 1.1.2 could only *report* that condition (Signal, 1Password, a
  password field…) because pynput's `CGEventTap` is silenced by it system-wide.
  The macOS hotkey now uses Carbon **`RegisterEventHotKey`** instead of an event
  tap — it is immune to Secure Keyboard Entry (verified: it fires with Secure
  Input on), so the shortcut keeps working no matter what else is running. The
  "Hotkey paused — Secure Keyboard Entry is on" message is gone because the
  hotkey is no longer paused. Windows and Linux keep the pynput listener.

### Changed
- **macOS now needs only one permission: Screen Recording.** `RegisterEventHotKey`
  requires neither Input Monitoring nor Accessibility (it's not an event tap and
  reads no input), and it consumes the combo itself so the old Accessibility-based
  suppression is unnecessary. Verified in a fresh build with both revoked and
  Secure Input on: the hotkey still opened a capture. The Permissions window and
  the website reflect the shorter list.

## [1.1.3] — 2026-09-17

### Added
- **Version number is now visible in the app.** It shows as a muted footer in
  the Settings panel and the Permissions window, and in the menu-bar icon's
  tooltip — so the installed build is identifiable at a glance (unsigned
  rebuilds are otherwise indistinguishable).

### Changed
- The Secure Keyboard Entry indicator now reads as the temporary, external
  condition it is ("Hotkey paused — Secure Keyboard Entry is on", "Paused")
  rather than sounding like a Captura error. It is not a fault in Captura: while
  another app holds Secure Input, macOS blocks every app's global shortcuts.

## [1.1.2] — 2026-09-17

macOS 26 → 27 (Tahoe) broke the app two ways. Both are fixed; neither was ever
a permission problem, though both looked like one.

### Fixed
- **Clicking the menu-bar icon no longer quits Captura.** Under macOS 27,
  AppKit drives controls through gesture recognizers, so the event live when a
  status-item click fires is often not a mouse event. Qt ≤ 6.11.2 calls
  `-[NSEvent clickCount]` on it unconditionally, which asserts and aborts the
  whole process (`SIGABRT`) — so the app vanished the instant its icon was
  clicked, which also made the Permissions and Settings windows unreachable.
  Qt has fixed this upstream (qtbase 6192d9edd0, 2026-07-30) but no released
  PyQt6 carries it yet. Captura now owns its menu-bar item natively
  (`NSStatusItem`, in `app/platform/macos_tray.py`) instead of using
  `QSystemTrayIcon`, so Qt's crashing path is never registered on any Qt
  version. Windows and Linux are unchanged (still `QSystemTrayIcon`).

### Added
- **The hotkey now tells you when macOS is blocking it.** While any app holds
  *Secure Keyboard Entry* (a focused password field, or apps like Signal,
  1Password or Terminal), macOS delivers keyboard events to **no** event tap
  system-wide — so the global hotkey goes silent while every permission stays
  granted and the listener stays healthy. That is exactly the "hotkey stopped
  working for no reason" symptom. Captura never enables Secure Input itself
  (verified: Qt makes no such call), so it can't switch it off — but it now
  detects the state and surfaces it instead of failing silently: a status line
  at the top of the menu, and a "Keyboard events" row in the Permissions window
  explaining which kind of app to dismiss. The v1.1.0 hotkey watchdog carries
  the check, so it clears on its own the moment Secure Input is released.

## [1.1.1] — 2026-09-10

### Security
- **Pillow 12.2.0 → 12.3.0**, clearing all 13 open Dependabot alerts (10 high,
  3 moderate) — every one of them was Pillow. Worth stating the real exposure:
  Captura's only Pillow entry point is `Image.open()` on a PNG that Qt itself
  just serialized from a screen capture (`app/ocr.py`), so the affected
  codepaths (PDF, JPEG2000, TGA, EPS, BDF/PCF fonts, GD, ImageCms) are never
  reached and the input is never attacker-supplied. Bumped as hygiene, not as
  an emergency.

### Added
- **Download statistics.** `scripts/collect_stats.py` plus a daily workflow
  snapshot per-release, per-platform download counts into `stats/downloads.csv`
  with a rolled-up `stats/summary.json`. GitHub reports only a running total and
  keeps no history, so a trend can't be reconstructed after the fact — it has to
  be recorded as it goes. README gained release/downloads/license badges.
  Captura still reports nothing about itself: there is no telemetry, so this
  measures downloads, never installs or upgrades.

### Changed
- platformdirs 4.10.0 → 4.11.7 (config path verified unchanged), pyinstaller
  6.20.0 → 6.22.2.
- GitHub Actions brought current: checkout v4→v7, setup-python v5→v7,
  upload-artifact v4→v7 with download-artifact v4→v8 (the pairing its own docs
  specify), codeql-action v3→v4, action-gh-release v2→v3. upload-artifact v4
  was heading for deprecation, which would eventually have broken releases.
- `pynput` stays pinned at 1.8.2 and is now commented as such: `app/hotkey.py`
  patches its private internals (macOS TIS neutralization, event-tap handle
  capture), so a bump needs those re-verified rather than assumed.

## [1.1.0] — 2026-09-10

### Added
- **Esc closes the Settings and Permissions windows.** While recording a new
  shortcut, the first Esc still cancels the recording; a second one closes the
  window.

### Fixed
- **macOS: the hotkey no longer goes dead after sleep/wake or a cold boot.**
  macOS disables an app's event tap behind its back (across sleep/wake and
  after a tap timeout) and refuses to create one at all when the app launches
  at login before the permission system is ready — in every case pynput still
  reported a healthy listener, so the hotkey silently stopped working until
  Captura was relaunched. A watchdog now checks the tap every 5s, re-arms it
  when macOS switches it off, and rebuilds the listener after a wake or when
  the tap was never created (retrying with backoff while permissions settle).

### Docs
- Website: added a **macOS permissions** card to the first-launch help, listing
  which of the three permissions are required and which is optional — the
  previous cards only covered getting past Gatekeeper, not what to grant after.
- README: documented the self-healing hotkey listener and the Esc shortcut, and
  refreshed the checksum example (it still named 1.0.0).

## [1.0.3] — 2026-06-21

### Changed
- macOS menu-bar icon is now a monochrome template that the system tints to
  match the bar (instead of the blue glyph, which stood out). Only the macOS
  tray changed — the app icon, Windows tray, and website are unchanged.

### Fixed
- Windows: the dim overlay no longer lingers after copying a capture. It was
  torn down on the editor's deferred destruction, which Windows processes a
  cycle late; it now closes the instant the editor closes.

### Docs
- Clearer macOS first-launch steps (Sequoia "Open Anyway" flow + a quarantine-
  clearing command) since the old right-click-Open path no longer applies.

## [1.0.2] — 2026-06-21

### Added
- **Optional update check** (Settings → *Check for updates*, off by default).
  When enabled, Captura anonymously checks GitHub's releases API on launch and
  daily, surfacing a quiet "Update available" link in the tray menu. It sends
  nothing about you and never downloads or installs anything.

## [1.0.1] — 2026-06-20

### Changed
- **Tesseract is now bundled** in the macOS, Windows, and Linux installers, so
  OCR works out of the box with no separate install. Running from source still
  uses a system Tesseract.

### Fixed
- CI now runs a headless-safe smoke test instead of the GUI self-test, and the
  release builds bundle assets correctly (the prior `--specpath` broke them).

## [1.0.0] — 2026-06-15

First public release.

### Features
- Global-hotkey capture with a frozen, dimmed screen and live selection dimensions
- Adjustable capture frame: drag any edge/corner to resize, drag the interior to move, or drag in the dim area to draw a fresh selection — all before copying
- Annotation tools: pen, line, arrow, rectangle, ellipse, inline text (scroll to resize), highlighter
- 8-color palette + custom color, three stroke widths, full undo/redo, delete selected
- Local OCR (Tesseract) with an inline result panel and one-click copy
- Copy to clipboard (Enter / Ctrl+C), save as PNG/JPG, cancel with Escape
- Settings panel: rebind hotkey, default save folder, image format, OCR language, launch at login
- Cross-platform: macOS, Windows, Linux

### macOS
- Needs only Screen Recording + Input Monitoring to work; Accessibility is optional
  (enables hotkey suppression, so the shortcut doesn't also reach the focused app).
  A tray **Permissions…** window shows each permission's status with a button to grant it.
- Fixed a macOS 26 crash (SIGTRAP) on hotkey rebind: pynput called Text Input Source
  APIs off the main thread, which newer macOS traps; that unused call is neutralized.

### Editor
- A frame edit only begins after the cursor moves past a small threshold, so a stray
  click on the border or dim area never nudges, collapses, or moves the frame.

### Security
- Settings file is type-validated on load; OCR language is bounded before reaching Tesseract
- macOS login-item plist is XML-escaped
- No network access, no shell execution, no deserialization of untrusted data
