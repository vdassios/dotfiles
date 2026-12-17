---
name: mobile-emulators
description: Drives the headless Android emulator and iOS simulator through one helper CLI, `emu`. Boots them, opens URLs, takes screenshots, taps, swipes, types, evaluates JS in the page, and reads the mobile browser's console. Use whenever a page or app needs checking on a phone emulator or simulator (mobile layout, touch behaviour, mobile Chrome or Safari bugs), or when mobile browser console logs are needed.
---

Run every step through `~/.claude/skills/mobile-emulators/emu`. Do not call `adb`, `emulator`, `xcrun simctl`, or `idb` directly, and do not write your own DevTools or Web Inspector client: `adb` is not on `PATH`, and the helper already handles the traps below.

`<target>` is `android` (Chrome on a Pixel 8 AVD) or `ios` (Safari on an iPhone 17 simulator, macOS only).

| Command | What it does |
| --- | --- |
| `emu boot [android\|ios\|all]` | Boots headless and waits until the home screen is up. Does nothing when already booted. |
| `emu open <target> <url>` | Opens the URL in a new tab and returns once the page has loaded, so `shot`, `eval`, and `console` work straight after. It fails when the page has not loaded after 60 seconds. For a `localhost` or `127.0.0.1` URL it first waits for the port, and on Android reverse-forwards it. |
| `emu shot <target> [name]` | Saves `~/.cache/emu/shots/<name>.png` (full resolution) and `<name>-1x.png`, and prints both paths. |
| `emu tap <target> <x> <y> [--page]` | Taps a point. |
| `emu swipe <target> <x1> <y1> <x2> <y2> [--page] [--seconds N]` | Swipes between two points. |
| `emu pinch android <x> <y> <scale>` | Pinch-zooms the page around a CSS viewport point. Android only. |
| `emu text <target> '<text>'` | Types into the focused field. |
| `emu key <target> <key>` | Presses `enter`, `backspace`, `tab`, `escape`, `space`, on Android also `back` and `home`, or a raw key code. |
| `emu tree <target>` | Prints the native accessibility tree as `x y label [type]` in screen coordinates. |
| `emu eval <target> '<js expression>'` | Evaluates one expression in the page, awaits a promise, and prints the result as JSON. Exits non-zero on a JS error. |
| `emu console <target> [--reload] [--seconds N]` | Prints console messages and uncaught exceptions as `level text (url:line)`. |
| `emu status` | Shows booted devices, port forwards, and helper processes. |
| `emu stop [android\|ios\|all]` | Shuts everything down and verifies that no process is left. |
| `emu setup` | Installs whatever is missing (SDK packages, AVD) and reports the iOS tooling. Run it when another command says a tool is not found. |
| `emu selftest [android\|ios\|all]` | Runs boot, open, shot, tap, eval, console, and stop against a built-in page. Run it when the helper itself seems broken. |

`eval`, `console`, `pinch`, and `--page` act on the most recent tab. Pass `--match <text>` to pick the tab whose URL contains `<text>`.

## Typical check

```sh
emu=~/.claude/skills/mobile-emulators/emu
$emu boot all
$emu open android http://127.0.0.1:5173/
$emu shot android home
$emu eval android 'document.querySelector("button.buy").getBoundingClientRect().toJSON()'
$emu tap android 180 420 --page
$emu console android
$emu stop
```

Read the `-1x.png` file to look at the screen.

## Coordinates

- Without `--page`, `tap` and `swipe` take screen coordinates: the pixel position in the `-1x.png` screenshot (dp on Android, points on iOS). Use them for browser chrome, system dialogs, and anything you located in a screenshot or with `emu tree`.
- With `--page`, they take CSS viewport pixels, the numbers `getBoundingClientRect()` returns. Use them for anything you located with `emu eval`. The helper accounts for the browser toolbar, so do not add an offset yourself.
- A point outside the visible viewport is not tapped. Scroll first, for example with `emu eval <target> 'el.scrollIntoView({block: "center"})'`.

## Finish with `emu stop`

Before you report, run `emu stop` and check that it exits 0. It removes the emulator, the simulator, the `adb` server, `idb_companion`, and the helper's own keep-alive process. Leave them running only when the user asked for that.

## Known traps

- The dev server must listen on `127.0.0.1` on a fixed port (for Vite: `--host 127.0.0.1 --strictPort`). A server bound only to `::1`, or one that moved to another port, is unreachable from the emulator.
- Quote URLs in the shell. An unquoted `?` makes zsh fail before `emu` runs.
- `open` waits for a tab whose URL contains the URL you gave. If the site redirects to a different URL, `open` fails after the timeout even though the page is showing; the error lists the open tabs. Open the final URL instead.
- On iOS, the first `open` after a cold boot takes 5 to 15 seconds, and up to 60, while Safari registers with the Web Inspector.
- On Android, `open` closes every other Chrome tab, so the opened page is the only one.
- On iOS, each `open` adds a tab, except that a URL a tab already shows reloads that tab. The default tab is the newest one. Give `--match` enough of the URL to tell tabs apart.
- On iOS, `eval`, `console`, and `--page` calls run one at a time. A call started while another runs waits for it.
- With `EMU_AVD` set to a different AVD than the running one, `boot android` fails. Run `emu stop android` first.
- On iOS, `console` replays only messages logged after the first `eval` or `console` call on that page. To see what a page logs while it loads, use `console --reload`. On Android, `console` replays everything since the page loaded.
- With `--reload`, `console` prints only what the page logs after the reload. Raise `--seconds` for a slow page.
- On iOS, `emu tree` lists Safari's own controls but not page content. Find page elements with `eval`.
- On iOS, `pinch` is not available, and `text` goes through the software keyboard, so autocapitalisation applies.
- On Android, `text` cannot type non-ASCII characters. Set the value with `eval` instead.
- A fresh Android AVD shows Chrome's first-run screens once, so the first `open` fails. Clear them with `emu shot` and screen-coordinate taps, then open the URL again.
- The defaults are the AVD `pixel` and the device `iPhone 17`. Override them with `EMU_AVD` and `EMU_IOS_DEVICE`.
