from datetime import date, datetime, timedelta
from decimal import Decimal
import csv
import io
import json
import os
import random
import secrets
from urllib.parse import quote
from urllib.request import Request, urlopen

from flask import (
    Flask,
    Response,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func, inspect, or_, text
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename


STORE_PROFILES = {
    "dadlo": {
        "software_name": "Jonam Software",
        "name": "Dadlo Fashion Retial Pvt ltd",
        "gstin": "29ABCDE1234F1Z5",
        "address": "Local Offline Store, India",
        "location": "Bangalore, Karnataka",
        "phone": "+91 98765 43210",
        "logo": "images/dadlo-fashion-transparent.png",
        "database": "retail_erp.db",
    },
    "safa": {
        "software_name": "Jonam Software",
        "name": "Safa Clothing",
        "gstin": "29DRCPB7463L1ZE",
        "address": "Ground Floor, 302/27, Chunchaghatta Main Road, Near S.M. School, Yelachenahalli, Bengaluru Urban, Karnataka - 560078",
        "location": "Bangalore, Karnataka",
        "phone": "",
        "logo": "images/safa-clothing-logo-white.png",
        "database": "safa_clothing.db",
    },
}
STORE_PROFILE = os.environ.get("STORE_PROFILE", "dadlo").lower()
STORE = STORE_PROFILES.get(STORE_PROFILE, STORE_PROFILES["dadlo"])

APPAREL_CATEGORIES = [
    "General", "Denim", "Shirt", "T-Shirt", "Trouser", "Jeans", "Jacket",
    "Kurti", "Dress", "Top", "Skirt", "Leggings", "Palazzo", "Shorts",
    "Ethnic Wear", "Kids Wear", "Accessories", "Footwear",
]
MENS_INVENTORY_CATEGORIES = [
    "General", "Denim", "Shirt", "T-Shirt", "Trouser", "Jeans", "Jacket",
    "Shorts", "Ethnic Wear", "Accessories", "Footwear",
]
HIDDEN_DEMO_CATEGORIES = ["Kurti", "Dress", "Top", "Skirt", "Leggings", "Palazzo", "Kids Wear"]
SIZE_OPTIONS = ["XS", "S", "M", "L", "XL", "XXL", "3XL", "28", "30", "32", "34", "36", "38", "40", "42", "Free Size"]
COLOR_OPTIONS = ["Black", "White", "Blue", "Navy", "Grey", "Beige", "Brown", "Green", "Olive", "Red", "Maroon", "Pink", "Purple", "Yellow", "Orange", "Multi"]
ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}
COUNTRY_PHONE_OPTIONS = [
    {"name": "India", "code": "+91"},
    {"name": "United Arab Emirates", "code": "+971"},
    {"name": "Saudi Arabia", "code": "+966"},
    {"name": "Qatar", "code": "+974"},
    {"name": "Kuwait", "code": "+965"},
    {"name": "Oman", "code": "+968"},
    {"name": "Bahrain", "code": "+973"},
    {"name": "United States", "code": "+1"},
    {"name": "Canada", "code": "+1"},
    {"name": "United Kingdom", "code": "+44"},
    {"name": "Australia", "code": "+61"},
    {"name": "New Zealand", "code": "+64"},
    {"name": "Singapore", "code": "+65"},
    {"name": "Malaysia", "code": "+60"},
    {"name": "Indonesia", "code": "+62"},
    {"name": "Thailand", "code": "+66"},
    {"name": "Sri Lanka", "code": "+94"},
    {"name": "Bangladesh", "code": "+880"},
    {"name": "Nepal", "code": "+977"},
    {"name": "Pakistan", "code": "+92"},
    {"name": "South Africa", "code": "+27"},
    {"name": "Kenya", "code": "+254"},
    {"name": "Germany", "code": "+49"},
    {"name": "France", "code": "+33"},
    {"name": "Italy", "code": "+39"},
    {"name": "Spain", "code": "+34"},
    {"name": "Netherlands", "code": "+31"},
    {"name": "China", "code": "+86"},
    {"name": "Japan", "code": "+81"},
    {"name": "South Korea", "code": "+82"},
]
STORE_FEATURE_GROUPS = [
    {
        "title": "POS & Billing",
        "description": "Control the billing counter features visible to staff.",
        "items": [
            ("pos_enabled", "Enable POS Billing", True),
            ("returns_enabled", "Enable Refunds and Exchanges", True),
            ("hold_bills_enabled", "Enable Held Bills", True),
            ("quotation_enabled", "Enable Quotations", True),
            ("reprint_enabled", "Enable Bill Reprint", True),
            ("barcode_labels_enabled", "Enable Barcode Label Printing", True),
        ],
    },
    {
        "title": "Masters",
        "description": "Control master data screens used by admin staff.",
        "items": [
            ("inventory_enabled", "Enable Inventory / Products", True),
            ("customers_enabled", "Enable Customers", True),
            ("vendors_enabled", "Enable Vendors", True),
            ("staff_management_enabled", "Enable Staff Accounts", True),
        ],
    },
    {
        "title": "Finance & Compliance",
        "description": "Control money, GST, and reporting sections.",
        "items": [
            ("session_controls_enabled", "Require Opening and Closing Cash Sessions", True),
            ("petty_cash_enabled", "Enable Petty Cash / Safe Drop", True),
            ("customer_advances_enabled", "Enable Customer Advance Notes", True),
            ("campaigns_enabled", "Enable Coupons / Campaigns", True),
            ("gst_returns_enabled", "Enable GST Returns", True),
            ("sales_analysis_enabled", "Enable Sales Analysis", True),
            ("stock_history_enabled", "Enable Stock History", True),
        ],
    },
    {
        "title": "Online Add-ons",
        "description": "Internet based options. Normal billing works without these.",
        "items": [
            ("music_enabled", "Enable Store Music", True),
        ],
    },
]

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "offline-retail-pos-dev-key")
database_url = os.environ.get("DATABASE_URL")
if database_url:
    # Cloud hosts commonly provide the legacy postgres:// scheme.
    if database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql://", 1)
    app.config["SQLALCHEMY_DATABASE_URI"] = database_url
else:
    app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{STORE['database']}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["PRODUCT_UPLOAD_FOLDER"] = os.path.join(app.root_path, "static", "uploads", "products")

