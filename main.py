# Import Libraries
from flask import Flask, render_template, request, session, redirect, url_for, flash
from flask_login import UserMixin, login_user, LoginManager, current_user, logout_user,login_required
from werkzeug.security import generate_password_hash, check_password_hash
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import Integer, String, ForeignKey , UniqueConstraint, select , delete
import csv
import os
from dotenv import load_dotenv
import stripe
from decimal import Decimal

# Load environment variables from the .env file.
load_dotenv()
# Configure the Stripe client using the secret API key stored in the environment.
stripe_api_key = os.environ.get('STRIPE_KEY')
client = stripe.StripeClient(stripe_api_key)

# Define the base URL used in Stripe's success and cancellation redirects.
DOMAIN = 'http://localhost:5000'

# Define the CSV file used as the initial source of product data.
filename="Products.csv"

# Read the product data from the CSV file.
csv_products = []
with open(filename, "r", encoding="utf-8-sig", newline="") as f:
    dict_reader = csv.DictReader(f)

    for row in dict_reader:
        # Convert the CSV price to Decimal to avoid floating-point rounding errors.
        price = Decimal(row["Price"].replace("$", "").replace(",", "."))
        row["Price"] = price

        # Convert the stock quantity to an integer.
        row["Stock"] = int(row["Stock"])

        csv_products.append(row)

# Create and configure the Flask application.
app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('FLASK_KEY')

# # Define the SQLAlchemy base class.
class Base(DeclarativeBase):
    pass

# Configure the database connection.
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get("DB_URI", "sqlite:///store.db")
# Initialize SQLAlchemy and connect it to the Flask application.
db = SQLAlchemy(model_class=Base)
db.init_app(app)

# Create a User table for all your registered users.
class User(db.Model,UserMixin):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(100), unique=True)
    password: Mapped[str] = mapped_column(String(100))
    name: Mapped[str] = mapped_column(String(1000))

# Define the database model for products.
class Products(db.Model):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    product_type: Mapped[str] = mapped_column(String(100), nullable=False)
    price: Mapped[int] = mapped_column(Integer, nullable=False)
    image: Mapped[str] = mapped_column(String(255), nullable=False)
    stock: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str] = mapped_column(String(1000), nullable=False)

# Define the database model for cart items belonging to registered users.
class CartItem(db.Model):
    __tablename__ = "cart_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id"),
        nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    # Prevent the same user from having multiple cart rows for the same product.
    __table_args__ = (
        UniqueConstraint("user_id", "product_id"),)

# Define the database model for customer orders.
class Orders(db.Model):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False
    )
    full_name: Mapped[str] = mapped_column(String(100), nullable=False)
    address: Mapped[str] = mapped_column(String(200), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    postal_code: Mapped[str] = mapped_column(String(30), nullable=False)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    country: Mapped[str] = mapped_column(String(100), nullable=False)

    # Store all monetary amounts as integer cents rather than floating-point values.
    subtotal: Mapped[int] = mapped_column(Integer, nullable=False)
    shipping: Mapped[int] = mapped_column(Integer, nullable=False)
    total: Mapped[int] = mapped_column(Integer, nullable=False)

    # A new order is pending until Stripe confirms that the payment was completed.
    status: Mapped[str] = mapped_column(
        String(30),
        default="Pending",
        nullable=False
    )

    # This value is initially empty because the Stripe Checkout Session is created later.
    stripe_session_id: Mapped[str | None] = mapped_column(
        String(255),
        unique=True,
        nullable=True
    )

# Define the database model for the individual products included in an order.
class OrderItems(db.Model):
    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.id"),
        nullable=False
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id"),
        nullable=False
    )
    product_name: Mapped[str] = mapped_column(String(150), nullable=False)

    # Save the unit price at the time of purchase, in cents.
    unit_price: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)

# Create the database tables and import the CSV products if the products table is empty.
with app.app_context():
    db.create_all()

    # Check whether products have already been imported.
    existing_products = db.session.execute(
        select(Products.id).limit(1)
    ).first()

    # Import the CSV data only when the products table does not contain any records.
    if existing_products is None:
        for row in csv_products:
            new_product = Products(
                name=row["Product Name"],
                product_type=row["Product type"],
                description=row["Description"],
                price=int(row["Price"] * 100),
                image=row["Product Image"],
                stock=row["Stock"]
            )

            db.session.add(new_product)

        # Save all imported products to the database.
        db.session.commit()

