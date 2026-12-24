import { chromium, webkit } from 'playwright-core'

const engines = { chromium, webkit }

/** Opens `url` in a fresh browser and collects the page's errors. */
export async function open(
  url,
  {
    width = 1280,
    height = 800,
    theme = 'light',
    storage = {},
    engine = 'chromium',
    waitUntil = 'networkidle',
  } = {}
) {
  const phone = width < 640
  const browser = await engines[engine].launch({
    headless: engine === 'webkit',
  })
  try {
    const context = await browser.newContext({
      viewport: { width, height },
      deviceScaleFactor: 2,
      isMobile: phone,
      hasTouch: phone,
      colorScheme: theme,
      storageState: {
        cookies: [],
        origins: [
          {
            origin: new URL(url).origin,
            localStorage: Object.entries(storage).map(([name, value]) => ({
              name,
              value,
            })),
          },
        ],
      },
    })
    const page = await context.newPage()
    const errors = []
    page.on('pageerror', (error) => errors.push(error.message))
    page.on('console', (message) => {
      if (message.type() === 'error') errors.push(message.text())
    })
    await page.goto(url, { waitUntil })
    return { page, errors, close: () => browser.close() }
  } catch (error) {
    await browser.close()
    throw error
  }
}
