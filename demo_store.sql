-- Fictional store snapshot. Relative dates keep the delivery examples useful.
CREATE TABLE customers (
    customer_id TEXT PRIMARY KEY, first_name TEXT, city TEXT,
    membership TEXT, reward_points INTEGER
);
INSERT INTO customers VALUES
    ('C001', 'Asha', 'Pune', 'Gold', 420),
    ('C002', 'Kabir', 'Jaipur', 'Standard', 85);

CREATE TABLE orders (
    order_id TEXT PRIMARY KEY, customer_id TEXT REFERENCES customers,
    item TEXT, total_inr INTEGER, ordered_on TEXT, status TEXT,
    carrier TEXT, tracking_number TEXT, estimated_delivery TEXT, delivered_on TEXT,
    payment_method TEXT, payment_status TEXT, invoice_id TEXT,
    return_status TEXT, refund_status TEXT, refund_inr INTEGER
);
INSERT INTO orders VALUES
    ('ORD-1001', 'C001', 'Wireless headphones', 2499, date('now','-2 days'), 'In transit',
     'SwiftParcel', 'SP-88241', date('now','+2 days'), NULL,
     'UPI', 'Paid', 'INV-1001', NULL, NULL, NULL),
    ('ORD-1002', 'C001', 'Running shoes', 1899, date('now','-8 days'), 'Delivered',
     'SwiftParcel', 'SP-87123', NULL, date('now','-5 days'),
     'Card', 'Paid', 'INV-1002', NULL, NULL, NULL),
    ('ORD-1003', 'C001', 'Canvas backpack', 1299, date('now','-16 days'), 'Returned',
     'SwiftParcel', 'SP-85010', NULL, date('now','-12 days'),
     'UPI', 'Paid', 'INV-1003', 'Received and approved', 'Processing', 1299),
    ('ORD-1004', 'C001', 'USB-C charger', 799, date('now'), 'Processing',
     NULL, NULL, NULL, NULL, 'Card', 'Paid', 'INV-1004', NULL, NULL, NULL),
    ('ORD-2001', 'C002', 'Mechanical keyboard', 3499, date('now','-35 days'), 'Delivered',
     'QuickShip', 'QS-27510', NULL, date('now','-31 days'),
     'Card', 'Paid', 'INV-2001', NULL, NULL, NULL),
    ('ORD-2002', 'C002', 'Desk lamp', 999, date('now','-7 days'), 'Cancelled',
     NULL, NULL, NULL, NULL, 'UPI', 'Refunded', 'INV-2002', NULL, 'Completed', 999),
    ('ORD-2003', 'C002', 'Laptop stand', 1499, date('now','-1 day'), 'Payment pending',
     NULL, NULL, NULL, NULL, 'UPI', 'Failed', NULL, NULL, NULL, NULL);

CREATE TABLE tickets (
    ticket_id TEXT PRIMARY KEY, customer_id TEXT REFERENCES customers,
    order_id TEXT REFERENCES orders, issue TEXT, status TEXT, latest_update TEXT
);
INSERT INTO tickets VALUES
    ('T-501', 'C001', 'ORD-1003', 'Refund pending', 'Open', 'Return verified. Refund initiated to UPI.'),
    ('T-502', 'C002', 'ORD-2001', 'Faulty key', 'Awaiting customer', 'Attach a photo in Help > My cases.');

CREATE TABLE policies (topic TEXT PRIMARY KEY, guidance TEXT);
INSERT INTO policies VALUES
    ('shipping', 'Standard delivery takes 3-5 business days. Shipping is free from INR 999, otherwise INR 49. Track under My orders > Track.'),
    ('returns', 'Unused items in original packaging qualify for return or exchange up to 14 calendar days after delivery. Choose My orders > Return or exchange. Exchanges depend on stock.'),
    ('refunds', 'After approval, refunds take 5-7 business days to reach the original payment method. Contact support with the order number if overdue.'),
    ('changes', 'Cancel or change the shipping address under My orders > Manage only while status is Processing. After dispatch, check the return policy.'),
    ('payments', 'We accept UPI and cards. For a failed payment, check your bank before retrying under My orders > Pay. Report duplicate or unexpected charges to support.'),
    ('invoices', 'Download the invoice for a paid order under My orders > Order details > Invoice.'),
    ('issues', 'Report damaged, wrong or missing items in Help > Order issues within 48 hours of delivery. Attach photos if applicable. For a late or lost parcel, contact support with the tracking number.'),
    ('account', 'Manage saved addresses in Account > Addresses. Use Forgot password on the sign-in page for a reset. Never share passwords or verification codes.'),
    ('rewards', 'Every 100 points gives INR 10 off at checkout. Enter one valid coupon under Apply code before payment.'),
    ('warranty', 'Electronics have a 12-month warranty against manufacturing defects. Submit your invoice under Help > Warranty.'),
    ('support', 'Choose Help > Contact support to request a human agent. Check existing cases in Help > My cases.');