# Configure Flask-Login.
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Countries options for checkout
countries = [
    "Albania",
    "Andorra",
    "Armenia",
    "Austria",
    "Azerbaijan",
    "Belarus",
    "Belgium",
    "Bosnia and Herzegovina",
    "Bulgaria",
    "Croatia",
    "Cyprus",
    "Czechia",
    "Denmark",
    "Estonia",
    "Finland",
    "France",
    "Georgia",
    "Germany",
    "Greece",
    "Hungary",
    "Iceland",
    "Ireland",
    "Italy",
    "Kazakhstan",
    "Kosovo",
    "Latvia",
    "Liechtenstein",
    "Lithuania",
    "Luxembourg",
    "Malta",
    "Moldova",
    "Monaco",
    "Montenegro",
    "Netherlands",
    "North Macedonia",
    "Norway",
    "Poland",
    "Portugal",
    "Romania",
    "Russia",
    "San Marino",
    "Serbia",
    "Slovakia",
    "Slovenia",
    "Spain",
    "Sweden",
    "Switzerland",
    "Turkey",
    "Ukraine",
    "United Kingdom",
    "Vatican City"
]

# Convert a database product into the dictionary format currently used by the HTML templates.
def product_to_template(product):
    return {
        "id": product.id,
        "Product Name": product.name,
        "Product type": product.product_type,
        "Price": product.price / 100,
        "Product Image": product.image,
        "Stock": product.stock,
        "Description": product.description,
    }

# Return all products from the database in the format expected by the templates.
def get_all_products():
    result = db.session.execute(
        select(Products).order_by(Products.id)
    )
    database_products = result.scalars().all()

    return [product_to_template(product) for product in database_products]

# Function to get the cart data
def get_cart_data():

    # Create a common list for cart products
    cart_products = []

    # Create a list to store products with insufficient stock
    stock_issues = []

    if current_user.is_authenticated:

        # Get the logged-in user's cart from the database
        result = db.session.execute(
            db.select(CartItem).where(
                CartItem.user_id == current_user.id))

        cart_items = result.scalars().all()

        # Retrieve each product and add it to the common cart structure.
        for item in cart_items:
            product = db.session.get(Products, item.product_id)

            if product is not None:
                cart_products.append({
                    "product_id": product.id,
                    "product": product_to_template(product),
                    "quantity": item.quantity})

    else:
        # Initialize the guest cart if it does not exist
        if 'cart' not in session:
            session['cart'] = {}

        # Retrieve each product stored in the guest session.
        for product_id, quantity in session["cart"].items():
            product = db.session.get(Products, int(product_id))

            if product is not None:
                cart_products.append({
                    "product_id": product.id,
                    "product": product_to_template(product),
                    "quantity": quantity})

    # Calculate the total number of items
    cart_count = sum(
        item["quantity"] for item in cart_products)

    # Calculate the cart subtotal
    subtotal = sum(
        item["quantity"] * item["product"]["Price"]
        for item in cart_products)

    # Check whether the requested quantities are available
    for item in cart_products:
        product = item["product"]
        quantity = item["quantity"]

        if quantity > product["Stock"]:
            stock_issues.append({
                "product_name": product["Product Name"],
                "requested": quantity,
                "available": product["Stock"]})

    # Calculate the shipping cost
    if subtotal == 0 or subtotal >= 75:
        shipping = 0
    else:
        shipping = 5

    # Calculate the final total
    total = subtotal + shipping

    return (
        cart_products,
        cart_count,
        subtotal,
        shipping,
        total,
        stock_issues)

# Load a user from the database when Flask-Login restores a user's session.
@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

# Display the homepage and all available products.
@app.route('/')
def home():
    # Retrieve the product list and the current cart information.
    products = get_all_products()
    cart_products, cart_count, subtotal, shipping, total, stock_issues = get_cart_data()

    return render_template(
        "index.html",
        products=products,
        cart_products=cart_products,
        cart_count=cart_count,
        subtotal=subtotal,
        shipping=shipping,
        total=total,
        stock_issues=stock_issues
    )

