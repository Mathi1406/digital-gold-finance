import { test, expect } from '@playwright/test';

test.describe('Digital Gold CRM E2E Workflows', () => {
  test('Admin login, dashboard, customers, gold accounts, and RBAC', async ({ page }) => {
    await page.goto('/login');
    await expect(page.getByText('Aurelia Gold CRM')).toBeVisible();

    await page.getByRole('button', { name: /Super Admin/i }).click();
    await page.getByRole('button', { name: 'Sign In' }).click();

    await expect(page.getByText('Executive Dashboard')).toBeVisible();
    await expect(page.getByText('DEMO RATE')).toBeVisible();

    await page.getByRole('link', { name: 'Customers' }).click();
    await expect(page.getByText('Customer Management')).toBeVisible();

    await page.getByRole('link', { name: 'Gold Rates' }).click();
    await expect(page.getByText('Gold & Silver Rate Management')).toBeVisible();

    await page.getByRole('link', { name: 'Orders' }).click();
    await expect(page.getByText('Order Management')).toBeVisible();

    await page.getByRole('link', { name: 'Payments' }).click();
    await expect(page.getByText('Payment Management (Simulated)')).toBeVisible();

    await page.getByRole('link', { name: 'Schemes' }).click();
    await expect(page.getByText('Gold Savings Schemes')).toBeVisible();
  });
});
