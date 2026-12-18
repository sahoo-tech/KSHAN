import { test, expect } from '@playwright/test';

const SCREENSHOT_DIR = process.env.E2E_SCREENSHOT_DIR || '';

test.describe('KSHAN Full Role-Separated End-to-End Journeys', () => {
  test('All 7 Customer, Shopkeeper, Delivery, Return & Fresh-Login Journeys', async ({
    page,
    browser,
  }, testInfo) => {
    const isMobile = testInfo.project.name === 'mobile';
    const uniq = `${Date.now().toString().slice(-6)}${isMobile ? '2' : '1'}`;
    const ownerPhone = `+9198${uniq}`;
    const custPhone = `+9196${uniq}`;
    const riderPhone = `+9195${uniq}`;
    const shopName = `Annapurna ${testInfo.project.name} ${uniq}`;

    // 0. Landing 3D district overview screenshot + building click
    await page.goto('/');
    await expect(page.getByRole('heading', { name: /Commerce,\s*connected\./i })).toBeVisible();
    await page.waitForTimeout(900);
    if (SCREENSHOT_DIR) {
      await page.screenshot({
        path: `${SCREENSHOT_DIR}/landing-overview-${testInfo.project.name}.png`,
        fullPage: false,
        animations: 'disabled',
      });
    }

    // 1. Setup Rider account cleanly in separate context
    const riderCtx = await browser.newContext({ viewport: testInfo.project.use.viewport });
    const riderPage = await riderCtx.newPage();
    await riderPage.goto('/auth/register');
    await riderPage.getByLabel('Primary Role').selectOption('DELIVERY_AGENT');
    await riderPage.getByLabel('Full Name').fill(`Vikram Rider ${uniq}`);
    await riderPage.getByLabel('Phone Number').fill(riderPhone);
    await riderPage.getByLabel('Password').fill('KshanRider123!');
    await riderPage.getByRole('button', { name: /Create KSHAN Account/i }).click();
    await expect(riderPage).toHaveURL(/\/delivery/);

    // 2. Setup Shopkeeper: Register, Create Shop, Catalog Product, Register Delivery Partner
    await page.goto('/auth/register');
    await page.getByLabel('Full Name').fill(`Ramesh Owner ${uniq}`);
    await page.getByLabel('Phone Number').fill(ownerPhone);
    await page.getByLabel('Password').fill('KshanPass123!');
    await page.getByRole('button', { name: /Create KSHAN Account/i }).click();
    await expect(page).toHaveURL(/\/shop/);

    await page.getByPlaceholder('Annapurna Kirana').fill(shopName);
    await page.getByRole('button', { name: 'Create Shop', exact: true }).click();
    await expect(page.getByRole('heading', { name: shopName })).toBeVisible();

    await page.goto('/shop/catalog');
    await page.getByRole('button', { name: /New Product/i }).click();
    await page.getByPlaceholder('India Gate Basmati Rice').fill('Organic Sonamasoori Rice');
    await page.getByPlaceholder('120.00').fill('110.00');
    await page.getByPlaceholder('chawal, basmati chawal').fill('chawal');
    await page.getByRole('button', { name: 'Save Product' }).click();
    await expect(page.getByText('Organic Sonamasoori Rice')).toBeVisible();

    // Verify Hinglish resolve still works
    await page.getByPlaceholder(/do kilo basmati/i).fill('do kilo chawal dena');
    await page.getByRole('button', { name: 'Resolve' }).click();
    await expect(page.getByText('Parsed Qty: 2 kg')).toBeVisible();

    // Seed initial stock via Shop Inventory Receive
    await page.goto('/shop/inventory');
    await expect(page.getByText('Organic Sonamasoori Rice').first()).toBeVisible();
    await page.getByRole('button', { name: 'Ledger' }).first().click();
    await page.locator('input[type="number"]').first().fill('25');
    await page.getByRole('button', { name: /Commit Stock Event/i }).click();
    await expect(page.getByText(/Stock intake recorded/i)).toBeVisible();

    // Register rider in Logistics
    await page.goto('/shop/logistics');
    await page.getByPlaceholder('+919900000003').fill(riderPhone);
    await page.getByRole('button', { name: 'Register Rider' }).click();
    await expect(page.getByText(/Delivery partner registered/i)).toBeVisible();

    // 3. JOURNEY 1: New Customer discovers shop (NO UUID!), browses product detail, adds to basket
    const custCtx = await browser.newContext({ viewport: testInfo.project.use.viewport });
    const custPage = await custCtx.newPage();
    await custPage.goto('/auth/register');
    await custPage.getByLabel('Primary Role').selectOption('CUSTOMER');
    await custPage.getByLabel('Full Name').fill(`Asha Customer ${uniq}`);
    await custPage.getByLabel('Phone Number').fill(custPhone);
    await custPage.getByLabel('Password').fill('KshanCust123!');
    await custPage.getByRole('button', { name: /Create KSHAN Account/i }).click();
    await expect(custPage).toHaveURL(/\/customer/);

    // Verify Customer UI does NOT show dark Shopkeeper controls or Shop UUID prompts
    await expect(custPage.getByText('Neighbourhood Shops')).toBeVisible();
    await expect(custPage.getByText('Connect by Shop UUID')).toHaveCount(0);

    await custPage.goto('/customer/discover');
    await custPage.getByLabel('Search shops').fill(shopName);
    await expect(custPage.getByText(shopName)).toBeVisible();
    if (SCREENSHOT_DIR) {
      await custPage.screenshot({
        path: `${SCREENSHOT_DIR}/customer-discover-${testInfo.project.name}.png`,
        fullPage: false,
        animations: 'disabled',
      });
    }

    await custPage.getByText(shopName).first().click();
    await expect(custPage).toHaveURL(/\/customer\/shops\/.+/);
    await expect(custPage.getByText('Organic Sonamasoori Rice')).toBeVisible();

    // View Product Detail and add 2 units
    await custPage.getByRole('link', { name: 'Details' }).first().click();
    await expect(custPage).toHaveURL(/\/customer\/shops\/.+\/products\/.+/);
    await custPage.getByRole('button', { name: /Add to Basket/i }).click();
    await expect(custPage.getByText(/Added to your shopping basket/i)).toBeVisible();

    // Open Customer Cart (clean consumer UI — no seq_num, no SHA digest, no approve button)
    await custPage.getByRole('button', { name: /Open Basket/i }).click();
    await expect(custPage).toHaveURL(/\/customer\/cart/);
    await expect(custPage.getByText('Organic Sonamasoori Rice')).toBeVisible();
    await expect(custPage.getByText(/seq #/i)).toHaveCount(0);
    await expect(custPage.getByText(/Digest/i)).toHaveCount(0);

    if (SCREENSHOT_DIR) {
      await custPage.screenshot({
        path: `${SCREENSHOT_DIR}/customer-cart-${testInfo.project.name}.png`,
        fullPage: false,
        animations: 'disabled',
      });
    }

    // Extract txId from customer URL to coordinate live basket test
    const txId = new URL(custPage.url()).searchParams.get('tx')!;
    expect(txId).toBeTruthy();

    // 4. JOURNEY 2 & 3: Shopkeeper opens /shop/transactions, sees the customer's live basket automatically, collaborates & approves
    await page.goto('/shop/transactions');
    await expect(page.getByText(`#${txId.slice(0, 8)}`).first()).toBeVisible();
    await page.getByText(`#${txId.slice(0, 8)}`).first().click();
    await expect(page).toHaveURL(new RegExp(`/shop/transactions/${txId}`));

    // Shopkeeper approves & attests
    await page.getByRole('button', { name: /^Approve v\d+/i }).click();
    await expect(page.getByText(/Basket approved/i)).toBeVisible();
    await page.getByRole('button', { name: /Attest as SHOPKEEPER/i }).click();
    await expect(page.getByText(/SHOPKEEPER Attested/i)).toBeVisible();

    if (SCREENSHOT_DIR) {
      await page.screenshot({
        path: `${SCREENSHOT_DIR}/shop-tx-${testInfo.project.name}.png`,
        fullPage: false,
        animations: 'disabled',
      });
    }

    // Customer proceeds to consumer-friendly Checkout, confirms order, and initiates CASH payment
    await custPage.getByText(/Proceed to Checkout/i).first().click();
    await expect(custPage).toHaveURL(new RegExp(`/customer/checkout/${txId}`));
    await custPage.getByRole('button', { name: /Confirm My Order/i }).click();
    await expect(custPage.getByText(/Your order confirmation is recorded/i)).toBeVisible();

    await custPage.getByRole('button', { name: /Cash/i }).click();
    await custPage.getByRole('button', { name: /^Pay /i }).click();
    await expect(custPage.getByText(/Waiting for shopkeeper to confirm receipt of cash payment/i)).toBeVisible();

    if (SCREENSHOT_DIR) {
      await custPage.screenshot({
        path: `${SCREENSHOT_DIR}/customer-checkout-${testInfo.project.name}.png`,
        fullPage: false,
        animations: 'disabled',
      });
    }

    // 5. JOURNEY 4: Shopkeeper confirms CASH receipt (refreshes state from backend) and Commits atomically
    await page.getByRole('button', { name: /Refresh State/i }).click();
    await page.getByRole('button', { name: /Confirm CASH Received/i }).click();
    await expect(page.getByText(/CASH component confirmed by backend/i)).toBeVisible();

    await page.getByRole('button', { name: /Commit Transaction/i }).click();
    await expect(page.getByText(/Transaction COMMITTED/i)).toBeVisible();

    // Customer sees Committed Receipt on /customer/orders/:id
    await custPage.getByRole('button', { name: /^Refresh$/i }).click();
    await expect(custPage.getByText(/Order Completed & Confirmed/i)).toBeVisible();
    await custPage.getByText(/View Receipt & Delivery Status/i).first().click();
    await expect(custPage).toHaveURL(new RegExp(`/customer/orders/${txId}`));
    await expect(custPage.getByText(/Receipt \(1 item\)/i)).toBeVisible();

    // 6. JOURNEY 5: Delivery order dispatch -> Rider sees assignment automatically -> OTP Handover -> Delivered
    await page.getByRole('button', { name: /Create Delivery Order/i }).click();
    await expect(page.getByText(/Customer Handover OTP:/i)).toBeVisible();
    const otpText = await page.getByText(/Customer Handover OTP:/i).innerText();
    const otpCode = otpText.split(':').pop()!.trim();

    await page.goto('/shop/logistics');
    await page.getByText('42 Indiranagar, Bengaluru').first().click();
    await page.getByRole('button', { name: /3\. Auto-Assign Rider/i }).click();
    await expect(page.getByText('ASSIGNED', { exact: true }).first()).toBeVisible();

    // Rider refreshes /delivery, sees assignment automatically, accepts & enters OTP
    await riderPage.goto('/delivery');
    await expect(riderPage.getByText('42 Indiranagar, Bengaluru').first()).toBeVisible();
    await riderPage.getByText('42 Indiranagar, Bengaluru').first().click();
    await riderPage.getByRole('button', { name: /Accept Delivery/i }).click();
    await riderPage.getByPlaceholder(/Enter 6-digit OTP from customer/i).fill(otpCode);
    await riderPage.getByRole('button', { name: /Confirm OTP Handover/i }).click();
    await expect(riderPage.getByText(/marked delivery DELIVERED/i)).toBeVisible();

    // Customer refreshes Order Detail and sees DELIVERED
    await custPage.getByRole('button', { name: /^Refresh$/i }).click();
    await expect(custPage.getByText('DELIVERED', { exact: true }).first()).toBeVisible();

    // 7. JOURNEY 6: Customer submits Return from /customer/returns without UUID pasting -> Shopkeeper settles it
    await custPage.goto('/customer/returns');
    await custPage.getByPlaceholder(/Tell the shopkeeper what happened/i).fill('Damaged bag seal');
    await custPage.getByRole('button', { name: /Submit Return Request/i }).click();
    await expect(custPage.getByText(/Return request #/i)).toBeVisible();

    await page.goto('/shop/returns');
    await expect(page.getByText(/Damaged bag seal/i).first()).toBeVisible();
    await page.getByText(/Damaged bag seal/i).first().click();
    await page.getByRole('button', { name: /1\. Approve Return/i }).click();
    await page.getByRole('button', { name: /2\. Record Inspection/i }).click();
    await page.getByRole('button', { name: /3\. Complete Return Settlement/i }).click();
    await expect(page.getByText(/Completed · Refund:/i)).toBeVisible();

    // 8. JOURNEY 7: Returning user signs in from a brand-new clean browser context -> sees historical orders/shop immediately
    await custCtx.close();
    const freshCustCtx = await browser.newContext({ viewport: testInfo.project.use.viewport });
    const freshCustPage = await freshCustCtx.newPage();
    await freshCustPage.goto('/auth/login');
    await freshCustPage.getByLabel('Phone Number').fill(custPhone);
    await freshCustPage.getByLabel('Password').fill('KshanCust123!');
    await freshCustPage.getByRole('button', { name: /^Sign In$/i }).click();
    await expect(freshCustPage).toHaveURL(/\/customer/);

    await freshCustPage.goto('/customer/orders');
    await expect(freshCustPage.getByText(shopName).first()).toBeVisible();
    await expect(freshCustPage.getByText('DELIVERED', { exact: true }).first()).toBeVisible();
    await freshCustCtx.close();

    // Returning Shopkeeper in fresh browser context
    const freshOwnerCtx = await browser.newContext({ viewport: testInfo.project.use.viewport });
    const freshOwnerPage = await freshOwnerCtx.newPage();
    await freshOwnerPage.goto('/auth/login');
    await freshOwnerPage.getByLabel('Phone Number').fill(ownerPhone);
    await freshOwnerPage.getByLabel('Password').fill('KshanPass123!');
    await freshOwnerPage.getByRole('button', { name: /^Sign In$/i }).click();
    await expect(freshOwnerPage).toHaveURL(/\/shop/);
    await expect(freshOwnerPage.getByRole('heading', { name: shopName })).toBeVisible();
    await freshOwnerPage.goto('/shop/transactions');
    await expect(freshOwnerPage.getByText(`#${txId.slice(0, 8)}`).first()).toBeVisible();

    await freshOwnerCtx.close();
    await riderCtx.close();
  });

  test('Customer registration enforces shopkeeper route protection', async ({ page }) => {
    const custPhone = `+9197${Date.now().toString().slice(-8)}`;
    await page.goto('/auth/register');
    await page.getByLabel('Primary Role').selectOption('CUSTOMER');
    await page.getByLabel('Full Name').fill('Asha Guard');
    await page.getByLabel('Phone Number').fill(custPhone);
    await page.getByLabel('Password').fill('KshanCust123!');
    await page.getByRole('button', { name: /Create KSHAN Account/i }).click();

    await expect(page).toHaveURL(/\/customer/);
    await page.goto('/shop');
    await expect(page.getByText('Role Authorization Required')).toBeVisible();
  });
});