# Add one unit of a product to the current user's cart.
@app.route('/add_to_cart', methods=['POST'])
def add_to_cart():
    # Get the product ID from the submitted form
    product_id = int(request.form.get("product_id"))

    # Retrieve the selected product from the database.
    product = db.session.get(Products, product_id) if product_id else None

    # Stop if the submitted product ID does not exist.
    if product is None:
        flash("The selected product could not be found.")
        return redirect(url_for("home"))

    if current_user.is_authenticated:
        # Find the selected product in the logged-in user's cart.
        result = db.session.execute(
            select(CartItem).where(
                CartItem.user_id == current_user.id,
                CartItem.product_id == product_id
            )
        )
        cart_item = result.scalar_one_or_none()

        # Get the current quantity of this product in the user's cart.
        current_quantity = cart_item.quantity if cart_item else 0

        # Add the product only if the requested quantity does not exceed stock.
        if current_quantity + 1 <= product.stock:
            if cart_item:
                # Increase the quantity of the existing cart item.
                cart_item.quantity += 1
            else:
                # Create a new cart item for this user and product.
                new_item = CartItem(
                    user_id=current_user.id,
                    product_id=product_id,
                    quantity=1
                )
                db.session.add(new_item)

            # Save the cart changes to the database.
            db.session.commit()
        else:
            # Notify the user when there is not enough stock.
            flash("Sorry, there is not enough stock available.")

    else:
        # Initialize the guest cart if it does not exist.
        if "cart" not in session:
            session["cart"] = {}

        # Use the product ID as the key in the guest cart dictionary.
        cart_id = str(product_id)

        # Get the current quantity of this product in the guest cart.
        current_quantity = session["cart"].get(cart_id, 0)

        # Add the product only if the requested quantity does not exceed stock.
        if current_quantity + 1 <= product.stock:
            session["cart"][cart_id] = current_quantity + 1

            # Tell Flask that the session dictionary has been modified.
            session.modified = True
        else:
            # Notify the guest when there is not enough stock.
            flash("Sorry, there is not enough stock available.")

    return redirect(url_for("home"))

# Display the login page and authenticate existing users.
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        # Retrieve the submitted login credentials.
        email = request.form.get("email")
        password = request.form.get("password")

        # Find the user account associated with the submitted email address.
        result = db.session.execute(
            db.select(User).where(User.email == email))
        existing_user = result.scalar_one_or_none()

        # Verify the password and log the user in when the credentials are correct.
        if existing_user and check_password_hash(existing_user.password, password):
            login_user(existing_user)
            return redirect(url_for('home'))

        # Display an error message when the credentials are invalid.
        flash("We couldn't sign you in. Please check your credentials and try again.")

    cart_products, cart_count, subtotal, shipping, total, stock_issues = get_cart_data()

    return render_template(
        "login.html",
        cart_products=cart_products,
        cart_count=cart_count,
        subtotal=subtotal)


# Display the checkout page for authenticated users.
@app.route("/checkout")
@login_required
def checkout():
    # Retrieve the current cart contents and totals.
    cart_products, cart_count, subtotal, shipping, total, stock_issues = get_cart_data()

    if not cart_products:
        flash("Your cart is empty.")
        return redirect(url_for('cart'))

    return render_template(
        "checkout.html",
        cart_products=cart_products,
        cart_count=cart_count,
        subtotal=subtotal,
        shipping=shipping,
        total=total,
        stock_issues=stock_issues,
        countries=countries
    )

# Register a new user account.
@app.route('/register',methods=['GET','POST'])
def register():

    if request.method == 'POST':
        # Retrieve the registration details submitted by the user.
        name = request.form.get("name")
        email = request.form.get("email")
        password = request.form.get("password")

        # Check whether an account already exists with this email address.
        result = db.session.execute(db.select(User).where(User.email == email))
        existing_user = result.scalar_one_or_none()
        # Redirect existing users to the login page.
        if existing_user:
            flash("You've already signed up with that email, log in instead!")
            return redirect(url_for('login'))

        # Hash the password before storing it in the database.
        else:
            hashed_password = generate_password_hash(password, method='pbkdf2:sha256', salt_length=8)
            # Create the new user record.
            new_user = User(
                email=email,
                password=hashed_password,
                name=name)

            # Save the new account and log the user in.
            db.session.add(new_user)
            db.session.commit()
            login_user(new_user)
            return redirect(url_for('home'))


    return render_template("register.html")

# Display the individual product page.
@app.route('/product/<int:product_id>')
def product_detail(product_id):

    # Find the product using its ID.
    product = db.session.get(Products, product_id)

    # Check whether the product exists.
    if product is None:
        flash("Product not found.")
        return redirect(url_for("home"))

    # Convert the database object into a dictionary for the template.
    product = product_to_template(product)

    # Get the cart information.
    cart_products, cart_count, subtotal, shipping, total, stock_issues = get_cart_data()

    return render_template(
        "product.html",
        product=product,
        cart_products=cart_products,
        cart_count=cart_count,
        subtotal=subtotal
    )

