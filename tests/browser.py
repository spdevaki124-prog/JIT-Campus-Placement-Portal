from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    browser=p.chromium.launch(channel='chrome',headless=True)
    for w,h in [(1440,900),(390,844)]:
        page=browser.new_page(viewport={'width':w,'height':h})
        page.goto('http://127.0.0.1:8080/')
        page.get_by_text('Show',exact=True).click()
        assert page.locator('[name=password]').get_attribute('type')=='text'
        page.screenshot(path=f'/private/tmp/jit-{w}.png')
        page.get_by_text('Create an account').click()
        assert page.locator('h2').inner_text()=='Student registration'
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        print(w,'passed')
    browser.close()
