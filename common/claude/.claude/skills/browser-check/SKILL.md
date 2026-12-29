---
name: browser-check
description: Playwright helper that opens a site in Chromium or WebKit on this machine, at desktop or phone width, in light or dark theme, and collects the page's errors. Use before writing any Playwright script or installing Playwright, and whenever a web change needs a screenshot, a measurement, or a flicker or motion check. For a real mobile browser, use `mobile-emulators`.
---

Playwright is installed next to this file, so the project you are testing does not need it. Import it only through `browser.mjs`.

1. In the checkout you are testing, make a production build, then serve it in the background on `127.0.0.1` and a fixed port. The project's `package.json` and README have the commands. For a Vite project they are usually:

   ```sh
   npm run build
   npm run preview -- --host 127.0.0.1 --port 4310 --strictPort
   ```

   If the port is taken, another agent is using it: choose another between 4311 and 4399. WebKit shows a blank page on some ports, 4190 among them.

2. Write the check as an `.mjs` file in your scratchpad:

   ```js
   const { open } = await import(
     `${process.env.HOME}/.claude/skills/browser-check/browser.mjs`
   )

   const { page, errors, close } = await open('http://127.0.0.1:4310/', {
     theme: 'dark',
   })
   try {
     await page.screenshot({ path: '<scratchpad>/home.png' })
     console.log(errors)
   } finally {
     await close()
   }
   ```

   `page` is a Playwright page: click, wait, and measure with it before the screenshot. Take selectors and URLs from the running site, because ids in the data can go stale.

   Then look at every screenshot, and account for every line in `errors`.

3. After each change to the site, stop the server (step 4), then build and serve again. A server left running through a build can answer 404 for the new scripts.

4. Stop the server by the id of the process on your port, and check that nothing is left:

   ```sh
   kill $(lsof -tiTCP:4310 -sTCP:LISTEN)
   lsof -iTCP:4310 -sTCP:LISTEN
   ```

## Measuring

- Measure performance, flicker, and layout shift against an optimized production build served statically (a preview build), never a dev server. Throttle for mobile, and compare against the base branch's build before you claim a gain.
- Check flicker in a headed browser, frame by frame, and judge it by what the user sees, not by a metric. Headless Chrome paints later and captures fewer frames, so it can hide a flash that headed Chrome shows on most reloads. LCP and CLS miss a `visibility: hidden` flash entirely. I once called a flicker fix worthless from headless LCP numbers when it removed a flash that showed on 7 of 8 reloads.

## Options

- `width` and `height` default to 1280 by 800. A width under 640 gives a touch page, where `hover: none` applies.
- `theme` sets the system theme, `light` or `dark`. A site with its own theme switch may also need its saved choice in `storage`.
- `storage` fills `localStorage` before the first paint, as `{ key: 'value' }`. A reload keeps what the page changed.
- `engine: 'webkit'` gives Safari's engine, without a window. Chromium always opens a window, which the flicker rule under Measuring needs.
- `waitUntil` defaults to `networkidle`. On a page that never stops making requests, `open` times out: pass `load`, then wait for the element you need.

## Setup

If the import fails with `Cannot find package 'playwright-core'`, or a browser is missing, run:

```sh
cd ~/.claude/skills/browser-check
npm ci
npx playwright-core install chromium webkit
```

The version is pinned to match the installed browsers. If you change it, run the last command again.