# Display the current cart.
@app.route('/cart')
def cart():
    # Retrieve the cart contents and calculated totals.
    cart_products, cart_count, subtotal, shipping, total, stock_issues = get_cart_data()

    return render_template(
        "cart.html",
        cart_products=cart_products,
        cart_count=cart_count,
        subtotal=subtotal,
        shipping=shipping,
        total=total,
        stock_issues=stock_issues

    )

# Remove a product from the shopping cart.
@app.route('/remove_from_cart', methods=['POST'])
def remove_from_cart():
    product_id = request.form.get('product_id', type=int)

    if product_id is None:
        flash("Invalid product.")
        return redirect(url_for('cart'))

    if current_user.is_authenticated:
        # Remove the product from the logged-in user's database cart.
        cart_item = db.session.execute(
            select(CartItem).where(
                CartItem.user_id == current_user.id,
                CartItem.product_id == product_id
            )
        ).scalar_one_or_none()

        if cart_item:
            db.session.delete(cart_item)
            db.session.commit()

    else:
        # Remove the product from the guest session cart.
        cart = session.get('cart', {})
        cart.pop(str(product_id), None)
        session['cart'] = cart
        session.modified = True

    return redirect(url_for('cart'))

# Update the quantity of a product in the shopping cart.
@app.route('/update-cart', methods=['POST'])
def update_cart():
    product_id = request.form.get('product_id', type=int)
    product_quantity = request.form.get('product_quantity', type=int)

    if product_id is None:
        flash("Invalid product.")
        return redirect(url_for('cart'))

    if product_quantity not in (1, -1):
        flash("Invalid quantity.")
        return redirect(url_for('cart'))

    # Retrieve the product and its available stock.
    product = db.session.get(Products, product_id)

    if product is None:
        flash("Product not found.")
        return redirect(url_for('cart'))

    if current_user.is_authenticated:
        cart_item = db.session.execute(
            select(CartItem).where(
                CartItem.user_id == current_user.id,
                CartItem.product_id == product_id
            )
        ).scalar_one_or_none()

        if cart_item:
            new_quantity = cart_item.quantity + product_quantity

            if new_quantity < 1:
                flash("Minimum quantity is 1.")
            elif new_quantity > product.stock:
                flash("Not enough stock available.")
            else:
                cart_item.quantity = new_quantity
                db.session.commit()

    else:
        cart = session.get('cart', {})
        product_key = str(product_id)

        if product_key in cart:
            new_quantity = cart[product_key] + product_quantity

            if new_quantity < 1:
                flash("Minimum quantity is 1.")
            elif new_quantity > product.stock:
                flash("Not enough stock available.")
            else:
                cart[product_key] = new_quantity

            session['cart'] = cart

    return redirect(url_for('cart'))

# Log out the currently authenticated user.
@app.route('/logout',methods=['POST'])
@login_required
def logout():
    logout_user()
    return redirect(url_for('home'))

