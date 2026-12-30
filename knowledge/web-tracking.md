# Web tracking guide
Owner: Web analytics team

## Why analytics and the order ledger disagree
Web analytics counts what the browser reports. The ledger counts what was sold. They differ because of repeated purchase events, test purchases, tax and shipping in the value, visitors without consent, cancelled orders and refunds. The revenue bridge measures each cause.

## Consent
When a visitor declines analytics cookies, no purchase event is sent. These orders are missing from web analytics on purpose. Do not try to recover them by other tracking.

## Repeated purchase events
If a customer reloads the thank-you page, the purchase event is sent again with the same transaction id. Fix it by sending the event once per order, from the server or with a flag in the browser.

## Tax and shipping in the purchase value
Until 12 October 2026 the purchase tag sent the full amount paid, including tax and shipping. From that date the tag sends product value only. Older web analytics revenue is too high for this reason.

## Test purchases
The staging site must not use the live analytics property. Test orders have a transaction id that starts with TEST and do not exist in the ledger.

## Which number to use for advertising
Use web analytics to compare campaigns with each other. Do not use it to report company revenue.
