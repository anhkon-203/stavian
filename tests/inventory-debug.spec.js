import { test, expect } from '@playwright/test';

test.describe('Inventory Page Debug', () => {
  test('should load inventory page without white screen', async ({ page }) => {
    // Navigate to inventory page
    await page.goto('http://localhost:5173/#/intelligence/inventory');
    
    // Wait for page to load
    await page.waitForLoadState('networkidle');
    await page.waitForTimeout(2000);
    
    // Take screenshot for debugging
    await page.screenshot({ path: 'inventory-debug.png' });
    
    // Get page content
    const bodyText = await page.evaluate(() => document.body.innerText);
    console.log('Body text:', bodyText);
    
    // Check for console errors
    const errors = [];
    page.on('console', msg => {
      if (msg.type() === 'error') errors.push(msg.text());
    });
    
    // Get page title
    const title = await page.title();
    console.log('Page title:', title);
    
    // Check if body is empty (white screen)
    const bodyHTML = await page.evaluate(() => document.body.innerHTML);
    console.log('Body HTML length:', bodyHTML.length);
    console.log('Body HTML (first 500 chars):', bodyHTML.substring(0, 500));
    
    // Take screenshot
    await page.screenshot({ path: 'inventory-screenshot.png', fullPage: true });
    
    // Should not be white screen - at least something should be visible
    expect(bodyHTML.length).toBeGreaterThan(100);
  });
});
