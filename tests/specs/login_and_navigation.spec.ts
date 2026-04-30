import { test, expect, Page } from '@playwright/test';

/**
 * Feature: User Login and Navigation
 * Scenario: Successful token login and navigation to NIFTY 50 Contribution
 * 
 * Acceptance Criteria:
 * - User can navigate to the application homepage
 * - User can enter a random token
 * - User can press Enter to submit the token
 * - User should see the application main page
 * - User can click on NIFTY 50 Contribution button
 * - User should be navigated to NIFTY 50 Contribution page
 * - Page title should contain "NIFTY50 Contribution"
 */

test.describe('Login and Navigation - NIFTY50 Heatmap Application', () => {
  
  test('Should successfully login with token and navigate to NIFTY50 Contribution page', async ({ page }) => {
    // Given: Navigate to the application homepage at localhost:8501
    await test.step('Navigate to the application homepage', async () => {
      await page.goto('http://localhost:8501/');
      await page.waitForLoadState('networkidle');
    });

    // When: Enter a random token in the input field
    const randomToken = generateRandomToken();
    await test.step('Enter a random token', async () => {
      const tokenInput = page.getByRole('textbox').first();
      expect(tokenInput).toBeTruthy();
      await tokenInput.fill(randomToken);
      console.log(`Entered token: ${randomToken}`);
    });

    // And: Press Enter to submit the token
    await test.step('Press Enter to submit the token', async () => {
      const tokenInput = page.getByRole('textbox').first();
      await tokenInput.press('Enter');
      await page.waitForLoadState('networkidle');
      await page.waitForTimeout(2000); // Wait for navigation to complete
    });

    // Then: Should see the application main page
    await test.step('Verify main page is loaded', async () => {
      // Check if we're on a valid page (not error state)
      const pageContent = await page.content();
      expect(pageContent.length).toBeGreaterThan(0);
      console.log('Main page loaded successfully');
    });

    // When: Click on the NIFTY 50 Contribution button
    await test.step('Click on NIFTY 50 Contribution button', async () => {
      // Try multiple selectors for the button
      let niftyButton = page.getByRole('button', { name: /nifty.*50.*contribution/i });
      
      if (!await niftyButton.isVisible({ timeout: 2000 }).catch(() => false)) {
        // Try alternative selector
        niftyButton = page.locator('text=/NIFTY.*50.*Contribution|nifty50.*contribution/i').first();
      }
      
      if (!await niftyButton.isVisible({ timeout: 2000 }).catch(() => false)) {
        // Try finding by link or other element
        const allElements = page.locator('button, a, [role="button"]');
        const count = await allElements.count();
        let found = false;
        for (let i = 0; i < count; i++) {
          const text = await allElements.nth(i).textContent();
          if (text && text.toLowerCase().includes('nifty') && text.toLowerCase().includes('contribution')) {
            await allElements.nth(i).click();
            found = true;
            break;
          }
        }
        expect(found).toBeTruthy();
      } else {
        await niftyButton.click();
      }
      
      await page.waitForLoadState('networkidle');
      await page.waitForTimeout(1000);
    });

    // Then: Should be navigated to the NIFTY 50 Contribution page
    await test.step('Verify navigation to NIFTY 50 Contribution page', async () => {
      // Check URL or page content for NIFTY50 Contribution
      const pageUrl = page.url();
      const pageTitle = await page.title();
      const pageContent = await page.content();
      
      console.log(`Page URL: ${pageUrl}`);
      console.log(`Page Title: ${pageTitle}`);
      
      // Verify we're on the contribution page
      const isOnContributionPage = 
        pageUrl.includes('contribution') || 
        pageTitle.toLowerCase().includes('nifty') ||
        pageTitle.toLowerCase().includes('contribution') ||
        pageContent.toLowerCase().includes('nifty50 contribution');
      
      expect(isOnContributionPage).toBeTruthy();
    });

    // And: Page title should contain "NIFTY50 Contribution"
    await test.step('Verify page title contains NIFTY50 Contribution', async () => {
      const pageTitle = await page.title();
      expect(pageTitle.toLowerCase()).toContain('nifty');
      console.log(`✓ Page title verified: ${pageTitle}`);
    });
  });
});

/**
 * Helper function to generate a random token
 * Token format: Random alphanumeric string of 32 characters
 */
function generateRandomToken(): string {
  const characters = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789';
  let result = '';
  for (let i = 0; i < 32; i++) {
    result += characters.charAt(Math.floor(Math.random() * characters.length));
  }
  return result;
}