# Create a Stripe Checkout Session and save the corresponding order.
@app.route('/create-checkout-session', methods=['POST'])
@login_required
def create_checkout_session():
    # Retrieve the shipping details submitted through the checkout form.
    full_name = request.form.get("full_name")
    address = request.form.get("address")
    city = request.form.get("city")
    postal_code = request.form.get("postal_code")
    phone = request.form.get("phone")
    country = request.form.get("country")

    # Retrieve the latest cart data and check product availability.
    cart_products, cart_count, subtotal, shipping, total, stock_issues = get_cart_data()

    # Prevent checkout if the cart is empty
    if not cart_products:
        flash("Your cart is empty.")
        return redirect(url_for('cart'))

    # Prevent checkout when one or more products have insufficient stock.
    if stock_issues:
        for item in stock_issues:
            flash(
                f"Not enough stock for {item['product_name']}. "
                f"Requested: {item['requested']}, "
                f"available: {item['available']}."
            )

        return redirect(url_for('cart'))

    # Create the list of product line items required by Stripe.
    line_items = []

    for item in cart_products:
        product = item["product"]

        line_items.append({
            "price_data": {
                "currency": "usd",
                "product_data": {
                    "name": product["Product Name"]
                },
                "unit_amount": int(
                    Decimal(str(product["Price"])) * 100
                )
            },
            "quantity": item["quantity"]})

    # Add shipping as a separate Stripe line item when shipping is not free.
    if shipping > 0:
        line_items.append({
            "price_data": {
                "currency": "usd",
                "product_data": {
                    "name": "Shipping"
                },
                "unit_amount": int(
                    Decimal(str(shipping)) * 100
                )
            },
            "quantity": 1
        })

    # Convert the order totals from dollars to cents before saving them.
    subtotal_in_cents = int(Decimal(str(subtotal)) * 100)
    shipping_in_cents = int(Decimal(str(shipping)) * 100)
    total_in_cents = int(Decimal(str(total)) * 100)

    # Create the order before redirecting the customer to Stripe.
    new_order = Orders(
        user_id = current_user.id,
        full_name = full_name,
        address = address,
        city = city,
        postal_code = postal_code,
        phone = phone,
        country = country,
        subtotal = subtotal_in_cents,
        shipping = shipping_in_cents,
        total = total_in_cents
    )

    # Save the order to generate its database ID.
    db.session.add(new_order)
    db.session.commit()

    # Save a snapshot of every product included in this order.
    for item in cart_products:
        new_order_item = OrderItems(
            order_id = new_order.id,
            product_id = item["product_id"],
            product_name = item["product"]["Product Name"],
            unit_price=int(Decimal(str(item["product"]["Price"])) * 100),
            quantity = item["quantity"])

        db.session.add(new_order_item)

    # Save all order items before creating the Stripe Checkout Session.
    db.session.commit()


    try:
        # Create a Stripe Checkout session
        checkout_session = client.v1.checkout.sessions.create(params={
            'line_items': line_items,
            'mode': 'payment',
            'success_url': DOMAIN + url_for('success') + '?session_id={CHECKOUT_SESSION_ID}',
            'cancel_url': DOMAIN + url_for('cart')})

    except Exception as e:
        # Mark the order as failed if Stripe cannot create the Checkout Session.
        new_order.status = "Payment Failed"
        db.session.commit()

        flash("Something went wrong. Please try again.")
        return redirect(url_for("checkout"))

    # Store the Stripe Session ID so the payment can be matched to this order.
    new_order.stripe_session_id = checkout_session.id
    db.session.commit()

    # Redirect the customer to Stripe Checkout
    return redirect(checkout_session.url, code=303)

@app.route('/success')
@login_required
def success():
    # Retrieve the Checkout Session ID supplied by Stripe in the return URL.
    session_id = request.args.get("session_id")

    # Reject requests that do not contain a Checkout Session ID.
    if not session_id:
        flash("The payment session could not be found.")
        return redirect(url_for("cart"))

    try:
        # Retrieve the Checkout Session directly from Stripe.
        checkout_session = client.v1.checkout.sessions.retrieve(session_id)
    except Exception:
        # Log the error without exposing technical details to the customer.
        app.logger.exception("Could not retrieve the Stripe Checkout Session.")
        flash("We couldn't verify your payment. Please contact us if you were charged.")
        return redirect(url_for("cart"))

    # Continue only when Stripe confirms that the payment has been completed.
    if checkout_session.payment_status != "paid":
        flash("Your payment has not been completed.")
        return redirect(url_for("cart"))

    # Find the order associated with this Stripe Session and current user.
    result = db.session.execute(
        select(Orders).where(
            Orders.stripe_session_id == session_id,
            Orders.user_id == current_user.id
        )
    )
    order = result.scalar_one_or_none()

    # Reject the request if the session does not belong to one of this user's orders.
    if order is None:
        flash("We couldn't find an order associated with this payment.")
        return redirect(url_for("cart"))

    # Retrieve all products included in this order.
    result = db.session.execute(
        select(OrderItems).where(OrderItems.order_id == order.id)
    )
    order_items = result.scalars().all()

    # Process the order only once to avoid deducting stock again on page refresh.
    if order.status != "Paid":
        for item in order_items:
            product = db.session.get(Products, item.product_id)

            if product is not None:
                product.stock -= item.quantity

        order.status = "Paid"

        db.session.execute(
            delete(CartItem).where(CartItem.user_id == order.user_id)
        )

        db.session.commit()

    # Display the confirmation page to the customer.
    return render_template("success.html",
                                            order=order,
                                            order_items=order_items)

#Run the Flask development server
if __name__ == '__main__':
    app.run(debug=True)