# ENCHANTED SHELVES

An online bookstore built with **Python, Flask, SQLAlchemy and Stripe**. The application allows users to browse books, manage their shopping carts, create accounts and complete purchases through Stripe Checkout.

## Screenshots

### Home Page

![Main Page](screenshots/main_page1.png)

![Main Page - Products](screenshots/main_page2.png)

### Shopping Cart Dropdown

![Shopping Cart Dropdown](screenshots/main_page_cart_drop.png)

### Shopping Cart

![Shopping Cart](screenshots/shopping_cart.png)

### Checkout

![Checkout](screenshots/checkout.png)

### Payment

![Stripe Test Payment](screenshots/pay_test.png)

### Order Confirmation

![Order Confirmation](screenshots/order_confirmation.png)

## Features

- **Product Catalog:** Browse available books and view individual product details.
- **User Authentication:** Register, log in and log out securely using password hashing.
- **Shopping Cart:** Add products, update quantities and remove items.
- **Persistent Cart:** Store shopping cart contents in the database for authenticated users and in the session for guest users.
- **Stock Management:** Check product availability and update stock after successful payments.
- **Checkout:** Collect customer and shipping information.
- **Stripe Integration:** Process payments through Stripe Checkout.
- **Order Management:** Save orders and their individual items in the database.
- **Shipping Calculation:** Free shipping on orders of 75 or more; otherwise, a $5 shipping fee applies.
- **Order Confirmation:** Display order details after successful payment verification.

## Technologies Used

- Python
- Flask
- Flask-Login
- Flask-SQLAlchemy
- SQLAlchemy
- SQLite
- HTML5
- Stripe API
- python-dotenv

## Project Structure

```text
eCommerce_Website/
│
├── main.py
├── Products.csv
├── requirements.txt
├── .gitignore
│
├── instance/
│   └── store.db
│
├── static/
│   ├── css/
│   │   └── style.css
│   ├── js/
│   │   └── store.js
│   └── images/
│       └── favicon.png
│
├── templates/
│   ├── index.html
│   ├── product.html
│   ├── login.html
│   ├── register.html
│   ├── cart.html
│   ├── checkout.html
│   └── success.html
│
└── screenshots/
    ├── main_page1.png
    ├── main_page2.png
    ├── main_page_cart_drop.png
    ├── shopping_cart.png
    ├── checkout.png
    ├── pay_test.png
    └── order_confirmartion.png
```



## Stripe Test Payments

The application uses Stripe Checkout in test mode.

You can use the following Stripe test card to simulate a successful payment:

| Field | Test Value |
|---|---|
| Card Number | 4242 4242 4242 4242 |
| Expiration Date | Any future date |
| CVC | Any 3 digits |
| ZIP Code | Any valid postal code |

No real payment is made when using Stripe test mode.

## Future Improvements

The following improvements are planned to strengthen the application's security and payment reliability:

- **CSRF Protection:** Implement Cross-Site Request Forgery protection for forms and state-changing requests, for example by integrating Flask-WTF and CSRF tokens.
- **Stripe Webhooks:** Implement a Stripe webhook endpoint to receive and verify payment events directly from Stripe. This will allow order payment confirmation and stock updates to happen server-side, independently of the customer's redirect back to the success page.
- **Improved Error Handling:** Add more comprehensive validation and error handling throughout the application.
- **Order History:** Allow registered users to view their previous orders.
- **Administrative Features:** Add product and inventory management functionality.

## Author

Developed as a personal Python and Flask learning project.