db = SQLAlchemy(app)


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(120), nullable=True)
    employee_id = db.Column(db.String(50), nullable=True)
    phone = db.Column(db.String(30), nullable=True)
    email = db.Column(db.String(120), nullable=True)
    role = db.Column(db.String(20), nullable=False, default="cashier")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class Vendor(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(140), nullable=False, index=True)
    gst_number = db.Column(db.String(30), nullable=True)
    phone = db.Column(db.String(30), nullable=True)
    email = db.Column(db.String(120), nullable=True)
    address = db.Column(db.String(255), nullable=True)
    state = db.Column(db.String(80), nullable=True)
    pan_number = db.Column(db.String(30), nullable=True)
    bank_details = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    products = db.relationship("Product", back_populates="vendor")


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, index=True)
    article_code = db.Column(db.String(80), nullable=False, index=True)
    size = db.Column(db.String(30), nullable=False)
    color = db.Column(db.String(50), nullable=False)
    category = db.Column(db.String(80), nullable=False, default="General", index=True)
    cost_price = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    selling_price = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    stock_level = db.Column(db.Integer, nullable=False, default=0)
    barcode = db.Column(db.String(80), unique=True, nullable=True, index=True)
    gst_rate = db.Column(db.Numeric(5, 2), nullable=False, default=5)
    hsn_code = db.Column(db.String(30), nullable=True)
    low_stock_level = db.Column(db.Integer, nullable=False, default=5)
    image_url = db.Column(db.String(255), nullable=True)
    vendor_id = db.Column(db.Integer, db.ForeignKey("vendor.id"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    vendor = db.relationship("Vendor", back_populates="products")
    sale_items = db.relationship("SaleItem", back_populates="product")
    movements = db.relationship("InventoryMovement", back_populates="product")

    @property
    def display_name(self):
        return f"{self.name} / {self.article_code} / {self.size} / {self.color}"

    @property
    def margin_amount(self):
        return money(self.selling_price) - money(self.cost_price)

    @property
    def margin_percent(self):
        if money(self.selling_price) == 0:
            return Decimal("0.00")
        return money(self.margin_amount * 100 / money(self.selling_price))


class Customer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(20), unique=True, nullable=False, index=True)
    credit_balance = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    loyalty_balance = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    company_name = db.Column(db.String(160), nullable=True)
    gst_number = db.Column(db.String(30), nullable=True)
    pan_number = db.Column(db.String(20), nullable=True)
    country_code = db.Column(db.String(10), nullable=True, default="+91")
    country_name = db.Column(db.String(80), nullable=True, default="India")
    state = db.Column(db.String(80), nullable=True)
    city = db.Column(db.String(80), nullable=True)
    pin_code = db.Column(db.String(20), nullable=True)
    religion = db.Column(db.String(80), nullable=True)
    gender = db.Column(db.String(30), nullable=True)
    date_of_birth = db.Column(db.Date, nullable=True)
    anniversary_date = db.Column(db.Date, nullable=True)
    email = db.Column(db.String(120), nullable=True)
    address = db.Column(db.String(255), nullable=True)
    custom_attributes = db.Column(db.String(500), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    transactions = db.relationship("Transaction", back_populates="customer")

    @property
    def customer_code(self):
        return f"CUS-{self.phone[-6:]}"


class StoreSession(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    opened_by_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    closed_by_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    opening_cash = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    closing_cash = db.Column(db.Numeric(10, 2), nullable=True)
    status = db.Column(db.String(20), nullable=False, default="open")
    opened_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    closed_at = db.Column(db.DateTime, nullable=True)
    note = db.Column(db.String(255), nullable=True)

    opened_by = db.relationship("User", foreign_keys=[opened_by_id])
    closed_by = db.relationship("User", foreign_keys=[closed_by_id])


class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    bill_number = db.Column(db.String(40), unique=True, nullable=True, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customer.id"), nullable=True)
    cashier_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    salesperson_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    session_id = db.Column(db.Integer, db.ForeignKey("store_session.id"), nullable=True)
    status = db.Column(db.String(20), nullable=False, default="completed")
    transaction_type = db.Column(db.String(30), nullable=False, default="sale")
    payment_method = db.Column(db.String(30), nullable=True)
    payment_tender = db.Column(db.String(60), nullable=True)
    customer_gst_number = db.Column(db.String(30), nullable=True)
    subtotal = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    discount_amount = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    discount_percent = db.Column(db.Numeric(5, 2), nullable=False, default=0)
    loyalty_redeemed = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    loyalty_earned = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    bill_memo = db.Column(db.String(500), nullable=True)
    tax_rate = db.Column(db.Numeric(5, 2), nullable=False, default=5)
    tax_amount = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    total = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    void_reason = db.Column(db.String(255), nullable=True)
    voided_by_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    original_transaction_id = db.Column(db.Integer, db.ForeignKey("transaction.id"), nullable=True)
    operational_note = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    held_cart_json = db.Column(db.Text, nullable=True)

    customer = db.relationship("Customer", back_populates="transactions")
    cashier = db.relationship("User", foreign_keys=[cashier_id])
    salesperson = db.relationship("User", foreign_keys=[salesperson_id])
    voided_by = db.relationship("User", foreign_keys=[voided_by_id])
    original_transaction = db.relationship("Transaction", remote_side=[id], foreign_keys=[original_transaction_id])
    store_session = db.relationship("StoreSession")
    items = db.relationship("SaleItem", back_populates="transaction", cascade="all, delete-orphan")
    payment_splits = db.relationship("PaymentSplit", back_populates="transaction", cascade="all, delete-orphan")

    @property
    def salesperson_summary(self):
        names = []
        for item in self.items:
            staff = item.salesperson
            if staff:
                name = staff.full_name or staff.username
                if name not in names:
                    names.append(name)
        if names:
            return ", ".join(names)
        if self.salesperson:
            return self.salesperson.full_name or self.salesperson.username
        return "-"


class SaleItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    transaction_id = db.Column(db.Integer, db.ForeignKey("transaction.id"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False)
    salesperson_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    unit_cost = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    discount_amount = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    line_total = db.Column(db.Numeric(10, 2), nullable=False, default=0)

    transaction = db.relationship("Transaction", back_populates="items")
    product = db.relationship("Product", back_populates="sale_items")
    salesperson = db.relationship("User")


class CashTill(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey("store_session.id"), nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    entry_type = db.Column(db.String(20), nullable=False)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    note = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    store_session = db.relationship("StoreSession")
    user = db.relationship("User")


class PaymentSplit(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    transaction_id = db.Column(db.Integer, db.ForeignKey("transaction.id"), nullable=False)
    method = db.Column(db.String(30), nullable=False)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    reference = db.Column(db.String(120), nullable=True)

    transaction = db.relationship("Transaction", back_populates="payment_splits")


class Coupon(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    title = db.Column(db.String(120), nullable=False)
    discount_type = db.Column(db.String(12), nullable=False, default="percent")
    discount_value = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    minimum_order_value = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    start_date = db.Column(db.Date, nullable=True)
    end_date = db.Column(db.Date, nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class AppSetting(db.Model):
    key = db.Column(db.String(80), primary_key=True)
    value = db.Column(db.String(255), nullable=False, default="")


class LoyaltyOtp(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customer.id"), nullable=False)
    code_hash = db.Column(db.String(255), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    used_at = db.Column(db.DateTime, nullable=True)
    approved_by_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    customer = db.relationship("Customer")
    approved_by = db.relationship("User")


class AccountSwitchLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    from_user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    to_user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    switched_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    from_user = db.relationship("User", foreign_keys=[from_user_id])
    to_user = db.relationship("User", foreign_keys=[to_user_id])


class CustomerAdvance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    note_number = db.Column(db.String(40), unique=True, nullable=True, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customer.id"), nullable=False)
    session_id = db.Column(db.Integer, db.ForeignKey("store_session.id"), nullable=True)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    balance = db.Column(db.Numeric(10, 2), nullable=False)
    note = db.Column(db.String(255), nullable=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    customer = db.relationship("Customer")
    store_session = db.relationship("StoreSession")
    created_by = db.relationship("User")


class InventoryMovement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False)
    movement_type = db.Column(db.String(30), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    reference = db.Column(db.String(120), nullable=True)
    note = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    product = db.relationship("Product", back_populates="movements")


def money(value):
    return Decimal(value or 0).quantize(Decimal("0.01"))


def parse_money(value):
    try:
        return money(value)
    except Exception:
        return Decimal("0.00")


def parse_optional_date(value):
    value = str(value or "").strip()
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


def setting_enabled(key, default=True):
    setting = AppSetting.query.get(key)
    if not setting:
        return default
    return setting.value.lower() in {"1", "true", "yes", "on"}


def save_setting(key, enabled):
    setting = AppSetting.query.get(key)
    if not setting:
        setting = AppSetting(key=key)
        db.session.add(setting)
    setting.value = "true" if enabled else "false"


def demo_customer_details(index):
    first_names = ["Aarav", "Vivaan", "Aditya", "Arjun", "Kabir", "Rohan", "Ishaan", "Vihaan", "Ananya", "Aadhya", "Diya", "Ira", "Kavya", "Meera", "Nisha", "Priya"]
    last_names = ["Sharma", "Patel", "Gupta", "Reddy", "Verma", "Singh", "Nair", "Mehta", "Khan", "Das"]
    first_name = first_names[(index - 1) % len(first_names)]
    last_name = last_names[((index - 1) // len(first_names)) % len(last_names)]
    return f"{first_name} {last_name}", f"{first_name.lower()}.{last_name.lower()}{index}@example.com"


def demo_vendor_rows():
    return ["Urban Loom Traders", "North Star Apparels", "Blue Thread Fashion", "Heritage Garments", "Cotton Craft Supply", "Metro Denim House", "Luxe Lifestyle Traders", "Prime Fashion Source", "Silverline Textiles", "Velvet Wardrobe Supply", "Evergreen Apparel Co", "Noble Stitch Traders", "Classic Wear House", "Sunrise Fashion Mart", "Trendline Garments", "Royal Weave Traders", "City Style Supply", "Modern Fabric House", "Spectrum Fashion Co", "Elite Apparel Network"]


@app.template_filter("inr")
def inr(value):
    return f"Rs. {money(value):,.2f}"


@app.template_filter("mrp_label")
def mrp_label(value):
    amount = money(value)
    if amount == amount.to_integral_value():
        return f"Rs. {int(amount):,}/-"
    return f"Rs. {amount:,.2f}/-"


def current_user():
    user_id = session.get("user_id")
    return User.query.get(user_id) if user_id else None


@app.context_processor
def inject_globals():
    default_settings = {
        key: default
        for group in STORE_FEATURE_GROUPS
        for key, _label, default in group["items"]
    }
    default_settings.update({
        "music_enabled": True,
        "session_controls_enabled": True,
    })
    stored_settings = {
        row.key: row.value.lower() in {"1", "true", "yes", "on"}
        for row in AppSetting.query.filter(AppSetting.key.in_(default_settings.keys())).all()
    }
    feature_flags = {
        key: stored_settings.get(key, default)
        for key, default in default_settings.items()
        if key not in {"music_enabled", "session_controls_enabled"}
    }
    return {
        "current_user": current_user(),
        "store": STORE,
        "country_phone_options": COUNTRY_PHONE_OPTIONS,
        "feature_flags": feature_flags,
        "open_session": get_open_session(),
        "login_time": session.get("login_time"),
        "music_enabled": stored_settings.get("music_enabled", True),
        "session_controls_enabled": stored_settings.get("session_controls_enabled", True),
    }


def login_required(fn):
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)

    wrapper.__name__ = fn.__name__
    return wrapper


def role_required(*roles):
    def decorator(fn):
        def wrapper(*args, **kwargs):
            user = current_user()
            if not user or user.role not in roles:
                flash("You do not have access to this action.", "error")
                return redirect(url_for("dashboard"))
            return fn(*args, **kwargs)

        wrapper.__name__ = fn.__name__
        return wrapper

    return decorator


def get_open_session():
    try:
        return StoreSession.query.filter_by(status="open").order_by(StoreSession.opened_at.desc()).first()
    except Exception:
        return None


def next_bill_number(prefix="SALE"):
    if prefix == "SALE":
        existing_numbers = db.session.query(Transaction.bill_number).filter(Transaction.bill_number.like("SC%")).all()
        serials = [int(number[0][2:]) for number in existing_numbers if number[0] and number[0][2:].isdigit()]
        return f"SC{(max(serials, default=0) + 1):05d}"
    return f"{prefix}-{datetime.now().strftime('%Y%m%d%H%M%S')}"


def next_advance_note_number():
    existing_numbers = db.session.query(CustomerAdvance.note_number).filter(CustomerAdvance.note_number.like("ADV%")).all()
    serials = [int(row[0][3:]) for row in existing_numbers if row[0] and row[0][3:].isdigit()]
    return f"ADV{(max(serials, default=0) + 1):05d}"


def next_barcode():
    start_number = 552236
    existing_numbers = db.session.query(Product.barcode).filter(Product.barcode.like("SC%")).all()
    serials = [
        int(row[0][2:])
        for row in existing_numbers
        if row[0] and row[0][2:].isdigit()
    ]
    return f"SC{max(serials, default=start_number - 1) + 1}"


def product_image_src(image_value):
    image_value = (image_value or "").strip()
    if not image_value:
        return ""
    if image_value.startswith(("http://", "https://", "/static/")):
        return image_value
    return url_for("static", filename=image_value.lstrip("/"))


def save_product_image(file_storage, fallback=""):
    if not file_storage or not file_storage.filename:
        return (fallback or "").strip()
    filename = secure_filename(file_storage.filename)
    if "." not in filename:
        return (fallback or "").strip()
    extension = filename.rsplit(".", 1)[1].lower()
    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        flash("Product image must be PNG, JPG, JPEG, WEBP or GIF.", "error")
        return (fallback or "").strip()
    os.makedirs(app.config["PRODUCT_UPLOAD_FOLDER"], exist_ok=True)
    unique_name = f"{datetime.now().strftime('%Y%m%d%H%M%S')}-{secrets.token_hex(4)}.{extension}"
    file_storage.save(os.path.join(app.config["PRODUCT_UPLOAD_FOLDER"], unique_name))
    return f"uploads/products/{unique_name}"


def active_product_query():
    return Product.query.filter(~Product.category.in_(HIDDEN_DEMO_CATEGORIES))


def product_search(query):
    if not query:
        return []
    like_query = f"%{query.strip()}%"
    filters = [
        Product.name.ilike(like_query),
        Product.article_code.ilike(like_query),
        Product.barcode.ilike(like_query),
        Product.hsn_code.ilike(like_query),
    ]
    if query.isdigit():
        filters.append(Product.id == int(query))
    return active_product_query().filter(or_(*filters)).order_by(Product.name).limit(25).all()


def inventory_dropdown_options():
    existing_categories = [row[0] for row in db.session.query(Product.category).distinct().all() if row[0] and row[0] not in HIDDEN_DEMO_CATEGORIES]
    existing_sizes = [row[0] for row in db.session.query(Product.size).distinct().all() if row[0]]
    existing_colors = [row[0] for row in db.session.query(Product.color).distinct().all() if row[0]]
    return {
        "category_options": sorted(set(MENS_INVENTORY_CATEGORIES + existing_categories), key=str.lower),
        "size_options": sorted(set(SIZE_OPTIONS + existing_sizes), key=str.lower),
        "color_options": sorted(set(COLOR_OPTIONS + existing_colors), key=str.lower),
    }


def customer_search(query):
    if not query:
        return Customer.query.order_by(Customer.name).limit(50).all()
    like_query = f"%{query.strip()}%"
    return Customer.query.filter(
        or_(
            Customer.name.ilike(like_query),
            Customer.phone.ilike(like_query),
            Customer.gst_number.ilike(like_query),
            Customer.company_name.ilike(like_query),
            Customer.pan_number.ilike(like_query),
            Customer.pin_code.ilike(like_query),
            Customer.city.ilike(like_query),
            Customer.state.ilike(like_query),
        )
    ).order_by(Customer.name).limit(50).all()


def current_cash_balance():
    cash_in = db.session.query(func.coalesce(func.sum(CashTill.amount), 0)).filter(CashTill.entry_type == "cash_in").scalar()
    cash_out = db.session.query(func.coalesce(func.sum(CashTill.amount), 0)).filter(CashTill.entry_type.in_(["cash_out", "petty_cash", "safe_drop"])).scalar()
    cash_sales = db.session.query(func.coalesce(func.sum(Transaction.total), 0)).filter(
        Transaction.status == "completed",
        Transaction.transaction_type == "sale",
        Transaction.payment_method == "cash_upi",
    ).scalar()
    split_cash_sales = db.session.query(func.coalesce(func.sum(PaymentSplit.amount), 0)).join(Transaction).filter(
        Transaction.status == "completed",
        Transaction.transaction_type == "sale",
        PaymentSplit.method == "cash",
    ).scalar()
    returns = db.session.query(func.coalesce(func.sum(Transaction.total), 0)).filter(
        Transaction.status == "completed",
        Transaction.transaction_type == "return",
    ).scalar()
    return money(cash_in) + money(cash_sales) + money(split_cash_sales) - money(cash_out) - money(returns)


def session_cash_balance(store_session):
    if not store_session:
        return Decimal("0.00")
    cash_in = db.session.query(func.coalesce(func.sum(CashTill.amount), 0)).filter_by(session_id=store_session.id, entry_type="cash_in").scalar()
    cash_out = db.session.query(func.coalesce(func.sum(CashTill.amount), 0)).filter(CashTill.session_id == store_session.id, CashTill.entry_type.in_(["cash_out", "petty_cash", "safe_drop"])).scalar()
    cash_sales = db.session.query(func.coalesce(func.sum(Transaction.total), 0)).filter(
        Transaction.session_id == store_session.id,
        Transaction.status == "completed",
        Transaction.transaction_type == "sale",
        Transaction.payment_method == "cash_upi",
    ).scalar()
    split_cash_sales = db.session.query(func.coalesce(func.sum(PaymentSplit.amount), 0)).join(Transaction).filter(
        Transaction.session_id == store_session.id,
        Transaction.status == "completed",
        Transaction.transaction_type == "sale",
        PaymentSplit.method == "cash",
    ).scalar()
    refunds = db.session.query(func.coalesce(func.sum(Transaction.total), 0)).filter(
        Transaction.session_id == store_session.id,
        Transaction.status == "completed",
        Transaction.transaction_type.in_(["return", "credit_note"]),
        Transaction.payment_method.in_(["cash", "cash_upi", "refund"]),
    ).scalar()
    return money(cash_in) + money(cash_sales) + money(split_cash_sales) - money(cash_out) - money(refunds)


def available_customer_advance(customer_id):
    return money(db.session.query(func.coalesce(func.sum(CustomerAdvance.balance), 0)).filter_by(customer_id=customer_id).scalar())


def approved_manager(password):
    if not password:
        return None
    for user in User.query.filter(User.is_active.is_(True), User.role.in_(["owner", "admin"])).all():
        if check_password_hash(user.password_hash, password):
            return user
    return None


def customer_note_balances(customer_id):
    credit_issued = db.session.query(func.coalesce(func.sum(Transaction.total), 0)).filter(
        Transaction.customer_id == customer_id,
        Transaction.status == "completed",
        or_(Transaction.transaction_type == "credit_note", (Transaction.transaction_type == "return") & (Transaction.payment_method == "credit_note")),
    ).scalar()
    debit_issued = db.session.query(func.coalesce(func.sum(Transaction.total), 0)).filter(
        Transaction.customer_id == customer_id,
        Transaction.status == "completed",
        Transaction.transaction_type == "debit_note",
    ).scalar()
    credit_redeemed = db.session.query(func.coalesce(func.sum(PaymentSplit.amount), 0)).join(Transaction).filter(
        Transaction.status == "completed",
        Transaction.customer_id == customer_id,
        Transaction.transaction_type == "sale",
        PaymentSplit.method == "credit_note",
    ).scalar()
    debit_redeemed = db.session.query(func.coalesce(func.sum(PaymentSplit.amount), 0)).join(Transaction).filter(
        Transaction.status == "completed",
        Transaction.customer_id == customer_id,
        Transaction.transaction_type == "sale",
        PaymentSplit.method == "debit_note",
    ).scalar()
    return {
        "credit_note": max(Decimal("0.00"), money(credit_issued) - money(credit_redeemed)),
        "debit_note": max(Decimal("0.00"), money(debit_issued) - money(debit_redeemed)),
    }


def coupon_discount_for(code, subtotal):
    normalized_code = (code or "").strip().upper()
    if not normalized_code:
        return None, Decimal("0.00"), None
    coupon = Coupon.query.filter(func.upper(Coupon.code) == normalized_code).first()
    today = date.today()
    if not coupon or not coupon.is_active:
        return None, Decimal("0.00"), "This coupon is not active."
    if coupon.start_date and coupon.start_date > today:
        return None, Decimal("0.00"), "This coupon is not active yet."
    if coupon.end_date and coupon.end_date < today:
        return None, Decimal("0.00"), "This coupon has expired."
    if money(subtotal) < money(coupon.minimum_order_value):
        return None, Decimal("0.00"), f"This coupon needs a bill of at least Rs. {money(coupon.minimum_order_value):.2f}."
    if coupon.discount_type == "percent":
        discount = money(money(subtotal) * money(coupon.discount_value) / Decimal("100"))
    else:
        discount = money(coupon.discount_value)
    return coupon, min(money(subtotal), discount), None


def cashier_session_summary(store_session):
    if not store_session:
        return []
    summary = {}
    sales = Transaction.query.filter_by(session_id=store_session.id, status="completed", transaction_type="sale").all()
    for sale in sales:
        key = sale.cashier_id or 0
        row = summary.setdefault(key, {"cashier": sale.cashier.username if sale.cashier else "Unassigned", "bills": 0, "total": Decimal("0.00"), "cash": Decimal("0.00"), "upi": Decimal("0.00"), "card": Decimal("0.00"), "credit": Decimal("0.00")})
        row["bills"] += 1
        row["total"] += money(sale.total)
        if sale.payment_splits:
            for split in sale.payment_splits:
                if split.method in {"cash", "upi", "card", "credit"}:
                    row[split.method] += money(split.amount)
        elif sale.payment_method == "cash_upi":
            row["cash"] += money(sale.total)
        elif sale.payment_method in row:
            row[sale.payment_method] += money(sale.total)
    return list(summary.values())


def write_csv_response(filename, headers, rows):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    writer.writerows(rows)
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = User.query.filter_by(username=request.form["username"].strip(), is_active=True).first()
        if user and check_password_hash(user.password_hash, request.form["password"]):
            session["user_id"] = user.id
            session["login_time"] = datetime.now().strftime("%d-%m-%Y %I:%M %p")
            flash(f"Logged in as {user.username}.", "success")
            if setting_enabled("session_controls_enabled", True) and not get_open_session():
                flash("Open the cash session before starting billing.", "error")
                return redirect(url_for("cash_till"))
            return redirect(url_for("dashboard"))
        flash("Invalid login.", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    if session.get("user_id") and setting_enabled("session_controls_enabled", True) and get_open_session():
        flash("Close the cash session before logging out.", "error")
        return redirect(url_for("cash_till"))
    session.clear()
    return redirect(url_for("login"))


@app.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password():
    user = current_user()
    if request.method == "POST":
        current_password = request.form.get("current_password", "")
        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not check_password_hash(user.password_hash, current_password):
            flash("Current password is incorrect.", "error")
        elif len(new_password) < 6:
            flash("New password must contain at least 6 characters.", "error")
        elif new_password != confirm_password:
            flash("New password and confirm password do not match.", "error")
        else:
            user.password_hash = generate_password_hash(new_password)
            db.session.commit()
            flash("Password changed successfully.", "success")
            return redirect(url_for("dashboard"))
    return render_template("change_password.html")


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    user = current_user()
    if request.method == "POST":
        user.full_name = request.form.get("full_name", "").strip()
        user.employee_id = request.form.get("employee_id", "").strip()
        user.phone = request.form.get("phone", "").strip()
        user.email = request.form.get("email", "").strip()
        db.session.commit()
        flash("Profile updated.", "success")
        return redirect(url_for("profile"))
    return render_template("profile.html")


@app.route("/switch-account", methods=["GET", "POST"])
@login_required
def switch_account():
    if request.method == "POST":
        user = User.query.filter_by(username=request.form.get("username", "").strip().lower(), is_active=True).first()
        password = request.form.get("password", "")
        if not user or not check_password_hash(user.password_hash, password):
            flash("Incorrect staff password.", "error")
            return redirect(url_for("switch_account"))
        previous_user_id = session.get("user_id")
        session["user_id"] = user.id
        session["login_time"] = datetime.now().strftime("%d-%m-%Y %H:%M")
        db.session.add(AccountSwitchLog(from_user_id=previous_user_id, to_user_id=user.id))
        db.session.commit()
        flash(f"Account switched to {user.username}.", "success")
        return redirect(url_for("pos"))
    staff = User.query.filter_by(is_active=True).order_by(User.username).all()
    return render_template("switch_account.html", staff=staff)


@app.route("/forgot-password")
def forgot_password():
    return render_template("forgot_password.html")


@app.route("/staff", methods=["GET", "POST"])
@login_required
@role_required("owner", "admin")
def staff_accounts():
    if request.method == "POST":
        action = request.form.get("action")
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")

        if action == "delete":
            staff_member = User.query.get(request.form.get("staff_id"))
            manager = approved_manager(password)
            if not staff_member:
                flash("Staff account not found.", "error")
            elif not manager:
                flash("Enter a valid admin password to delete staff access.", "error")
            elif staff_member.role == "owner":
                flash("The owner account cannot be deleted.", "error")
            elif staff_member.id == session.get("user_id"):
                flash("Switch to another admin account before deleting this staff access.", "error")
            else:
                staff_member.is_active = False
                db.session.commit()
                flash(f"Staff access for '{staff_member.username}' was deleted safely. Billing history is retained.", "success")
        elif not username or not password:
            flash("Enter a staff username and password.", "error")
        elif len(password) < 6:
            flash("Password must contain at least 6 characters.", "error")
        elif action == "create":
            if User.query.filter_by(username=username).first():
                flash("That staff ID already exists.", "error")
            else:
                role = request.form.get("role", "cashier")
                if role not in {"admin", "cashier", "salesperson"}:
                    role = "cashier"
                db.session.add(User(username=username, password_hash=generate_password_hash(password), role=role))
                db.session.commit()
                flash(f"Staff ID '{username}' has been created.", "success")
        elif action == "reset":
            staff_member = User.query.filter_by(username=username, is_active=True).first()
            if not staff_member:
                flash("Active staff ID not found.", "error")
            else:
                staff_member.password_hash = generate_password_hash(password)
                db.session.commit()
                flash(f"Password reset for '{username}'.", "success")
        return redirect(url_for("staff_accounts"))

    staff = User.query.filter(User.role != "owner", User.is_active.is_(True)).order_by(User.role, User.username).all()
    return render_template("staff_accounts.html", staff=staff)


@app.route("/staff/<int:staff_id>/edit", methods=["GET", "POST"])
@login_required
@role_required("owner", "admin")
def edit_staff(staff_id):
    staff_member = User.query.get_or_404(staff_id)
    if staff_member.role == "owner":
        flash("The owner account cannot be edited from staff management.", "error")
        return redirect(url_for("staff_accounts"))
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        role = request.form.get("role", "cashier")
        if not username:
            flash("Staff ID is required.", "error")
        elif role not in {"admin", "cashier", "salesperson"}:
            flash("Select a valid staff role.", "error")
        elif User.query.filter(User.username == username, User.id != staff_member.id).first():
            flash("That staff ID already exists.", "error")
        else:
            staff_member.username = username
            staff_member.role = role
            staff_member.full_name = request.form.get("full_name", "").strip()
            staff_member.employee_id = request.form.get("employee_id", "").strip()
            staff_member.phone = request.form.get("phone", "").strip()
            staff_member.email = request.form.get("email", "").strip()
            db.session.commit()
            flash("Staff account updated.", "success")
            return redirect(url_for("staff_accounts"))
    return render_template("staff_edit.html", staff_member=staff_member)


def coupon_form_values(form):
    code = form.get("code", "").strip().upper()
    title = form.get("title", "").strip()
    discount_type = form.get("discount_type", "percent")
    if not code or not title or discount_type not in {"percent", "amount"}:
        raise ValueError("Enter a coupon code, campaign name, and valid discount type.")
    discount_value = parse_money(form.get("discount_value", 0))
    minimum_order_value = parse_money(form.get("minimum_order_value", 0))
    if discount_value <= 0 or minimum_order_value < 0:
        raise ValueError("Discount value must be greater than zero.")
    if discount_type == "percent" and discount_value > 100:
        raise ValueError("Percentage discount cannot be more than 100.")

    def optional_date(field):
        value = form.get(field, "").strip()
        return datetime.strptime(value, "%Y-%m-%d").date() if value else None

    start_date = optional_date("start_date")
    end_date = optional_date("end_date")
    if start_date and end_date and end_date < start_date:
        raise ValueError("Campaign end date cannot be before the start date.")
    return {
        "code": code,
        "title": title,
        "discount_type": discount_type,
        "discount_value": discount_value,
        "minimum_order_value": minimum_order_value,
        "start_date": start_date,
        "end_date": end_date,
    }


@app.route("/campaigns", methods=["GET", "POST"])
@login_required
@role_required("owner", "admin")
def campaigns():
    if request.method == "POST":
        try:
            values = coupon_form_values(request.form)
            if Coupon.query.filter(func.upper(Coupon.code) == values["code"]).first():
                raise ValueError("That coupon code already exists.")
            db.session.add(Coupon(**values, is_active=True))
            db.session.commit()
            flash("Campaign coupon created.", "success")
        except ValueError as error:
            db.session.rollback()
            flash(str(error), "error")
        return redirect(url_for("campaigns"))
    return render_template("campaigns.html", coupons=Coupon.query.order_by(Coupon.is_active.desc(), Coupon.created_at.desc()).all())


@app.route("/campaigns/<int:coupon_id>/edit", methods=["GET", "POST"])
@login_required
@role_required("owner", "admin")
def edit_campaign(coupon_id):
    coupon = Coupon.query.get_or_404(coupon_id)
    if request.method == "POST":
        try:
            values = coupon_form_values(request.form)
            existing = Coupon.query.filter(func.upper(Coupon.code) == values["code"], Coupon.id != coupon.id).first()
            if existing:
                raise ValueError("That coupon code already exists.")
            for field, value in values.items():
                setattr(coupon, field, value)
            coupon.is_active = request.form.get("is_active") == "on"
            db.session.commit()
            flash("Campaign updated.", "success")
            return redirect(url_for("campaigns"))
        except ValueError as error:
            db.session.rollback()
            flash(str(error), "error")
    return render_template("campaign_edit.html", coupon=coupon)


@app.route("/campaigns/<int:coupon_id>/toggle", methods=["POST"])
@login_required
@role_required("owner", "admin")
def toggle_campaign(coupon_id):
    coupon = Coupon.query.get_or_404(coupon_id)
    coupon.is_active = not coupon.is_active
    db.session.commit()
    flash(f"Coupon {coupon.code} is now {'enabled' if coupon.is_active else 'disabled'}.", "success")
    return redirect(url_for("campaigns"))


@app.route("/")
@login_required
def dashboard():
    today = date.today()
    period = request.args.get("period", "today")
    start_date = request.args.get("start_date", "")
    end_date = request.args.get("end_date", "")
    if period == "week":
        range_start = today - timedelta(days=today.weekday())
        range_end = range_start + timedelta(days=7)
        period_label = "This Week"
    elif period == "month":
        range_start = today.replace(day=1)
        range_end = (range_start.replace(day=28) + timedelta(days=4)).replace(day=1)
        period_label = "This Month"
    elif period == "year":
        range_start = today.replace(month=1, day=1)
        range_end = today.replace(year=today.year + 1, month=1, day=1)
        period_label = "This Year"
    elif period == "last_year":
        range_start = today - timedelta(days=364)
        range_end = today + timedelta(days=1)
        period_label = "Last 12 Months"
    elif period == "range":
        try:
            range_start = datetime.strptime(start_date, "%Y-%m-%d").date()
            range_end = datetime.strptime(end_date, "%Y-%m-%d").date() + timedelta(days=1)
            if range_end <= range_start:
                raise ValueError
            period_label = f"{range_start.strftime('%d %b %Y')} to {(range_end - timedelta(days=1)).strftime('%d %b %Y')}"
        except ValueError:
            range_start = today
            range_end = today + timedelta(days=1)
            period = "today"
            period_label = "Today"
    else:
        range_start = today
        range_end = today + timedelta(days=1)
        period = "today"
        period_label = "Today"

    start = datetime.combine(range_start, datetime.min.time())
    end = datetime.combine(range_end, datetime.min.time())
    completed = Transaction.query.filter(Transaction.status == "completed", Transaction.created_at >= start, Transaction.created_at < end)
    total_sales = completed.filter(Transaction.transaction_type == "sale").with_entities(func.coalesce(func.sum(Transaction.total), 0)).scalar()
    total_returns = completed.filter(Transaction.transaction_type == "return").with_entities(func.coalesce(func.sum(Transaction.total), 0)).scalar()
    discount_total = completed.with_entities(func.coalesce(func.sum(Transaction.discount_amount), 0)).scalar()
    tax_collected = completed.with_entities(func.coalesce(func.sum(Transaction.tax_amount), 0)).scalar()
    order_count = completed.filter(Transaction.transaction_type == "sale").count()
    profit = (
        db.session.query(func.coalesce(func.sum((SaleItem.unit_price - SaleItem.unit_cost) * SaleItem.quantity - SaleItem.discount_amount), 0))
        .join(Transaction)
        .filter(Transaction.status == "completed", Transaction.transaction_type == "sale", Transaction.created_at >= start, Transaction.created_at <= end)
        .scalar()
    )
    margin = money(profit * 100 / total_sales) if money(total_sales) else Decimal("0.00")
    top_items = (
        db.session.query(Product.name, Product.article_code, func.sum(SaleItem.quantity).label("qty"), func.sum(SaleItem.line_total).label("revenue"))
        .join(SaleItem)
        .join(Transaction)
        .filter(Transaction.status == "completed", Transaction.transaction_type == "sale", Transaction.created_at >= start, Transaction.created_at <= end)
        .group_by(Product.id)
        .order_by(func.sum(SaleItem.quantity).desc())
        .limit(10)
        .all()
    )
    low_stock = Product.query.filter(Product.stock_level <= Product.low_stock_level).order_by(Product.stock_level.asc()).limit(10).all()
    chart_sales = money(total_sales)
    chart_returns = money(total_returns)
    chart_discount = money(discount_total)
    chart_total = chart_sales + chart_returns + chart_discount
    if chart_total:
        chart_sales_percent = int((chart_sales * 100 / chart_total).quantize(Decimal("1")))
        chart_returns_percent = int((chart_returns * 100 / chart_total).quantize(Decimal("1")))
    else:
        chart_sales_percent = 100
        chart_returns_percent = 0
    chart_discount_percent = max(0, 100 - chart_sales_percent - chart_returns_percent)
    return render_template(
        "dashboard.html",
        total_sales=money(total_sales),
        total_returns=money(total_returns),
        total_profit=money(profit),
        margin=margin,
        discount_total=money(discount_total),
        tax_collected=money(tax_collected),
        order_count=order_count,
        cash_balance=current_cash_balance(),
        top_items=top_items,
        low_stock=low_stock,
        chart_sales_percent=chart_sales_percent,
        chart_returns_percent=chart_returns_percent,
        chart_discount_percent=chart_discount_percent,
        period=period,
        period_label=period_label,
        start_date=start_date or range_start.isoformat(),
        end_date=end_date or (range_end - timedelta(days=1)).isoformat(),
    )


@app.route("/reports/sales-analysis")
@login_required
@role_required("owner", "admin")
def sales_analysis():
    today = date.today()
    start_text = request.args.get("start_date", today.isoformat())
    end_text = request.args.get("end_date", today.isoformat())
    selected_category = request.args.get("category", "")
    selected_salesperson = request.args.get("salesperson", "")
    try:
        start_date = datetime.strptime(start_text, "%Y-%m-%d").date()
        end_date = datetime.strptime(end_text, "%Y-%m-%d").date()
        if end_date < start_date:
            raise ValueError
    except ValueError:
        start_date = end_date = today
        flash("Use a valid sales report date range.", "error")

    start = datetime.combine(start_date, datetime.min.time())
    end = datetime.combine(end_date + timedelta(days=1), datetime.min.time())
    line_query = (
        db.session.query(SaleItem, Product, Transaction, User)
        .join(Product, SaleItem.product_id == Product.id)
        .join(Transaction, SaleItem.transaction_id == Transaction.id)
        .outerjoin(User, SaleItem.salesperson_id == User.id)
        .filter(
            Transaction.status == "completed",
            Transaction.transaction_type == "sale",
            Transaction.created_at >= start,
            Transaction.created_at < end,
        )
    )
    if selected_category:
        line_query = line_query.filter(Product.category == selected_category)
    if selected_salesperson:
        try:
            line_query = line_query.filter(SaleItem.salesperson_id == int(selected_salesperson))
        except ValueError:
            selected_salesperson = ""

    records = []
    for item, product, transaction, staff in line_query.all():
        records.append({
            "date": transaction.created_at.strftime("%Y-%m-%d"),
            "category": product.category or "General",
            "salesperson": (staff.full_name or staff.username) if staff else "Unassigned",
            "quantity": int(item.quantity),
            "revenue": float(money(item.line_total)),
            "profit": float(money((item.unit_price - item.unit_cost) * item.quantity - item.discount_amount)),
        })

    daily_totals = {}
    for record in records:
        day = daily_totals.setdefault(record["date"], {"quantity": 0, "revenue": Decimal("0.00"), "profit": Decimal("0.00")})
        day["quantity"] += record["quantity"]
        day["revenue"] += Decimal(str(record["revenue"]))
        day["profit"] += Decimal(str(record["profit"]))
    daily_rows = [{"date": key, **value} for key, value in sorted(daily_totals.items(), reverse=True)]
    categories = [row[0] for row in db.session.query(Product.category).distinct().order_by(Product.category).all() if row[0]]
    salespeople = User.query.filter(User.is_active.is_(True), User.role == "salesperson").order_by(User.full_name, User.username).all()
    total_revenue = sum((Decimal(str(record["revenue"])) for record in records), Decimal("0.00"))
    total_profit = sum((Decimal(str(record["profit"])) for record in records), Decimal("0.00"))
    total_quantity = sum(record["quantity"] for record in records)
    return render_template(
        "sales_analysis.html",
        records=records,
        daily_rows=daily_rows,
        categories=categories,
        salespeople=salespeople,
        selected_category=selected_category,
        selected_salesperson=selected_salesperson,
        start_date=start_date.isoformat(),
        end_date=end_date.isoformat(),
        total_revenue=money(total_revenue),
        total_profit=money(total_profit),
        total_quantity=total_quantity,
    )


@app.route("/store-music")
@login_required
def store_music():
    if not setting_enabled("music_enabled", True):
        flash("Store Music is currently disabled by the administrator.", "error")
        return redirect(url_for("dashboard"))
    return render_template("store_music.html")


@app.route("/settings/features", methods=["GET", "POST"])
@login_required
@role_required("owner", "admin")
def feature_settings():
    if request.method == "POST":
        for group in STORE_FEATURE_GROUPS:
            for key, _label, _default in group["items"]:
                save_setting(key, request.form.get(key) == "on")
        db.session.commit()
        flash("Store feature settings saved.", "success")
        return redirect(url_for("feature_settings"))
    feature_values = {
        key: setting_enabled(key, default)
        for group in STORE_FEATURE_GROUPS
        for key, _label, default in group["items"]
    }
    return render_template("feature_settings.html", feature_groups=STORE_FEATURE_GROUPS, feature_values=feature_values)


@app.route("/gst-returns")
@login_required
@role_required("owner", "admin")
def gst_returns():
    selected_month = request.args.get("month") or date.today().strftime("%Y-%m")
    try:
        year, month = [int(value) for value in selected_month.split("-", 1)]
        period_start = datetime(year, month, 1)
    except (ValueError, TypeError):
        selected_month = date.today().strftime("%Y-%m")
        period_start = datetime(date.today().year, date.today().month, 1)

    if period_start.month == 12:
        period_end = datetime(period_start.year + 1, 1, 1)
    else:
        period_end = datetime(period_start.year, period_start.month + 1, 1)

    transactions = Transaction.query.filter(
        Transaction.status == "completed",
        Transaction.created_at >= period_start,
        Transaction.created_at < period_end,
    ).order_by(Transaction.created_at.desc()).all()
    sales = [tx for tx in transactions if tx.transaction_type == "sale"]
    adjustments = [tx for tx in transactions if tx.transaction_type in {"return", "credit_note"}]
    b2b_sales = [tx for tx in sales if tx.customer_gst_number]
    b2c_sales = [tx for tx in sales if not tx.customer_gst_number]

    taxable_sales = sum((money(tx.subtotal) - money(tx.discount_amount) for tx in sales), Decimal("0.00"))
    output_tax = sum((money(tx.tax_amount) for tx in sales), Decimal("0.00"))
    adjustment_tax = sum((money(tx.tax_amount) for tx in adjustments), Decimal("0.00"))
    adjustment_total = sum((money(tx.total) for tx in adjustments), Decimal("0.00"))

    return render_template(
        "gst_returns.html",
        selected_month=selected_month,
        period_start=period_start,
        sales=sales,
        b2b_sales=b2b_sales,
        b2c_sales=b2c_sales,
        adjustments=adjustments,
        taxable_sales=money(taxable_sales),
        output_tax=money(output_tax),
        adjustment_tax=money(adjustment_tax),
        adjustment_total=money(adjustment_total),
        net_tax=money(output_tax - adjustment_tax),
    )


@app.route("/gst-returns/export")
@login_required
@role_required("owner", "admin")
def export_gst_return():
    selected_month = request.args.get("month") or date.today().strftime("%Y-%m")
    try:
        year, month = [int(value) for value in selected_month.split("-", 1)]
        period_start = datetime(year, month, 1)
    except (ValueError, TypeError):
        selected_month = date.today().strftime("%Y-%m")
        period_start = datetime(date.today().year, date.today().month, 1)

    period_end = datetime(period_start.year + 1, 1, 1) if period_start.month == 12 else datetime(period_start.year, period_start.month + 1, 1)
    documents = Transaction.query.filter(
        Transaction.status == "completed",
        Transaction.transaction_type.in_(["sale", "return", "credit_note"]),
        Transaction.created_at >= period_start,
        Transaction.created_at < period_end,
    ).order_by(Transaction.created_at).all()
    headers = ["invoice_date", "invoice_number", "document_type", "customer_name", "customer_gstin", "taxable_value", "gst_rate", "gst_amount", "invoice_total", "payment_method", "payment_tender"]
    rows = [
        [
            tx.created_at.strftime("%Y-%m-%d"),
            tx.bill_number,
            tx.transaction_type.replace("_", " ").title(),
            tx.customer.name if tx.customer else "Walk-in Customer",
            tx.customer_gst_number or "",
            money(tx.subtotal) - money(tx.discount_amount),
            tx.tax_rate,
            tx.tax_amount,
            tx.total,
            tx.payment_method or "",
            tx.payment_tender or "",
        ]
        for tx in documents
    ]
    return write_csv_response(f"gst_return_{selected_month}.csv", headers, rows)


@app.route("/music/stations")
@login_required
def music_stations():
    """Return free public radio stations for the in-app music player."""
    if not setting_enabled("music_enabled", True):
        return jsonify({"error": "Store Music is disabled by the administrator."}), 403
    role = current_user().role
    mood = request.args.get("mood", "retail")
    query = request.args.get("q", "").strip()
    approved_tags = {
        "retail": "chillout",
        "clothing": "lounge",
        "calm": "ambient",
        "jazz": "jazz",
    }

    if role not in {"owner", "admin"} or not query:
        tag = approved_tags.get(mood, "chillout")
        endpoint = f"https://de1.api.radio-browser.info/json/stations/bytag/{quote(tag)}?hidebroken=true&order=votes&reverse=true&limit=12"
    else:
        endpoint = f"https://de1.api.radio-browser.info/json/stations/search?name={quote(query)}&hidebroken=true&order=votes&reverse=true&limit=20"

    try:
        radio_request = Request(endpoint, headers={"User-Agent": "JonamSoftware/1.0"})
        with urlopen(radio_request, timeout=8) as response:
            stations = json.loads(response.read().decode("utf-8"))
        cleaned = [
            {
                "name": station.get("name") or "Unnamed station",
                "country": station.get("country") or "",
                "tags": station.get("tags") or "",
                "url": station.get("url_resolved") or station.get("url") or "",
            }
            for station in stations
            if station.get("url_resolved") or station.get("url")
        ]
        return jsonify({"stations": cleaned})
    except Exception:
        return jsonify({"stations": [], "error": "Unable to load radio stations. Check your internet connection."}), 503


@app.route("/api/coupons/validate", methods=["POST"])
@login_required
def validate_coupon():
    payload = request.get_json(silent=True) or {}
    coupon, discount, error = coupon_discount_for(payload.get("code", ""), parse_money(payload.get("subtotal", 0)))
    if error:
        return jsonify({"error": error}), 400
    if not coupon:
        return jsonify({"error": "Enter a coupon code."}), 400
    return jsonify({"code": coupon.code, "title": coupon.title, "discount": float(discount)})


@app.route("/api/products/next-barcode")
@login_required
@role_required("owner", "admin")
def api_next_barcode():
    return jsonify({"barcode": next_barcode()})


@app.route("/products", methods=["GET", "POST"])
@login_required
def products():
    if request.method == "POST":
        barcode = request.form.get("barcode", "").strip() or next_barcode()
        image_url = save_product_image(request.files.get("product_image"), request.form.get("image_url", ""))
        product = Product(
            name=request.form["name"].strip(),
            article_code=request.form["article_code"].strip(),
            size=request.form["size"].strip(),
            color=request.form["color"].strip(),
            category=request.form.get("category", "General").strip() or "General",
            cost_price=parse_money(request.form["cost_price"]),
            selling_price=parse_money(request.form["selling_price"]),
            stock_level=int(request.form["stock_level"] or 0),
            barcode=barcode,
            gst_rate=parse_money(request.form.get("gst_rate", 5)),
            hsn_code=request.form.get("hsn_code", "").strip(),
            low_stock_level=int(request.form.get("low_stock_level", 5) or 5),
            image_url=image_url,
            vendor_id=request.form.get("vendor_id") or None,
        )
        db.session.add(product)
        db.session.flush()
        db.session.add(InventoryMovement(product=product, movement_type="opening", quantity=product.stock_level, reference="Product create"))
        db.session.commit()
        flash(f"Product added. Barcode: {product.barcode}", "success")
        return redirect(url_for("products"))

    query = request.args.get("q", "").strip()
    items = product_search(query) if query else active_product_query().order_by(Product.name).limit(100).all()
    return render_template("products.html", products=items, vendors=Vendor.query.order_by(Vendor.name).all(), query=query, product_image_src=product_image_src, **inventory_dropdown_options())


@app.route("/products/<int:product_id>/edit", methods=["GET", "POST"])
@login_required
@role_required("owner", "admin")
def edit_product(product_id):
    product = Product.query.get_or_404(product_id)
    if request.method == "POST":
        previous_stock = product.stock_level
        product.name = request.form["name"].strip()
        product.article_code = request.form["article_code"].strip()
        product.size = request.form["size"].strip()
        product.color = request.form["color"].strip()
        product.category = request.form.get("category", "General").strip() or "General"
        product.cost_price = parse_money(request.form["cost_price"])
        product.selling_price = parse_money(request.form["selling_price"])
        product.stock_level = int(request.form["stock_level"] or 0)
        product.barcode = request.form.get("barcode", "").strip() or product.barcode
        product.gst_rate = parse_money(request.form.get("gst_rate", 5))
        product.hsn_code = request.form.get("hsn_code", "").strip()
        product.low_stock_level = int(request.form.get("low_stock_level", 5) or 5)
        product.image_url = save_product_image(request.files.get("product_image"), request.form.get("image_url", product.image_url or ""))
        product.vendor_id = request.form.get("vendor_id") or None
        stock_change = product.stock_level - previous_stock
        if stock_change:
            db.session.add(InventoryMovement(product=product, movement_type="stock_edit", quantity=stock_change, reference="Product edit", note="Stock corrected from product editor"))
        db.session.commit()
        flash("Product updated.", "success")
        return redirect(url_for("products"))
    return render_template("product_edit.html", product=product, vendors=Vendor.query.order_by(Vendor.name).all(), product_image_src=product_image_src, **inventory_dropdown_options())


@app.route("/barcode-labels")
@login_required
def barcode_labels():
    product_id = request.args.get("product_id", type=int)
    quantity = max(1, min(request.args.get("quantity", 1, type=int), 100))
    product = Product.query.get_or_404(product_id) if product_id else None
    return render_template("barcode_labels.html", product=product, quantity=quantity)


@app.route("/vendors", methods=["GET", "POST"])
@login_required
def vendors():
    if request.method == "POST":
        vendor = Vendor(
            name=request.form["name"].strip(),
            gst_number=request.form.get("gst_number", "").strip(),
            phone=request.form.get("phone", "").strip(),
            email=request.form.get("email", "").strip(),
            address=request.form.get("address", "").strip(),
            state=request.form.get("state", "").strip(),
            pan_number=request.form.get("pan_number", "").strip(),
            bank_details=request.form.get("bank_details", "").strip(),
        )
        db.session.add(vendor)
        db.session.commit()
        flash("Vendor saved.", "success")
        return redirect(url_for("vendors"))
    return render_template("vendors.html", vendors=Vendor.query.order_by(Vendor.name).all())


@app.route("/seed-demo-vendors", methods=["POST"])
@login_required
@role_required("owner", "admin")
def seed_demo_vendors():
    created = 0
    for index, name in enumerate(demo_vendor_rows(), start=1):
        if Vendor.query.filter_by(name=name).first():
            continue
        db.session.add(Vendor(name=name, gst_number=f"29DFV{index:07d}F1Z{index % 10}", phone=f"08040{index:05d}", email=f"sales{index}@vendor.example.com", state="Karnataka", pan_number=f"DFV{index:07d}K"))
        created += 1
    db.session.commit()
    flash(f"Added {created} fashion vendors.", "success")
    return redirect(url_for("vendors"))


@app.route("/customers", methods=["GET", "POST"])
@login_required
def customers():
    if request.method == "POST":
        customer = Customer(
            name=request.form["name"].strip(),
            phone=request.form["phone"].strip(),
            credit_balance=parse_money(request.form.get("credit_balance", 0)),
            company_name=request.form.get("company_name", "").strip(),
            gst_number=request.form.get("gst_number", "").strip(),
            pan_number=request.form.get("pan_number", "").strip(),
            country_code=request.form.get("country_code", "").strip(),
            country_name=request.form.get("country_name", "").strip(),
            state=request.form.get("state", "").strip(),
            city=request.form.get("city", "").strip(),
            pin_code=request.form.get("pin_code", "").strip(),
            religion=request.form.get("religion", "").strip(),
            gender=request.form.get("gender", "").strip(),
            date_of_birth=parse_optional_date(request.form.get("date_of_birth")),
            anniversary_date=parse_optional_date(request.form.get("anniversary_date")),
            email=request.form.get("email", "").strip(),
            address=request.form.get("address", "").strip(),
            custom_attributes=request.form.get("custom_attributes", "").strip(),
        )
        db.session.add(customer)
        db.session.commit()
        flash("Customer registered.", "success")
        return redirect(url_for("customers", q=customer.phone))
    query = request.args.get("q", "").strip()
    selected = Customer.query.get(request.args.get("id")) if request.args.get("id") else None
    customer_rows = customer_search(query)
    transaction_counts = {
        customer.id: Transaction.query.filter_by(customer_id=customer.id).count()
        for customer in customer_rows
    }
    note_balances = {customer.id: customer_note_balances(customer.id) for customer in customer_rows}
    customer_credits = {
        customer.id: money(customer.credit_balance + note_balances[customer.id]["credit_note"])
        for customer in customer_rows
    }
    return render_template(
        "customers.html",
        customers=customer_rows,
        selected=selected,
        query=query,
        note_balances=note_balances,
        customer_credits=customer_credits,
        transaction_counts=transaction_counts,
    )


@app.route("/customers/<int:customer_id>/edit", methods=["GET", "POST"])
@login_required
@role_required("owner", "admin")
def edit_customer(customer_id):
    customer = Customer.query.get_or_404(customer_id)
    if request.method == "POST":
        phone = request.form["phone"].strip()
        duplicate = Customer.query.filter(Customer.phone == phone, Customer.id != customer.id).first()
        if duplicate:
            flash("That phone number is already assigned to another customer.", "error")
            return redirect(request.url)
        customer.name = request.form["name"].strip()
        customer.phone = phone
        customer.company_name = request.form.get("company_name", "").strip()
        customer.gst_number = request.form.get("gst_number", "").strip()
        customer.pan_number = request.form.get("pan_number", "").strip()
        customer.credit_balance = parse_money(request.form.get("credit_balance", 0))
        customer.country_code = request.form.get("country_code", "+91").strip() or "+91"
        customer.country_name = request.form.get("country_name", "India").strip() or "India"
        customer.state = request.form.get("state", "").strip()
        customer.city = request.form.get("city", "").strip()
        customer.pin_code = request.form.get("pin_code", "").strip()
        customer.religion = request.form.get("religion", "").strip()
        customer.gender = request.form.get("gender", "").strip()
        customer.date_of_birth = parse_optional_date(request.form.get("date_of_birth"))
        customer.anniversary_date = parse_optional_date(request.form.get("anniversary_date"))
        customer.email = request.form.get("email", "").strip()
        customer.address = request.form.get("address", "").strip()
        customer.custom_attributes = request.form.get("custom_attributes", "").strip()
        db.session.commit()
        flash("Customer updated.", "success")
        return redirect(url_for("customers"))
    return render_template("customer_edit.html", customer=customer)


@app.route("/customers/<int:customer_id>/delete", methods=["POST"])
@login_required
@role_required("owner", "admin")
def delete_customer(customer_id):
    customer = Customer.query.get_or_404(customer_id)
    if customer.phone == "0000000000":
        flash("The walk-in customer record cannot be deleted.", "error")
        return redirect(url_for("customers"))
    if Transaction.query.filter_by(customer_id=customer.id).count():
        flash("This customer has billing history and cannot be deleted.", "error")
        return redirect(url_for("customers"))
    db.session.delete(customer)
    db.session.commit()
    flash("Customer deleted because there was no billing history.", "success")
    return redirect(url_for("customers"))


@app.route("/customer/<int:customer_id>/history")
@login_required
def customer_history(customer_id):
    customer = Customer.query.get_or_404(customer_id)
    transactions = Transaction.query.filter_by(customer_id=customer.id).order_by(Transaction.created_at.desc()).all()
    return render_template("customer_history.html", customer=customer, transactions=transactions)


@app.route("/api/customers/quick", methods=["POST"])
@login_required
def quick_customer():
    payload = request.get_json(silent=True) or {}
    name = str(payload.get("name", "")).strip()
    phone = str(payload.get("phone", "")).strip()
    gst_number = str(payload.get("gst_number", "")).strip()
    if not name or not phone:
        return jsonify({"error": "Customer name and phone number are required."}), 400
    customer = Customer.query.filter_by(phone=phone).first()
    if customer:
        customer.name = name
    else:
        customer = Customer(name=name, phone=phone)
        db.session.add(customer)
    customer.company_name = str(payload.get("company_name", "")).strip()
    customer.gst_number = gst_number
    customer.pan_number = str(payload.get("pan_number", "")).strip()
    customer.email = str(payload.get("email", "")).strip()
    customer.country_code = str(payload.get("country_code", "+91")).strip() or "+91"
    customer.country_name = str(payload.get("country_name", "India")).strip() or "India"
    customer.state = str(payload.get("state", "")).strip()
    customer.city = str(payload.get("city", "")).strip()
    customer.pin_code = str(payload.get("pin_code", "")).strip()
    customer.gender = str(payload.get("gender", "")).strip()
    customer.date_of_birth = parse_optional_date(payload.get("date_of_birth"))
    customer.anniversary_date = parse_optional_date(payload.get("anniversary_date"))
    customer.address = str(payload.get("address", "")).strip()
    customer.custom_attributes = str(payload.get("custom_attributes", "")).strip()
    db.session.commit()
    return jsonify({"id": customer.id, "name": customer.name, "phone": customer.phone, "gst_number": customer.gst_number or ""})


@app.route("/api/customers/<int:customer_id>/loyalty")
@login_required
def customer_loyalty(customer_id):
    customer = Customer.query.get_or_404(customer_id)
    return jsonify({"customer_id": customer.id, "name": customer.name, "balance": float(money(customer.loyalty_balance))})


@app.route("/api/customers/<int:customer_id>/notes")
@login_required
def customer_notes(customer_id):
    customer = Customer.query.get_or_404(customer_id)
    balances = customer_note_balances(customer.id)
    return jsonify({"customer_id": customer.id, "credit_note": float(balances["credit_note"]), "debit_note": float(balances["debit_note"])})


@app.route("/api/loyalty/otp", methods=["POST"])
@login_required
def issue_loyalty_otp():
    payload = request.get_json(silent=True) or {}
    customer = Customer.query.get(payload.get("customer_id"))
    manager = approved_manager(str(payload.get("admin_password", "")))
    if not customer:
        return jsonify({"error": "Select a customer before redeeming loyalty cashback."}), 400
    if not manager:
        return jsonify({"error": "A valid admin password is required to issue a loyalty OTP."}), 403
    code = f"{secrets.randbelow(1000000):06d}"
    otp = LoyaltyOtp(customer=customer, code_hash=generate_password_hash(code), expires_at=datetime.utcnow() + timedelta(minutes=5), approved_by=manager)
    db.session.add(otp)
    db.session.commit()
    # An SMS/WhatsApp gateway can later deliver this code automatically. This keeps the offline flow usable today.
    return jsonify({"otp": code, "expires_in_minutes": 5, "message": "Share this one-time code with the customer and ask them to confirm it."})


@app.route("/cash-till", methods=["GET", "POST"])
@login_required
def cash_till():
    if request.method == "POST":
        entry = CashTill(
            session_id=get_open_session().id if get_open_session() else None,
            user_id=session.get("user_id"),
            entry_type=request.form["entry_type"],
            amount=parse_money(request.form["amount"]),
            note=request.form["note"].strip(),
        )
        db.session.add(entry)
        db.session.commit()
        flash("Cash till entry saved.", "success")
        return redirect(url_for("cash_till"))
    entries = CashTill.query.order_by(CashTill.created_at.desc()).limit(100).all()
    petty_entries = CashTill.query.filter(CashTill.entry_type == "petty_cash").order_by(CashTill.created_at.desc()).limit(100).all()
    petty_total = db.session.query(func.coalesce(func.sum(CashTill.amount), 0)).filter(CashTill.entry_type == "petty_cash").scalar()
    active_or_latest_session = get_open_session() or StoreSession.query.order_by(StoreSession.opened_at.desc()).first()
    return render_template("cash_till.html", entries=entries, petty_entries=petty_entries, petty_total=money(petty_total), balance=current_cash_balance(), sessions=StoreSession.query.order_by(StoreSession.opened_at.desc()).limit(20).all(), drawer_session=active_or_latest_session, cashier_summary=cashier_session_summary(active_or_latest_session))


@app.route("/sessions/open", methods=["POST"])
@login_required
def open_store_session():
    if get_open_session():
        flash("A store session is already open.", "error")
        return redirect(url_for("cash_till"))
    store_session = StoreSession(opened_by_id=session.get("user_id"), opening_cash=parse_money(request.form["opening_cash"]), note=request.form.get("note", ""))
    db.session.add(store_session)
    db.session.flush()
    db.session.add(CashTill(session_id=store_session.id, user_id=session.get("user_id"), entry_type="cash_in", amount=store_session.opening_cash, note="Opening cash"))
    db.session.commit()
    flash("Store session opened.", "success")
    return redirect(url_for("cash_till"))


@app.route("/sessions/close", methods=["POST"])
@login_required
def close_store_session():
    store_session = get_open_session()
    if not store_session:
        flash("No open session found.", "error")
        return redirect(url_for("cash_till"))
    expected_cash = session_cash_balance(store_session)
    store_session.closing_cash = parse_money(request.form["closing_cash"])
    store_session.closed_by_id = session.get("user_id")
    store_session.closed_at = datetime.utcnow()
    store_session.status = "closed"
    db.session.commit()
    flash("Store session closed. Z-report is ready.", "success")
    return redirect(url_for("z_report", session_id=store_session.id))


@app.route("/sessions/<int:session_id>/z-report")
@login_required
def z_report(session_id):
    store_session = StoreSession.query.get_or_404(session_id)
    entries = CashTill.query.filter_by(session_id=store_session.id).order_by(CashTill.created_at).all()
    sales = Transaction.query.filter_by(session_id=store_session.id, status="completed").filter(Transaction.transaction_type == "sale").all()
    expected_cash = session_cash_balance(store_session)
    variance = money(store_session.closing_cash or 0) - expected_cash if store_session.closing_cash is not None else None
    return render_template("z_report.html", store_session=store_session, entries=entries, sales=sales, expected_cash=expected_cash, variance=variance, cashier_summary=cashier_session_summary(store_session))


@app.route("/operations")
@login_required
def operations():
    bill_query = request.args.get("bill", "").strip()
    phone = request.args.get("phone", "").strip()
    bill_date = request.args.get("date", "").strip()
    amount = request.args.get("amount", "").strip()
    query = Transaction.query.filter(Transaction.status != "held")
    if bill_query:
        query = query.filter(Transaction.bill_number.ilike(f"%{bill_query}%"))
    if phone:
        query = query.join(Customer, Transaction.customer_id == Customer.id).filter(Customer.phone.ilike(f"%{phone}%"))
    if bill_date:
        try:
            selected_date = datetime.strptime(bill_date, "%Y-%m-%d").date()
            query = query.filter(Transaction.created_at >= datetime.combine(selected_date, datetime.min.time()), Transaction.created_at < datetime.combine(selected_date + timedelta(days=1), datetime.min.time()))
        except ValueError:
            flash("Use a valid bill date.", "error")
    if amount:
        query = query.filter(Transaction.total == parse_money(amount))
    bills = query.order_by(Transaction.created_at.desc()).limit(100).all()
    advances = CustomerAdvance.query.order_by(CustomerAdvance.created_at.desc()).limit(20).all()
    return render_template("operations.html", bills=bills, advances=advances, open_session=get_open_session())


@app.route("/operations/advance", methods=["POST"])
@login_required
def customer_advance():
    customer = Customer.query.filter_by(phone=request.form.get("phone", "").strip()).first()
    if not customer:
        flash("Select an existing customer phone number for an advance.", "error")
        return redirect(url_for("operations"))
    amount = parse_money(request.form.get("amount"))
    if amount <= 0:
        flash("Advance amount must be greater than zero.", "error")
        return redirect(url_for("operations"))
    store_session = get_open_session()
    advance = CustomerAdvance(note_number=next_advance_note_number(), customer=customer, session_id=store_session.id if store_session else None, amount=amount, balance=amount, note=request.form.get("note", "").strip(), created_by_id=session.get("user_id"))
    db.session.add(advance)
    db.session.add(CashTill(session_id=store_session.id if store_session else None, user_id=session.get("user_id"), entry_type="cash_in", amount=amount, note=f"Customer advance: {customer.name}"))
    db.session.commit()
    flash(f"Customer advance collected. Advance Note {advance.note_number} generated.", "success")
    return redirect(url_for("print_advance_note", advance_id=advance.id))


@app.route("/advance-note/<int:advance_id>")
@login_required
def print_advance_note(advance_id):
    advance = CustomerAdvance.query.get_or_404(advance_id)
    if not advance.note_number:
        advance.note_number = f"ADV{advance.id:05d}"
        db.session.commit()
    return render_template("advance_note_print.html", advance=advance)


@app.route("/operations/cash-control", methods=["POST"])
@login_required
def cash_control():
    control_type = request.form.get("control_type")
    if control_type not in {"safe_drop", "petty_cash"}:
        flash("Invalid cash control type.", "error")
        return redirect(url_for("cash_till"))
    amount = parse_money(request.form.get("amount"))
    if amount <= 0:
        flash("Amount must be greater than zero.", "error")
        return redirect(url_for("operations"))
    store_session = get_open_session()
    label = "Safe drop" if control_type == "safe_drop" else "Petty cash"
    note = f"{label}: {request.form.get('note', '').strip()}".strip()
    db.session.add(CashTill(session_id=store_session.id if store_session else None, user_id=session.get("user_id"), entry_type=control_type, amount=amount, note=note))
    db.session.commit()
    flash(f"{label} recorded.", "success")
    return redirect(url_for("cash_till"))


def create_return_transaction(original, quantities, payment_method, note, transaction_type="return"):
    returned_items = [(item, max(0, int(quantities.get(str(item.id), 0)))) for item in original.items]
    returned_items = [(item, qty) for item, qty in returned_items if qty]
    if not returned_items:
        return None
    tx = Transaction(
        bill_number=next_bill_number("CN" if transaction_type == "credit_note" else "RET"),
        customer=original.customer,
        cashier_id=session.get("user_id"),
        session_id=get_open_session().id if get_open_session() else None,
        status="completed",
        transaction_type=transaction_type,
        payment_method=payment_method,
        payment_tender="Return against " + (original.bill_number or str(original.id)),
        tax_rate=original.tax_rate,
        original_transaction_id=original.id,
        operational_note=note,
        customer_gst_number=original.customer_gst_number,
    )
    db.session.add(tx)
    db.session.flush()
    subtotal = Decimal("0.00")
    protected_sale_floor = Decimal("0.00")
    for item, qty in returned_items:
        line_total = money(item.unit_price) * qty
        subtotal += line_total
        item.product.stock_level += qty
        db.session.add(InventoryMovement(product=item.product, movement_type="return", quantity=qty, reference=tx.bill_number, note=f"Return against {original.bill_number}"))
        db.session.add(SaleItem(transaction=tx, product=item.product, quantity=qty, unit_cost=item.unit_cost, unit_price=item.unit_price, line_total=line_total))
    taxable = max(Decimal("0.00"), subtotal)
    tx.subtotal = money(subtotal)
    tx.tax_amount = money(taxable * money(tx.tax_rate) / (Decimal("100") + money(tx.tax_rate)))
    tx.total = money(taxable)
    return tx


@app.route("/operations/return/<int:transaction_id>", methods=["GET", "POST"])
@login_required
def bill_return(transaction_id):
    original = Transaction.query.get_or_404(transaction_id)
    if original.status != "completed" or original.transaction_type != "sale":
        flash("Only completed sale bills can be returned.", "error")
        return redirect(url_for("operations"))
    if request.method == "POST":
        tx = create_return_transaction(original, request.form, request.form.get("refund_method", "refund"), request.form.get("note", "").strip())
        if not tx:
            flash("Select at least one item quantity to return.", "error")
            return redirect(request.url)
        db.session.commit()
        flash("Return completed and refund token issued.", "success")
        return redirect(url_for("print_bill", transaction_id=tx.id))
    return render_template("return_exchange.html", original=original, mode="return", products=[])


@app.route("/pos/refund")
@login_required
def pos_refund():
    lookup = request.args.get("bill", "").strip()
    bill = None
    matches = []
    if lookup:
        bill = Transaction.query.filter(
            Transaction.bill_number == lookup,
            Transaction.status == "completed",
            Transaction.transaction_type == "sale",
        ).first()
        if not bill:
            like_lookup = f"%{lookup}%"
            matches = Transaction.query.outerjoin(Customer).outerjoin(SaleItem).outerjoin(Product).filter(
                Transaction.status == "completed",
                Transaction.transaction_type == "sale",
                or_(
                    Transaction.bill_number.ilike(like_lookup),
                    Customer.phone.ilike(like_lookup),
                    Customer.name.ilike(like_lookup),
                    Product.barcode.ilike(like_lookup),
                    Product.name.ilike(like_lookup),
                    Product.article_code.ilike(like_lookup),
                ),
            ).order_by(Transaction.created_at.desc()).distinct().limit(15).all()
    return render_template("refund_bill.html", lookup=lookup, bill=bill, matches=matches)


@app.route("/pos/refund/<int:transaction_id>", methods=["POST"])
@login_required
def complete_pos_refund(transaction_id):
    original = Transaction.query.get_or_404(transaction_id)
    if original.status != "completed" or original.transaction_type != "sale":
        flash("Only completed sale bills can be refunded.", "error")
        return redirect(url_for("pos_refund"))
    tx = create_return_transaction(original, request.form, request.form.get("refund_method", "refund"), request.form.get("note", "").strip())
    if not tx:
        flash("Select at least one item to refund.", "error")
        return redirect(url_for("pos_refund", bill=original.bill_number))
    db.session.commit()
    flash("Refund bill completed.", "success")
    return redirect(url_for("print_bill", transaction_id=tx.id))


@app.route("/operations/exchange/<int:transaction_id>", methods=["GET", "POST"])
@login_required
def item_exchange(transaction_id):
    original = Transaction.query.get_or_404(transaction_id)
    if original.status != "completed" or original.transaction_type != "sale":
        flash("Only completed sale bills can be exchanged.", "error")
        return redirect(url_for("operations"))
    if request.method == "POST":
        return_tx = create_return_transaction(original, request.form, "exchange", request.form.get("note", "").strip())
        new_cart = json.loads(request.form.get("new_cart_json") or "[]")
        if not return_tx or not new_cart:
            db.session.rollback()
            flash("Select returned items and at least one replacement item.", "error")
            return redirect(request.url)
        db.session.flush()
        sale_tx = Transaction(bill_number=next_bill_number("EXC"), customer=original.customer, cashier_id=session.get("user_id"), session_id=get_open_session().id if get_open_session() else None, status="completed", transaction_type="sale", payment_method="exchange", payment_tender=f"Exchange against {original.bill_number}", tax_rate=original.tax_rate, original_transaction_id=original.id, operational_note=request.form.get("note", "").strip(), customer_gst_number=original.customer_gst_number)
        db.session.add(sale_tx)
        db.session.flush()
        subtotal = Decimal("0.00")
        for row in new_cart:
            product = Product.query.get(int(row.get("product_id", 0)))
            qty = int(row.get("quantity", 0))
            if not product or qty <= 0 or product.stock_level < qty:
                db.session.rollback()
                flash("Replacement item is unavailable in the requested quantity.", "error")
                return redirect(request.url)
            line_total = money(product.selling_price) * qty
            subtotal += line_total
            product.stock_level -= qty
            db.session.add(InventoryMovement(product=product, movement_type="exchange_sale", quantity=-qty, reference=sale_tx.bill_number, note=f"Exchange against {original.bill_number}"))
            db.session.add(SaleItem(transaction=sale_tx, product=product, quantity=qty, unit_cost=product.cost_price, unit_price=product.selling_price, line_total=line_total))
        sale_tx.subtotal = money(subtotal)
        sale_tx.tax_amount = money(subtotal * money(sale_tx.tax_rate) / (Decimal("100") + money(sale_tx.tax_rate)))
        sale_tx.total = money(sale_tx.subtotal)
        difference = money(sale_tx.total) - money(return_tx.total)
        sale_tx.payment_tender = f"Exchange difference: {difference}"
        db.session.commit()
        flash(f"Exchange completed. Difference: {difference}.", "success")
        return redirect(url_for("print_bill", transaction_id=sale_tx.id))
    return render_template("return_exchange.html", original=original, mode="exchange", products=active_product_query().order_by(Product.name).limit(120).all())


@app.route("/pos")
@login_required
def pos():
    if setting_enabled("session_controls_enabled", True) and not get_open_session():
        flash("Open the cash session before using POS.", "error")
        return redirect(url_for("cash_till"))
    query = request.args.get("q", "").strip()
    phone = request.args.get("phone", "").strip()
    refund_bill_number = request.args.get("refund_bill", "").strip()
    refund_original = None
    refund_cart = []
    if refund_bill_number:
        refund_original = Transaction.query.filter_by(bill_number=refund_bill_number, status="completed", transaction_type="sale").first()
        if not refund_original:
            flash("Completed sale bill not found for refund.", "error")
        else:
            refund_cart = [{"line_id": f"refund-{item.id}", "product_id": item.product.id, "label": item.product.display_name, "quantity": item.quantity, "price": float(item.unit_price), "cost": float(item.unit_cost), "stock": item.quantity, "hsn": item.product.hsn_code or "", "tax_rate": float(item.product.gst_rate), "image_url": product_image_src(item.product.image_url), "salesperson_id": item.salesperson_id or refund_original.salesperson_id or ""} for item in refund_original.items]
    products_found = product_search(query) if query else active_product_query().order_by(Product.name).limit(80).all()
    customers_found = customer_search(phone) if phone else Customer.query.order_by(Customer.name).limit(50).all()
    held_bills = Transaction.query.filter_by(status="held").order_by(Transaction.created_at.desc()).all()
    recent_bills = Transaction.query.filter_by(status="completed", transaction_type="sale").order_by(Transaction.created_at.desc()).limit(15).all()
    today_start = datetime.combine(date.today(), datetime.min.time())
    today_end = today_start + timedelta(days=1)
    today_bills = Transaction.query.filter(Transaction.status == "completed", Transaction.transaction_type == "sale", Transaction.created_at >= today_start, Transaction.created_at < today_end).order_by(Transaction.created_at.desc()).all()
    categories = [row[0] for row in db.session.query(Product.category).distinct().order_by(Product.category).all() if row[0] and row[0] not in HIDDEN_DEMO_CATEGORIES]
    salespeople = User.query.filter_by(is_active=True, role="salesperson").order_by(User.full_name, User.username).all()
    return render_template("pos.html", products_found=products_found, categories=categories, query=query, phone=phone, customers_found=customers_found, held_bills=held_bills, recent_bills=recent_bills, today_bills=today_bills, tax_rate="5", refund_original=refund_original, refund_cart=refund_cart, salespeople=salespeople, product_image_src=product_image_src)


@app.route("/checkout", methods=["POST"])
@login_required
def checkout():
    if setting_enabled("session_controls_enabled", True) and not get_open_session():
        flash("Open the cash session before completing a bill.", "error")
        return redirect(url_for("cash_till"))
    cart = json.loads(request.form.get("cart_json") or "[]")
    action = request.form.get("action")
    tx_type = request.form.get("transaction_type", "sale")
    payment_method = request.form.get("payment_method")
    payment_tender = request.form.get("payment_tender", "").strip()
    manual_discount = parse_money(request.form.get("discount_amount", 0))
    discount_percent = parse_money(request.form.get("discount_percent", 0))
    coupon_code = request.form.get("coupon_code", "").strip().upper()
    loyalty_redeemed = parse_money(request.form.get("loyalty_redeemed", 0))
    tax_rate = parse_money(request.form.get("tax_rate", 5))
    original_transaction_id = request.form.get("original_transaction_id") or None
    try:
        requested_splits = json.loads(request.form.get("payment_splits_json") or "[]")
    except (TypeError, json.JSONDecodeError):
        requested_splits = []
    if not cart:
        flash("Cart is empty.", "error")
        return redirect(url_for("pos"))
    salesperson_ids = []
    for row in cart:
        salesperson_id = int(row.get("salesperson_id") or 0)
        salesperson = User.query.filter_by(id=salesperson_id, role="salesperson", is_active=True).first()
        if not salesperson:
            flash("Select a valid salesperson for every product line.", "error")
            return redirect(url_for("pos"))
        salesperson_ids.append(salesperson.id)
    primary_salesperson_id = salesperson_ids[0] if salesperson_ids else None
    if action != "hold" and not payment_tender and not requested_splits:
        flash("Payment tender is mandatory.", "error")
        return redirect(url_for("pos"))

    customer = None
    customer_id = request.form.get("customer_id") or None
    if customer_id:
        customer = Customer.query.get(int(customer_id))
    elif request.form.get("new_customer_name") and request.form.get("new_customer_phone"):
        customer = Customer.query.filter_by(phone=request.form["new_customer_phone"].strip()).first()
        if not customer:
            customer = Customer(
                name=request.form["new_customer_name"].strip(),
                phone=request.form["new_customer_phone"].strip(),
                gst_number=request.form.get("customer_gst_number", "").strip(),
            )
            db.session.add(customer)
            db.session.flush()

    if action == "hold":
        held = Transaction(customer=customer, status="held", subtotal=0, tax_rate=tax_rate, held_cart_json=json.dumps(cart), cashier_id=session.get("user_id"), salesperson_id=primary_salesperson_id)
        db.session.add(held)
        db.session.commit()
        flash("Bill held.", "success")
        return redirect(url_for("pos"))
    if (payment_method in {"credit", "credit_note", "debit_note"} or any(split.get("method") in {"credit", "credit_note", "debit_note"} for split in requested_splits)) and not customer:
        flash("Customer is required for Khata, Credit Note, or Debit Note payment.", "error")
        return redirect(url_for("pos"))
    if loyalty_redeemed > 0 and not customer:
        flash("Select a customer before redeeming loyalty cashback.", "error")
        return redirect(url_for("pos"))

    prefix = {"sale": "SALE", "return": "RET", "quotation": "QUO", "credit_note": "CN", "debit_note": "DN"}.get(tx_type, "SALE")
    subtotal = Decimal("0.00")
    protected_sale_floor = Decimal("0.00")
    tx = Transaction(
        bill_number=next_bill_number(prefix),
        customer=customer,
        cashier_id=session.get("user_id"),
        salesperson_id=primary_salesperson_id,
        session_id=get_open_session().id if get_open_session() else None,
        status="completed",
        transaction_type=tx_type,
        payment_method=payment_method,
        payment_tender=payment_tender,
        discount_amount=Decimal("0.00"),
        discount_percent=discount_percent,
        loyalty_redeemed=loyalty_redeemed,
        bill_memo=request.form.get("bill_memo", "").strip(),
        original_transaction_id=int(original_transaction_id) if original_transaction_id else None,
        tax_rate=tax_rate,
        customer_gst_number=request.form.get("customer_gst_number", "").strip() or (customer.gst_number if customer else ""),
    )
    db.session.add(tx)
    db.session.flush()

    for row in cart:
        product = Product.query.get(int(row["product_id"]))
        qty = int(row["quantity"])
        if not product or qty <= 0:
            continue
        if tx_type in ["sale", "quotation", "debit_note"] and product.stock_level < qty and tx_type != "quotation":
            db.session.rollback()
            flash(f"Not enough stock for {product.display_name}.", "error")
            return redirect(url_for("pos"))
        line_total = money(product.selling_price) * qty
        subtotal += line_total
        if tx_type in {"sale", "quotation"}:
            protected_sale_floor += money(product.cost_price) * qty
        if tx_type in ["sale", "debit_note"]:
            product.stock_level -= qty
            db.session.add(InventoryMovement(product=product, movement_type="sale", quantity=-qty, reference=tx.bill_number))
        elif tx_type in ["return", "credit_note"]:
            product.stock_level += qty
            db.session.add(InventoryMovement(product=product, movement_type="return", quantity=qty, reference=tx.bill_number))
        line_salesperson_id = int(row.get("salesperson_id") or primary_salesperson_id)
        db.session.add(SaleItem(transaction=tx, product=product, salesperson_id=line_salesperson_id, quantity=qty, unit_cost=product.cost_price, unit_price=product.selling_price, line_total=line_total))

    coupon, coupon_discount, coupon_error = coupon_discount_for(coupon_code, subtotal)
    if coupon_error:
        db.session.rollback()
        flash(coupon_error, "error")
        return redirect(url_for("pos"))
    if coupon and (manual_discount > 0 or discount_percent > 0):
        db.session.rollback()
        flash("A manual discount cannot be combined with an active coupon.", "error")
        return redirect(url_for("pos"))
    percentage_discount = money(subtotal * max(Decimal("0.00"), discount_percent) / Decimal("100"))
    discount_amount = min(money(subtotal), money(manual_discount) + percentage_discount + coupon_discount)
    maximum_discount = max(Decimal("0.00"), money(subtotal) - money(protected_sale_floor))
    if tx_type in {"sale", "quotation"} and money(subtotal) < money(protected_sale_floor):
        db.session.rollback()
        flash("This bill cannot be sold below the product purchase cost. Check the selling price.", "error")
        return redirect(url_for("pos"))
    if tx_type in {"sale", "quotation"} and discount_amount > maximum_discount:
        db.session.rollback()
        flash(
            f"Discount cannot exceed Rs. {maximum_discount:.2f}.",
            "error",
        )
        return redirect(url_for("pos"))
    taxable = max(Decimal("0.00"), subtotal - discount_amount)
    tx.subtotal = money(subtotal)
    tx.discount_amount = discount_amount
    tx.tax_amount = money(taxable * tax_rate / (Decimal("100") + tax_rate))
    gross_total = money(taxable)
    if loyalty_redeemed > gross_total:
        db.session.rollback()
        flash("Loyalty redemption cannot exceed the bill total.", "error")
        return redirect(url_for("pos"))
    if loyalty_redeemed > 0:
        if loyalty_redeemed > money(customer.loyalty_balance):
            db.session.rollback()
            flash("Customer does not have enough loyalty cashback.", "error")
            return redirect(url_for("pos"))
        manager = approved_manager(request.form.get("loyalty_admin_password", ""))
        otp_code = request.form.get("loyalty_otp", "")
        otp = LoyaltyOtp.query.filter(
            LoyaltyOtp.customer_id == customer.id,
            LoyaltyOtp.used_at.is_(None),
            LoyaltyOtp.expires_at >= datetime.utcnow(),
        ).order_by(LoyaltyOtp.created_at.desc()).first()
        if not manager or not otp or not check_password_hash(otp.code_hash, otp_code):
            db.session.rollback()
            flash("Loyalty redemption needs both a valid customer OTP and admin password.", "error")
            return redirect(url_for("pos"))
        otp.used_at = datetime.utcnow()
    tx.total = money(gross_total - loyalty_redeemed)
    normalized_splits = []
    allowed_methods = {"cash", "upi", "card", "credit", "credit_note", "debit_note"}
    for split in requested_splits:
        method = str(split.get("method", "")).lower()
        amount = parse_money(split.get("amount", 0))
        if method in allowed_methods and amount > 0:
            if method in {"upi", "card"} and not str(split.get("reference", "")).strip():
                db.session.rollback()
                flash(f"{method.upper()} reference number is required.", "error")
                return redirect(url_for("pos"))
            normalized_splits.append({"method": method, "amount": amount, "reference": str(split.get("reference", "")).strip()})
    if not normalized_splits and payment_tender:
        fallback_method = payment_method if payment_method in allowed_methods else "cash"
        normalized_splits = [{"method": fallback_method, "amount": tx.total, "reference": payment_tender}]
    split_total = sum((split["amount"] for split in normalized_splits), Decimal("0.00"))
    if action != "hold" and money(split_total) != money(tx.total):
        db.session.rollback()
        flash("Split payment total must exactly match the amount due.", "error")
        return redirect(url_for("pos"))
    if customer:
        note_balances = customer_note_balances(customer.id)
        credit_note_used = sum((split["amount"] for split in normalized_splits if split["method"] == "credit_note"), Decimal("0.00"))
        debit_note_used = sum((split["amount"] for split in normalized_splits if split["method"] == "debit_note"), Decimal("0.00"))
        if credit_note_used > note_balances["credit_note"] or debit_note_used > note_balances["debit_note"]:
            db.session.rollback()
            flash("Credit Note or Debit Note redemption is more than the available balance.", "error")
            return redirect(url_for("pos"))
    tx.payment_method = normalized_splits[0]["method"] if len(normalized_splits) == 1 else "split"
    tx.payment_tender = " | ".join(f"{split['method'].title()} {split['amount']}: {split['reference']}".strip() for split in normalized_splits)
    for split in normalized_splits:
        db.session.add(PaymentSplit(transaction=tx, method=split["method"], amount=split["amount"], reference=split["reference"]))
    credit_amount = sum((split["amount"] for split in normalized_splits if split["method"] == "credit"), Decimal("0.00"))
    if credit_amount and customer and tx_type == "sale":
        customer.credit_balance = money(customer.credit_balance) + money(credit_amount)
    if customer and tx_type == "sale":
        tx.loyalty_earned = money(tx.total * Decimal("0.05"))
        customer.loyalty_balance = money(customer.loyalty_balance) - loyalty_redeemed + tx.loyalty_earned
    if tx_type in ["return", "credit_note"] and customer:
        customer.credit_balance = max(Decimal("0.00"), money(customer.credit_balance) - tx.total)
    db.session.commit()
    cashback_message = f" 5% cashback of {tx.loyalty_earned} was added to {customer.name}." if tx.loyalty_earned else ""
    flash(f"{tx.transaction_type.replace('_', ' ').title()} saved. Bill {tx.bill_number}.{cashback_message}", "success")
    return redirect(url_for("print_bill", transaction_id=tx.id))


@app.route("/recall/<int:transaction_id>")
@login_required
def recall(transaction_id):
    held = Transaction.query.get_or_404(transaction_id)
    raw_cart = json.loads(held.held_cart_json or "[]")
    recalled_cart = []
    for row in raw_cart:
        product = Product.query.get(int(row["product_id"]))
        if product:
            recalled_cart.append({"line_id": row.get("line_id") or f"recall-{product.id}-{len(recalled_cart)}", "product_id": product.id, "label": product.display_name, "quantity": int(row["quantity"]), "price": float(product.selling_price), "cost": float(product.cost_price), "stock": product.stock_level, "hsn": product.hsn_code or "", "tax_rate": float(product.gst_rate), "image_url": product_image_src(product.image_url), "salesperson_id": row.get("salesperson_id") or ""})
    customer_id = held.customer_id or ""
    customer_label = f"{held.customer.name} | {held.customer.phone}" if held.customer else ""
    tax_rate = str(held.tax_rate)
    db.session.delete(held)
    db.session.commit()
    products_found = active_product_query().order_by(Product.name).limit(80).all()
    customers_found = Customer.query.order_by(Customer.name).limit(50).all()
    held_bills = Transaction.query.filter_by(status="held").order_by(Transaction.created_at.desc()).all()
    categories = [row[0] for row in db.session.query(Product.category).distinct().order_by(Product.category).all() if row[0] and row[0] not in HIDDEN_DEMO_CATEGORIES]
    today_start = datetime.combine(date.today(), datetime.min.time())
    salespeople = User.query.filter_by(is_active=True, role="salesperson").order_by(User.full_name, User.username).all()
    return render_template("pos.html", products_found=products_found, categories=categories, query="", phone="", customers_found=customers_found, held_bills=held_bills, recent_bills=Transaction.query.filter_by(status="completed", transaction_type="sale").order_by(Transaction.created_at.desc()).limit(15).all(), today_bills=Transaction.query.filter(Transaction.status == "completed", Transaction.transaction_type == "sale", Transaction.created_at >= today_start, Transaction.created_at < today_start + timedelta(days=1)).order_by(Transaction.created_at.desc()).all(), tax_rate=tax_rate, recalled_cart=recalled_cart, recalled_customer_id=customer_id, recalled_customer_label=customer_label, salespeople=salespeople, product_image_src=product_image_src)


@app.route("/held/<int:transaction_id>/delete", methods=["POST"])
@login_required
def delete_held_order(transaction_id):
    held = Transaction.query.get_or_404(transaction_id)
    if held.status != "held":
        flash("Only held orders can be deleted.", "error")
        return redirect(url_for("pos"))
    db.session.delete(held)
    db.session.commit()
    flash("Held order deleted.", "success")
    return redirect(url_for("pos"))


@app.route("/bill/<int:transaction_id>")
@login_required
def print_bill(transaction_id):
    tx = Transaction.query.get_or_404(transaction_id)
    return render_template("bill_print.html", tx=tx, gift_receipt=request.args.get("gift") == "1")


@app.route("/void/<int:transaction_id>", methods=["POST"])
@login_required
@role_required("owner", "admin")
def void_bill(transaction_id):
    tx = Transaction.query.get_or_404(transaction_id)
    if tx.status == "void":
        flash("Bill already voided.", "error")
        return redirect(url_for("print_bill", transaction_id=tx.id))
    owner = User.query.get(session.get("user_id"))
    manager_pin = request.form.get("manager_pin", "")
    if not manager_pin or not owner or not check_password_hash(owner.password_hash, manager_pin):
        flash("Manager PIN is required to void a completed bill.", "error")
        return redirect(request.referrer or url_for("operations"))
    tx.status = "void"
    tx.void_reason = request.form.get("void_reason", "").strip()
    tx.voided_by_id = session.get("user_id")
    if tx.transaction_type == "sale":
        for item in tx.items:
            item.product.stock_level += item.quantity
            db.session.add(InventoryMovement(product=item.product, movement_type="void", quantity=item.quantity, reference=tx.bill_number))
    db.session.commit()
    flash("Bill voided by manager.", "success")
    return redirect(url_for("print_bill", transaction_id=tx.id))


@app.route("/inventory-history")
@login_required
def inventory_history():
    product_id = request.args.get("product_id")
    search = request.args.get("q", "").strip()
    query = InventoryMovement.query.join(Product).outerjoin(Transaction, InventoryMovement.reference == Transaction.bill_number).outerjoin(Customer, Transaction.customer_id == Customer.id)
    if product_id:
        query = query.filter(InventoryMovement.product_id == product_id)
    if search:
        like_search = f"%{search}%"
        query = query.filter(or_(
            Product.barcode.ilike(like_search),
            Product.name.ilike(like_search),
            Product.article_code.ilike(like_search),
            InventoryMovement.reference.ilike(like_search),
            Customer.name.ilike(like_search),
            Customer.phone.ilike(like_search),
        ))
    movements = query.order_by(InventoryMovement.created_at.desc()).limit(300).all()
    references = {movement.reference for movement in movements if movement.reference}
    bill_details = {
        transaction.bill_number: transaction
        for transaction in Transaction.query.filter(Transaction.bill_number.in_(references)).all()
    } if references else {}
    movement_staff = {}
    if references:
        for item, transaction, staff in (
            db.session.query(SaleItem, Transaction, User)
            .join(Transaction, SaleItem.transaction_id == Transaction.id)
            .outerjoin(User, SaleItem.salesperson_id == User.id)
            .filter(Transaction.bill_number.in_(references))
            .all()
        ):
            movement_staff[(transaction.bill_number, item.product_id)] = staff
    return render_template(
        "inventory_history.html",
        movements=movements,
        products=Product.query.order_by(Product.name).all(),
        bill_details=bill_details,
        movement_staff=movement_staff,
        selected_product_id=str(product_id or ""),
        search=search,
    )


@app.route("/reports/closing")
@login_required
def closing_report():
    transactions = Transaction.query.filter(Transaction.status == "completed").order_by(Transaction.created_at.desc()).limit(200).all()
    return render_template("closing_report.html", transactions=transactions, cash_balance=current_cash_balance())


@app.route("/data")
@login_required
def data_tools():
    return render_template("data_tools.html")


@app.route("/export/<kind>")
@login_required
def export_data(kind):
    if kind == "customers":
        headers = ["name", "phone", "company_name", "gst_number", "pan_number", "country_code", "country_name", "state", "city", "pin_code", "email", "gender", "date_of_birth", "anniversary_date", "religion", "address", "custom_attributes", "credit_balance"]
        rows = [[c.name, c.phone, c.company_name, c.gst_number, c.pan_number, c.country_code, c.country_name, c.state, c.city, c.pin_code, c.email, c.gender, c.date_of_birth.isoformat() if c.date_of_birth else "", c.anniversary_date.isoformat() if c.anniversary_date else "", c.religion, c.address, c.custom_attributes, c.credit_balance] for c in Customer.query.all()]
    elif kind == "low_stock":
        headers = ["barcode", "name", "article_code", "size", "color", "stock_level", "low_stock_level", "vendor"]
        rows = [[p.barcode, p.name, p.article_code, p.size, p.color, p.stock_level, p.low_stock_level, p.vendor.name if p.vendor else ""] for p in Product.query.filter(Product.stock_level <= Product.low_stock_level).all()]
    elif kind == "vendors":
        headers = ["name", "gst_number", "phone", "email", "address", "state", "pan_number", "bank_details"]
        rows = [[v.name, v.gst_number, v.phone, v.email, v.address, v.state, v.pan_number, v.bank_details] for v in Vendor.query.order_by(Vendor.name).all()]
    else:
        headers = ["barcode", "name", "article_code", "size", "color", "cost_price", "selling_price", "mrp", "stock_level", "gst_rate", "vendor", "hsn_code"]
        rows = [[p.barcode, p.name, p.article_code, p.size, p.color, p.cost_price, p.selling_price, p.selling_price, p.stock_level, p.gst_rate, p.vendor.name if p.vendor else "", p.hsn_code] for p in Product.query.all()]
    return write_csv_response(f"{kind}.csv", headers, rows)


@app.route("/import/products", methods=["POST"])
@login_required
def import_products():
    file = request.files.get("file")
    if not file:
        flash("Upload a CSV file.", "error")
        return redirect(url_for("products"))
    reader = csv.DictReader(io.StringIO(file.read().decode("utf-8-sig")))
    count = 0
    for row in reader:
        vendor = None
        if row.get("vendor"):
            vendor = Vendor.query.filter_by(name=row["vendor"].strip()).first() or Vendor(name=row["vendor"].strip())
            db.session.add(vendor)
            db.session.flush()
        product = Product(
            barcode=row.get("barcode") or next_barcode(),
            name=row.get("name", "").strip(),
            article_code=row.get("article_code", "").strip(),
            size=row.get("size", "").strip(),
            color=row.get("color", "").strip(),
            category=row.get("category", "General").strip() or "General",
            cost_price=parse_money(row.get("cost_price", 0)),
            selling_price=parse_money(row.get("selling_price") or row.get("mrp") or 0),
            stock_level=int(row.get("stock_level") or 0),
            gst_rate=parse_money(row.get("gst_rate", 5)),
            vendor=vendor,
            hsn_code=row.get("hsn_code", ""),
        )
        db.session.add(product)
        count += 1
    db.session.commit()
    flash(f"Imported {count} products.", "success")
    return redirect(url_for("products"))


@app.route("/import/customers", methods=["POST"])
@login_required
def import_customers():
    file = request.files.get("file")
    if not file:
        flash("Upload a CSV file.", "error")
        return redirect(url_for("customers"))
    reader = csv.DictReader(io.StringIO(file.read().decode("utf-8-sig")))
    count = 0
    for row in reader:
        name = row.get("name", "").strip()
        phone = row.get("phone", "").strip()
        if not name or not phone or Customer.query.filter_by(phone=phone).first():
            continue
        db.session.add(Customer(
            name=name,
            phone=phone,
            company_name=row.get("company_name", "").strip(),
            gst_number=row.get("gst_number", "").strip(),
            pan_number=row.get("pan_number", "").strip(),
            country_code=row.get("country_code", "+91").strip() or "+91",
            country_name=row.get("country_name", "India").strip() or "India",
            state=row.get("state", "").strip(),
            city=row.get("city", "").strip(),
            pin_code=row.get("pin_code", "").strip(),
            religion=row.get("religion", "").strip(),
            gender=row.get("gender", "").strip(),
            date_of_birth=parse_optional_date(row.get("date_of_birth")),
            anniversary_date=parse_optional_date(row.get("anniversary_date")),
            email=row.get("email", "").strip(),
            address=row.get("address", "").strip(),
            custom_attributes=row.get("custom_attributes", "").strip(),
            credit_balance=parse_money(row.get("credit_balance", 0)),
        ))
        count += 1
    db.session.commit()
    flash(f"Imported {count} customers.", "success")
    return redirect(url_for("customers"))


@app.route("/import/vendors", methods=["POST"])
@login_required
def import_vendors():
    file = request.files.get("file")
    if not file:
        flash("Upload a CSV file.", "error")
        return redirect(url_for("vendors"))
    reader = csv.DictReader(io.StringIO(file.read().decode("utf-8-sig")))
    count = 0
    for row in reader:
        name = row.get("name", "").strip()
        if not name or Vendor.query.filter_by(name=name).first():
            continue
        db.session.add(
            Vendor(
                name=name,
                gst_number=row.get("gst_number", "").strip(),
                phone=row.get("phone", "").strip(),
                email=row.get("email", "").strip(),
                address=row.get("address", "").strip(),
                state=row.get("state", "").strip(),
                pan_number=row.get("pan_number", "").strip(),
                bank_details=row.get("bank_details", "").strip(),
            )
        )
        count += 1
    db.session.commit()
    flash(f"Imported {count} vendors.", "success")
    return redirect(url_for("vendors"))


@app.route("/seed-test-data")
@login_required
@role_required("owner", "admin")
def seed_test_data():
    for i in range(1, 101):
        phone = f"90000{i:05d}"
        if not Customer.query.filter_by(phone=phone).first():
            customer_name, customer_email = demo_customer_details(i)
            db.session.add(Customer(name=customer_name, phone=phone, country_code="+91", country_name="India", gender=random.choice(["Male", "Female", "Other"]), religion=random.choice(["Hindu", "Muslim", "Christian", "Sikh", "Other"]), email=customer_email))
    vendor = Vendor.query.filter_by(name="Dadlo Fashion Supply House").first() or Vendor(name="Dadlo Fashion Supply House", gst_number="29SAMPLE1234F1Z1", state="Karnataka")
    db.session.add(vendor)
    db.session.flush()
    names = ["Graphic Tee", "Oversized Hoodie", "Cotton Jogger", "Slim Denim", "Casual Shirt", "Polo T-Shirt", "Cargo Pant", "Denim Jacket"]
    colors = ["Black", "White", "Navy", "Olive", "Maroon", "Blue"]
    sizes = ["S", "M", "L", "XL", "32", "34"]
    for i in range(1, 81):
        product = Product(name=random.choice(names), article_code=f"DF-{1000+i}", size=random.choice(sizes), color=random.choice(colors), cost_price=random.randint(250, 1200), selling_price=random.randint(699, 2999), stock_level=random.randint(3, 40), barcode=next_barcode(), gst_rate=5, vendor=vendor, low_stock_level=5)
        db.session.add(product)
    db.session.commit()
    flash("Dummy 100 customers and sample fashion inventory created.", "success")
    return redirect(url_for("data_tools"))


@app.route("/seed-test-bills", methods=["POST"])
@login_required
@role_required("owner", "admin")
def seed_test_bills():
    if Transaction.query.filter(Transaction.bill_number.like("DF-%")).first():
        flash("Two-month test bills already exist. Delete the test database before creating them again.", "error")
        return redirect(url_for("data_tools"))

    products = Product.query.filter(Product.stock_level > 0).all()
    customers = Customer.query.all()
    inventory_created = False
    if not customers:
        for i in range(1, 101):
            customer_name, customer_email = demo_customer_details(i)
            db.session.add(
                Customer(
                    name=customer_name,
                    phone=f"90000{i:05d}",
                    country_code="+91",
                    country_name="India",
                    gender=random.choice(["Male", "Female", "Other"]),
                    religion=random.choice(["Hindu", "Muslim", "Christian", "Sikh", "Other"]),
                    email=customer_email,
                )
            )
        db.session.flush()
        customers = Customer.query.all()

    if not products:
        vendor = Vendor.query.filter_by(name="Dadlo Fashion Supply House").first() or Vendor(
            name="Dadlo Fashion Supply House", gst_number="29SAMPLE1234F1Z1", state="Karnataka"
        )
        db.session.add(vendor)
        db.session.flush()
        names = ["Graphic Tee", "Oversized Hoodie", "Cotton Jogger", "Slim Denim", "Casual Shirt", "Polo T-Shirt", "Cargo Pant", "Denim Jacket"]
        colors = ["Black", "White", "Navy", "Olive", "Maroon", "Blue"]
        sizes = ["S", "M", "L", "XL", "32", "34"]
        for i in range(1, 81):
            db.session.add(
                Product(
                    name=random.choice(names),
                    article_code=f"DF-{1000+i}",
                    size=random.choice(sizes),
                    color=random.choice(colors),
                    cost_price=random.randint(250, 1200),
                    selling_price=random.randint(699, 2999),
                    stock_level=random.randint(12, 40),
                    barcode=next_barcode(),
                    gst_rate=5,
                    vendor=vendor,
                    low_stock_level=5,
                )
            )
        db.session.flush()
        products = Product.query.filter(Product.stock_level > 0).all()
        inventory_created = True

    bill_count = 0
    now = datetime.now()
    for days_ago in range(60):
        sale_date = now - timedelta(days=days_ago)
        for bill_index in range(random.randint(1, 3)):
            available_products = [product for product in products if product.stock_level > 0]
            if not available_products:
                break

            sale_time = sale_date.replace(
                hour=random.randint(10, 20), minute=random.randint(0, 59), second=random.randint(0, 59), microsecond=0
            )
            selected_products = random.sample(available_products, min(len(available_products), random.randint(1, 4)))
            transaction = Transaction(
                bill_number=f"DF-{sale_time.strftime('%Y%m%d')}-{bill_index + 1:02d}",
                customer=random.choice(customers),
                cashier_id=current_user().id,
                status="completed",
                transaction_type="sale",
                payment_method="upi",
                payment_tender="Test UPI",
                tax_rate=Decimal("5.00"),
                created_at=sale_time,
            )
            db.session.add(transaction)
            subtotal = Decimal("0.00")

            for product in selected_products:
                quantity = random.randint(1, min(2, product.stock_level))
                unit_price = money(product.selling_price)
                line_total = money(unit_price * quantity)
                subtotal += line_total
                product.stock_level -= quantity
                transaction.items.append(
                    SaleItem(
                        product=product,
                        quantity=quantity,
                        unit_cost=money(product.cost_price),
                        unit_price=unit_price,
                        line_total=line_total,
                    )
                )
                db.session.add(
                    InventoryMovement(
                        product=product,
                        movement_type="test_sale",
                        quantity=-quantity,
                        reference=transaction.bill_number,
                        note="Generated 60-day sales data",
                        created_at=sale_time,
                    )
                )

            discount_amount = money(subtotal * Decimal(random.choice(["0", "0", "0.03", "0.05"])))
            taxable_amount = subtotal - discount_amount
            tax_amount = money(taxable_amount * Decimal("0.05"))
            transaction.subtotal = money(subtotal)
            transaction.discount_amount = discount_amount
            transaction.tax_amount = tax_amount
            transaction.total = money(taxable_amount + tax_amount)
            bill_count += 1

    db.session.commit()
    message = f"Created {bill_count} completed test bills across the last 60 days."
    if inventory_created:
        message += " Dummy fashion inventory and customers were also created."
    flash(message, "success")
    return redirect(url_for("data_tools"))


@app.route("/reset-demo-data", methods=["POST"])
@login_required
@role_required("owner", "admin")
def reset_demo_data():
    # Clear business records only. Staff login accounts are intentionally retained.
    db.session.query(SaleItem).delete()
    db.session.query(InventoryMovement).delete()
    db.session.query(Transaction).delete()
    db.session.query(CashTill).delete()
    db.session.query(StoreSession).delete()
    db.session.query(Product).delete()
    db.session.query(Customer).delete()
    db.session.query(Vendor).delete()
    db.session.flush()

    vendors = []
    for index, name in enumerate(demo_vendor_rows(), start=1):
        vendor = Vendor(name=name, gst_number=f"29DFV{index:07d}F1Z{index % 10}", state="Karnataka", phone=f"08040{index:05d}", email=f"sales{index}@vendor.example.com", pan_number=f"DFV{index:07d}K")
        vendors.append(vendor)
        db.session.add(vendor)
    customer_rows = [
        ("Aarav Sharma", "9876543210"), ("Ananya Patel", "9865321470"), ("Meera Reddy", "9845012345"), ("Kabir Singh", "9811122233"), ("Priya Nair", "9898987654"),
        ("Rohan Mehta", "9822012345"), ("Diya Verma", "9900012345"), ("Ishaan Gupta", "9888801234"), ("Kavya Das", "9833301234"), ("Vivaan Khan", "9855501234"),
    ]
    customers = []
    for index, (name, phone) in enumerate(customer_rows, start=1):
        customer = Customer(name=name, phone=phone, country_code="+91", country_name="India", gender="Female" if index % 2 == 0 else "Male", email=f"{name.lower().replace(' ', '.')}@example.com")
        customers.append(customer)
        db.session.add(customer)

    product_names = ["Cotton Crew T-Shirt", "Slim Fit Formal Shirt", "Linen Casual Shirt", "Polo Collar T-Shirt", "Oversized Graphic Tee", "Denim Jacket", "Bomber Jacket", "Cotton Hoodie", "Zip-Up Sweatshirt", "Chino Trouser", "Slim Fit Denim", "Cargo Pant", "Cotton Jogger", "Formal Trouser", "Track Pant", "Printed Kurti", "Rayon Kurti", "Cotton Saree Blouse", "Casual Top", "Longline Shrug", "Pleated Skirt", "Denim Skirt", "Cotton Palazzo", "Leggings", "Summer Dress", "Floral Dress", "Casual Blazer", "Waistcoat", "V-Neck Sweater", "Cardigan", "Checked Shirt", "Striped Shirt", "Oxford Shirt", "Cargo Shorts", "Denim Shorts", "Puffer Jacket", "Windcheater", "Henley T-Shirt", "Round Neck T-Shirt", "Mandarin Collar Shirt", "Linen Trouser", "Wide Leg Pant", "Ankle Length Jeans", "Tapered Jeans", "Cropped Hoodie", "Basic Tank Top", "Printed Shirt", "Casual Co-ord Set", "Office Wear Top", "Weekend Jacket"]
    colors = ["Black", "White", "Navy", "Olive", "Maroon", "Blue", "Beige", "Grey"]
    sizes = ["S", "M", "L", "XL", "32", "34", "36"]
    products = []
    for index, name in enumerate(product_names, start=1):
        cost = Decimal(random.randint(350, 1500))
        product = Product(name=name, article_code=f"DF-{1000 + index}", size=random.choice(sizes), color=random.choice(colors), cost_price=cost, selling_price=cost + Decimal(random.choice([400, 500, 600, 700, 900])), stock_level=650, barcode=next_barcode(), gst_rate=Decimal("5.00"), vendor=random.choice(vendors), low_stock_level=25)
        products.append(product)
        db.session.add(product)
    db.session.flush()
    for product in products:
        db.session.add(InventoryMovement(product=product, movement_type="opening", quantity=650, reference="Demo opening stock", note="One-year demo data"))

    bill_count = 0
    now = datetime.now()
    for days_ago in range(365):
        sale_date = now - timedelta(days=days_ago)
        for bill_index in range(random.randint(6, 10)):
            available_products = [product for product in products if product.stock_level > 2]
            if not available_products:
                break
            sale_time = sale_date.replace(hour=random.randint(10, 20), minute=random.randint(0, 59), second=random.randint(0, 59), microsecond=0)
            selected_products = random.sample(available_products, min(len(available_products), random.randint(1, 3)))
            transaction = Transaction(bill_number=f"DF-{sale_time.strftime('%Y%m%d')}-{bill_index + 1:02d}", customer=random.choice(customers), cashier_id=current_user().id, status="completed", transaction_type="sale", payment_method="upi", payment_tender="UPI", tax_rate=Decimal("5.00"), created_at=sale_time)
            db.session.add(transaction)
            subtotal = Decimal("0.00")
            for product in selected_products:
                quantity = random.randint(1, 2)
                unit_price = money(product.selling_price)
                line_total = money(unit_price * quantity)
                subtotal += line_total
                product.stock_level -= quantity
                transaction.items.append(SaleItem(product=product, quantity=quantity, unit_cost=money(product.cost_price), unit_price=unit_price, line_total=line_total))
                db.session.add(InventoryMovement(product=product, movement_type="sale", quantity=-quantity, reference=transaction.bill_number, note="One-year demo sale", created_at=sale_time))
            discount_amount = money(subtotal * Decimal(random.choice(["0", "0", "0.02", "0.03"])))
            taxable_amount = subtotal - discount_amount
            transaction.subtotal = money(subtotal)
            transaction.discount_amount = discount_amount
            transaction.tax_amount = money(taxable_amount * Decimal("0.05"))
            transaction.total = money(taxable_amount + transaction.tax_amount)
            bill_count += 1

    db.session.commit()
    flash(f"Old business data deleted. Created 50 products, 10 customers, and {bill_count} bills across one year.", "success")
    return redirect(url_for("dashboard", period="last_year"))


@app.route("/fresh-start", methods=["POST"])
@login_required
@role_required("owner", "admin")
def fresh_start():
    admin_password = request.form.get("admin_password", "")
    admin = current_user()
    if not admin or not check_password_hash(admin.password_hash, admin_password):
        flash("Admin password is required for Fresh Start.", "error")
        return redirect(url_for("staff_accounts"))

    db.session.query(PaymentSplit).delete()
    db.session.query(SaleItem).delete()
    db.session.query(InventoryMovement).delete()
    db.session.query(CustomerAdvance).delete()
    db.session.query(LoyaltyOtp).delete()
    db.session.query(Transaction).delete()
    db.session.query(CashTill).delete()
    db.session.query(StoreSession).delete()
    db.session.query(Coupon).delete()
    db.session.query(Product).delete()
    db.session.query(Customer).delete()
    db.session.query(Vendor).delete()
    db.session.query(AccountSwitchLog).delete()
    db.session.commit()
    flash("Fresh Start completed. Staff logins and store settings are kept; all business data is cleared.", "success")
    return redirect(url_for("dashboard"))


def seed_demo_data():
    default_staff = [
        ("admin", "admin123", "admin", "Safa Admin", "ADM001", "9000010001", "admin@safaclothing.in"),
        ("cashier", "cashier123", "cashier", "Safa Cashier", "CSH001", "9000010002", "cashier@safaclothing.in"),
        ("sales1", "sales123", "salesperson", "Ayaan Khan", "SP001", "9000010101", "ayaan@safaclothing.in"),
        ("sales2", "sales123", "salesperson", "Imran Shaikh", "SP002", "9000010102", "imran@safaclothing.in"),
        ("sales3", "sales123", "salesperson", "Rizwan Ahmed", "SP003", "9000010103", "rizwan@safaclothing.in"),
        ("sales4", "sales123", "salesperson", "Sana Fathima", "SP004", "9000010104", "sana@safaclothing.in"),
        ("sales5", "sales123", "salesperson", "Naveed Ali", "SP005", "9000010105", "naveed@safaclothing.in"),
    ]
    for username, password, role, full_name, employee_id, phone, email in default_staff:
        user = User.query.filter_by(username=username).first()
        if not user:
            user = User(username=username, password_hash=generate_password_hash(password))
            db.session.add(user)
        user.role = role
        user.full_name = full_name
        user.employee_id = employee_id
        user.phone = phone
        user.email = email
        user.is_active = True
    if not Customer.query.filter_by(phone="0000000000").first():
        db.session.add(Customer(name="Walk-in Customer", phone="0000000000", credit_balance=0, country_code="+91", country_name="India"))
    db.session.commit()


def ensure_user_profile_columns():
    # This migration is only needed for earlier local SQLite databases.
    # New PostgreSQL deployments create the complete model schema directly.
    if db.engine.dialect.name != "sqlite":
        return
    existing_columns = {row[1] for row in db.session.execute(text('PRAGMA table_info("user")')).all()}
    for name, column_type in {"full_name": "VARCHAR(120)", "employee_id": "VARCHAR(50)", "phone": "VARCHAR(30)", "email": "VARCHAR(120)"}.items():
        if name not in existing_columns:
            db.session.execute(text(f'ALTER TABLE "user" ADD COLUMN {name} {column_type}'))
    db.session.commit()


def ensure_transaction_operation_columns():
    columns = {column["name"] for column in inspect(db.engine).get_columns("transaction")}
    additions = {
        "original_transaction_id": "INTEGER",
        "operational_note": "VARCHAR(255)",
        "salesperson_id": "INTEGER",
    }
    for name, column_type in additions.items():
        if name not in columns:
            db.session.execute(text(f'ALTER TABLE "transaction" ADD COLUMN {name} {column_type}'))
    db.session.commit()


def ensure_sale_item_salesperson_column():
    columns = {column["name"] for column in inspect(db.engine).get_columns("sale_item")}
    if "salesperson_id" not in columns:
        db.session.execute(text("ALTER TABLE sale_item ADD COLUMN salesperson_id INTEGER"))
    db.session.commit()


def ensure_product_category_column():
    columns = {column["name"] for column in inspect(db.engine).get_columns("product")}
    if "category" not in columns:
        db.session.execute(text("ALTER TABLE product ADD COLUMN category VARCHAR(80) DEFAULT 'General'"))
    db.session.execute(text("UPDATE product SET category = 'General' WHERE category IS NULL OR category = ''"))
    db.session.commit()


def ensure_loyalty_and_payment_columns():
    customer_columns = {column["name"] for column in inspect(db.engine).get_columns("customer")}
    if "loyalty_balance" not in customer_columns:
        db.session.execute(text("ALTER TABLE customer ADD COLUMN loyalty_balance NUMERIC(10, 2) DEFAULT 0"))
    transaction_columns = {column["name"] for column in inspect(db.engine).get_columns("transaction")}
    additions = {
        "discount_percent": "NUMERIC(5, 2) DEFAULT 0",
        "loyalty_redeemed": "NUMERIC(10, 2) DEFAULT 0",
        "loyalty_earned": "NUMERIC(10, 2) DEFAULT 0",
        "bill_memo": "VARCHAR(500)",
    }
    for name, column_type in additions.items():
        if name not in transaction_columns:
            db.session.execute(text(f'ALTER TABLE "transaction" ADD COLUMN {name} {column_type}'))
    db.session.commit()


def ensure_customer_profile_columns():
    columns = {column["name"] for column in inspect(db.engine).get_columns("customer")}
    additions = {
        "company_name": "VARCHAR(160)",
        "pan_number": "VARCHAR(20)",
        "state": "VARCHAR(80)",
        "city": "VARCHAR(80)",
        "pin_code": "VARCHAR(20)",
        "date_of_birth": "DATE",
        "anniversary_date": "DATE",
        "custom_attributes": "VARCHAR(500)",
    }
    for name, column_type in additions.items():
        if name not in columns:
            db.session.execute(text(f"ALTER TABLE customer ADD COLUMN {name} {column_type}"))
    db.session.commit()


def ensure_customer_advance_note_column():
    columns = {column["name"] for column in inspect(db.engine).get_columns("customer_advance")}
    if "note_number" not in columns:
        db.session.execute(text("ALTER TABLE customer_advance ADD COLUMN note_number VARCHAR(40)"))
    db.session.commit()


def bootstrap_database():
    db.create_all()
    ensure_user_profile_columns()
    ensure_transaction_operation_columns()
    ensure_sale_item_salesperson_column()
    ensure_product_category_column()
    ensure_loyalty_and_payment_columns()
    ensure_customer_profile_columns()
    ensure_customer_advance_note_column()
    seed_demo_data()


if os.environ.get("VERCEL") != "1" or os.environ.get("RUN_DB_BOOTSTRAP") == "1":
    with app.app_context():
        bootstrap_database()


if __name__ == "__main__":
    app.run(debug=True, port=int(os.environ.get("PORT", "5000")))
