from flask import Flask, render_template, redirect, url_for, request, flash, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, SelectField, IntegerField, FloatField, DateField
from wtforms.validators import DataRequired, Email, EqualTo, Length
from datetime import datetime, timedelta, date
import requests
from flask import send_file
import pandas as pd
from io import BytesIO
app = Flask(__name__)
app.config.from_object('config.Config')

# --- Extensions ---
db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)

# --- MODELS ---

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), default='customer')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Customer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), unique=True, nullable=False)
    # New fields added per request
    nin = db.Column(db.String(50), nullable=False)  # National ID
    tin = db.Column(db.String(50))                   # Tax ID
    contact = db.Column(db.String(100))              # Additional Contact/Emergency
    address = db.Column(db.String(200))
    user = db.relationship('User', backref='profile')

class Vehicle(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    model = db.Column(db.String(100), nullable=False)
    # Updated choices: Tuk Tuk, Trucks, Bajaj
    type = db.Column(db.String(50)) 
    year = db.Column(db.Integer)      
    color = db.Column(db.String(50))  
    quantity = db.Column(db.Integer, default=0) 
    purchase_price = db.Column(db.Float)
    selling_price = db.Column(db.Float, nullable=False)
    
    # New specifications added per request
    chassis_number = db.Column(db.String(100))
    engine_number = db.Column(db.String(100))
    reg_number = db.Column(db.String(50)) # Registration Number
    
    @property
    def is_available(self):
        return self.quantity > 0

class Sale(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.DateTime, default=datetime.utcnow)
    customer_id = db.Column(db.Integer, db.ForeignKey('customer.id'))
    vehicle_id = db.Column(db.Integer, db.ForeignKey('vehicle.id'))
    type = db.Column(db.String(20)) 
    total_amount = db.Column(db.Float)
    down_payment = db.Column(db.Float, default=0)
    balance = db.Column(db.Float, default=0)
    duration_months = db.Column(db.Integer)
    monthly_installment = db.Column(db.Float)
    status = db.Column(db.String(20), default='Active')
    next_payment_due = db.Column(db.DateTime)
    remarks = db.Column(db.String(255)) # NEW FIELD ADDED
    
    customer = db.relationship('Customer', backref='sales')
    vehicle = db.relationship('Vehicle', backref='sale')
class Payment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.DateTime, default=datetime.utcnow)
    sale_id = db.Column(db.Integer, db.ForeignKey('sale.id'))
    amount = db.Column(db.Float, nullable=False)
    method = db.Column(db.String(50)) 
    reference = db.Column(db.String(100))
    status = db.Column(db.String(20), default='Completed') 
    sale = db.relationship('Sale', backref='payments')
# --- MODELS (Add this after Payment Model) ---

class Service(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    vehicle_id = db.Column(db.Integer, db.ForeignKey('vehicle.id'))
    customer_id = db.Column(db.Integer, db.ForeignKey('customer.id'))
    description = db.Column(db.String(200), nullable=False)
    cost = db.Column(db.Float, nullable=False)
    date = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    vehicle = db.relationship('Vehicle', backref='services')
    customer = db.relationship('Customer', backref='services')

# --- FORMS (Add this after existing Forms) ---

class ServiceForm(FlaskForm):
    vehicle_id = SelectField('Vehicle', coerce=int, validators=[DataRequired()])
    description = StringField('Description (e.g., Oil Change, Brake Pad)', validators=[DataRequired()])
    cost = FloatField('Service Cost (UGX)', validators=[DataRequired()])
    date = DateField('Date', validators=[DataRequired()])
    submit = SubmitField('Save Service')
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# --- FORMS ---

class LoginForm(FlaskForm):
    email = StringField('Email Address', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired()])
    submit = SubmitField('Login')

class AddCustomerForm(FlaskForm):
    name = StringField('Full Name', validators=[DataRequired()])
    email = StringField('Email (For Login)', validators=[DataRequired(), Email()])
    phone = StringField('Phone Number', validators=[DataRequired()])
    # Updated Fields
    nin = StringField('NIN (National ID)', validators=[DataRequired()])
    tin = StringField('TIN (Tax PIN)')
    contact = StringField('Alternative Contact')
    address = StringField('Address', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=4)])
    submit = SubmitField('Register Customer')

class VehicleForm(FlaskForm):
    model = StringField('Model Name', validators=[DataRequired()])
    # Updated choices
    type = SelectField('Type', choices=[('Tuk Tuk', 'Tuk Tuk'), ('Trucks', 'Trucks'), ('Bajaj', 'Bajaj')])
    year = IntegerField('Year of Manufacture', validators=[DataRequired()])
    color = StringField('Color', validators=[DataRequired()])
    quantity = IntegerField('Number of Products', validators=[DataRequired()])
    purchase_price = FloatField('Cost Price (UGX)', validators=[DataRequired()])
    selling_price = FloatField('Selling Price (UGX)', validators=[DataRequired()])
    # New Fields
    chassis_number = StringField('Chassis Number')
    engine_number = StringField('Engine Number')
    reg_number = StringField('Registration Number')
    submit = SubmitField('Add Vehicle')

class SaleForm(FlaskForm):
    customer_id = SelectField('Customer', coerce=int, validators=[DataRequired()])
    vehicle_id = SelectField('Vehicle', coerce=int, validators=[DataRequired()])
    sale_type = SelectField('Sale Type', choices=[('Cash', 'Full Cash'), ('Credit', 'Credit / Installments')])
    down_payment = FloatField('Initial Deposit (UGX)', default=0)
    duration = IntegerField('Duration (Months)', default=12)
    submit = SubmitField('Create Agreement')

# --- FORMS ---

class MobilePaymentForm(FlaskForm):
    amount = FloatField('Amount (UGX)', validators=[DataRequired()])
    
    # Updated choices to include 'Cash'
    # Also changed label from 'Network' to 'Payment Method'
    network = SelectField('Payment Method', choices=[
        ('Cash', 'Cash'),
        ('MTN Mobile Money', 'MTN Mobile Money'),
        ('Airtel Money', 'Airtel Money')
    ])
    
    phone = StringField('Mobile Number')
    submit = SubmitField('Record Payment')

# --- ROUTES ---

@app.route('/')
def index():
    if current_user.is_authenticated:
        if current_user.role == 'admin':
            return redirect(url_for('dashboard'))
        else:
            return redirect(url_for('customer_portal'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user and user.check_password(form.password.data):
            login_user(user)
            if user.role == 'admin':
                return redirect(url_for('dashboard'))
            else:
                return redirect(url_for('customer_portal'))
        flash('Invalid credentials', 'danger')
    return render_template('login.html', form=form)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# --- ADMIN ROUTES ---

@app.route('/dashboard')
@login_required
def dashboard():
    if current_user.role != 'admin': abort(403)
    
    # --- 1. METRICS CALCULATIONS ---

    # 1. Total Outstanding Balance (Total Debt owed by customers)
    total_outstanding = db.session.query(db.func.sum(Sale.balance)).scalar() or 0

    # 2. Total Company Balance (Actual Revenue/Cash Received)
    total_company_balance = db.session.query(db.func.sum(Payment.amount)).scalar() or 0

    # 3. Total Personal Balance (Sum of all 'Bal Me')
    # Logic: Sum of the profit portion that has NOT been paid yet.
    bal_me_sum = 0
    all_sales = Sale.query.all()
    for sale in all_sales:
        # Calculate Profit for this sale
        profit = sale.total_amount - sale.vehicle.purchase_price
        # If there is a balance remaining
        if sale.balance > 0:
            # The amount owed to "Me" is the unpaid portion of the profit.
            # It cannot exceed the actual profit made.
            bal_me_sum += min(profit, sale.balance)
    
    total_personal_balance = bal_me_sum

    # 4. Total Tuk-Tuks Sold
    tuktuks_sold = db.session.query(Sale).join(Vehicle).filter(Vehicle.type == 'Tuk Tuk').count()

    # 5. Total Services Done
        # 5. Total Services Done
    services_done = Service.query.count() 

    # --- 2. NOTIFICATIONS: Overdue Payments ---
    today = datetime.utcnow()
    overdue_sales = Sale.query.filter(
        Sale.type == 'Credit',
        Sale.status == 'Active',
        Sale.balance > 0,
        Sale.next_payment_due < today
    ).all()

    # --- 3. SEARCH & FILTER LOGIC ---
    query_term = request.args.get('q', '')
    start_date_str = request.args.get('start_date')
    end_date_str = request.args.get('end_date')

    payments_q = Payment.query.join(Sale).join(Customer).order_by(Payment.date.desc())

    if query_term:
        term = f"%{query_term}%"
        payments_q = payments_q.filter(
            db.or_(
                Customer.name.ilike(term),
                Payment.reference.ilike(term)
            )
        )

    if start_date_str and end_date_str:
        start = datetime.strptime(start_date_str, '%Y-%m-%d')
        end = datetime.strptime(end_date_str, '%Y-%m-%d')
        end = datetime.combine(end, datetime.max.time())
        payments_q = payments_q.filter(Payment.date >= start, Payment.date <= end)

    payments = payments_q.limit(50).all()

    return render_template('dashboard.html', 
                           total_company_balance=total_company_balance,
                           total_outstanding=total_outstanding,
                           total_personal_balance=total_personal_balance, # This now holds "Bal Me"
                           tuktuks_sold=tuktuks_sold,
                           services_done=services_done,
                           payments=payments,
                           overdue_sales=overdue_sales)
@app.route('/customers')
@login_required
def customer_list():
    if current_user.role != 'admin': abort(403)
    customers = Customer.query.all()
    return render_template('customer_list.html', customers=customers)

@app.route('/customers/add', methods=['GET', 'POST'])
@login_required
def add_customer():
    if current_user.role != 'admin': abort(403)
    form = AddCustomerForm()
    if form.validate_on_submit():
        user = User(name=form.name.data, email=form.email.data, role='customer')
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.flush()
        
        # Updated Customer creation with new fields
        customer = Customer(
            user_id=user.id, 
            name=form.name.data, 
            phone=form.phone.data, 
            nin=form.nin.data,
            tin=form.tin.data,
            contact=form.contact.data,
            address=form.address.data
        )
        db.session.add(customer)
        db.session.commit()
        flash(f'Customer {form.name.data} added successfully!', 'success')
        return redirect(url_for('customer_list'))
    return render_template('add_customer.html', form=form)
# --- ADMIN ROUTES (Add/Edit/Delete Customers) ---

@app.route('/customers/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit_customer(id):
    if current_user.role != 'admin': abort(403)
    customer = Customer.query.get_or_404(id)
    
    # Pre-fill form with existing customer data
    form = AddCustomerForm(obj=customer)
    
    if form.validate_on_submit():
        # Update Customer fields
        customer.name = form.name.data
        customer.phone = form.phone.data
        customer.nin = form.nin.data
        customer.tin = form.tin.data
        customer.contact = form.contact.data
        customer.address = form.address.data
        
        # Update Associated User fields (Login credentials)
        customer.user.name = form.name.data
        customer.user.email = form.email.data
        
        # Only update password if a new one is provided
        if form.password.data:
            customer.user.set_password(form.password.data)
            
        db.session.commit()
        flash(f'Customer {form.name.data} updated successfully!', 'success')
        return redirect(url_for('customer_list'))
        
    return render_template('edit_customer.html', form=form, customer=customer)

@app.route('/customers/<int:id>/delete', methods=['POST'])
@login_required
def delete_customer(id):
    if current_user.role != 'admin': abort(403)
    customer = Customer.query.get_or_404(id)
    
    # Safety Check: Prevent deletion if customer has sales records
    if customer.sales:
        flash(f'Cannot delete customer "{customer.name}" because they have active sales records.', 'danger')
    else:
        # Delete user account as well to clean up DB
        db.session.delete(customer.user) 
        db.session.delete(customer)
        db.session.commit()
        flash('Customer deleted successfully!', 'success')
        
    return redirect(url_for('customer_list'))
@app.route('/customer/<int:id>')
@login_required
def customer_details(id):
    if current_user.role != 'admin': abort(403)
    
    customer = Customer.query.get_or_404(id)
    
    # Get all sales for this customer with their vehicles
    sales = Sale.query.filter_by(customer_id=id).all()
    
    # Prepare data for the table
    sales_data = []
    for sale in sales:
        # Get the most recent payment for this sale
        last_payment = Payment.query.filter_by(sale_id=sale.id).order_by(Payment.date.desc()).first()
        
        # Calculate Total Paid
        total_paid = db.session.query(db.func.sum(Payment.amount)).filter_by(sale_id=sale.id).scalar() or 0

        sales_data.append({
            'sale': sale,
            'vehicle': sale.vehicle,
            'last_payment_date': last_payment.date if last_payment else None,
            'last_payment_amount': last_payment.amount if last_payment else 0,
            'total_paid': total_paid,
            'balance': sale.balance,
            'remarks': sale.remarks or '-' # Handle empty remarks
        })
        
    return render_template('customer_details.html', customer=customer, sales=sales_data)
@app.route('/inventory')
@login_required
def inventory():
    vehicles = Vehicle.query.all()
    return render_template('inventory.html', vehicles=vehicles)

@app.route('/inventory/add', methods=['GET', 'POST'])
@login_required
def add_vehicle():
    if current_user.role != 'admin': abort(403)
    form = VehicleForm()
    if form.validate_on_submit():
        # Updated Vehicle creation with new fields
        new_vehicle = Vehicle(
            model=form.model.data,
            type=form.type.data,
            year=form.year.data,
            color=form.color.data,
            quantity=form.quantity.data,
            purchase_price=form.purchase_price.data,
            selling_price=form.selling_price.data,
            chassis_number=form.chassis_number.data,
            engine_number=form.engine_number.data,
            reg_number=form.reg_number.data
        )
        db.session.add(new_vehicle)
        db.session.commit()
        flash('Vehicle batch added', 'success')
        return redirect(url_for('inventory'))
    return render_template('add_vehicle.html', form=form)
# --- ADMIN ROUTES (Edit/Delete/Restock Vehicles) ---

@app.route('/inventory/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit_vehicle(id):
    if current_user.role != 'admin': abort(403)
    vehicle = Vehicle.query.get_or_404(id)
    form = VehicleForm(obj=vehicle)
    
    if form.validate_on_submit():
        # Update all fields
        vehicle.model = form.model.data
        vehicle.type = form.type.data
        vehicle.year = form.year.data
        vehicle.color = form.color.data
        vehicle.quantity = form.quantity.data # <--- This handles Restocking
        vehicle.purchase_price = form.purchase_price.data
        vehicle.selling_price = form.selling_price.data
        vehicle.chassis_number = form.chassis_number.data
        vehicle.engine_number = form.engine_number.data
        vehicle.reg_number = form.reg_number.data
        
        db.session.commit()
        flash(f'Vehicle "{vehicle.model}" updated successfully!', 'success')
        return redirect(url_for('inventory'))
        
    return render_template('edit_vehicle.html', form=form, vehicle=vehicle)

@app.route('/inventory/<int:id>/delete', methods=['POST'])
@login_required
def delete_vehicle(id):
    if current_user.role != 'admin': abort(403)
    vehicle = Vehicle.query.get_or_404(id)
    
    # Safety Check: Prevent deletion if vehicle has sales records
    if vehicle.sale:
        flash(f'Cannot delete "{vehicle.model}" because it has associated sales.', 'danger')
    else:
        db.session.delete(vehicle)
        db.session.commit()
        flash('Vehicle deleted successfully!', 'success')
        
    return redirect(url_for('inventory'))
@app.route('/sales/new', methods=['GET', 'POST'])
@login_required
def new_sale():
    form = SaleForm()
    form.customer_id.choices = [(c.id, f"{c.name} - {c.phone}") for c in Customer.query.all()]
    # Only show vehicles with quantity > 0
    form.vehicle_id.choices = [(v.id, f"{v.model} ({v.type}) - UGX {v.selling_price:,.0f} [Stock: {v.quantity}]") for v in Vehicle.query.filter(Vehicle.quantity > 0).all()]
    
    if form.validate_on_submit():
        vehicle = Vehicle.query.get(form.vehicle_id.data)
        customer = Customer.query.get(form.customer_id.data)
        total_price = vehicle.selling_price
        down = form.down_payment.data if form.sale_type.data == 'Credit' else total_price
        balance = total_price - down
        installment = 0
        
        # Initialize next payment due date
        next_due = None 

        if form.sale_type.data == 'Credit':
            installment = balance / form.duration.data
            # Set due date to 1 month from purchase
            next_due = datetime.utcnow() + timedelta(days=30)

        sale = Sale(
            customer_id=form.customer_id.data,
            vehicle_id=vehicle.id,
            type=form.sale_type.data,
            total_amount=total_price,
            down_payment=down,
            balance=balance,
            duration_months=form.duration.data,
            monthly_installment=installment,
            next_payment_due=next_due
        )
        
        # Decrement Stock
        vehicle.quantity -= 1
        
        db.session.add(sale)
        db.session.flush()
        
        if down > 0:
            db.session.add(Payment(sale_id=sale.id, amount=down, method='Cash', reference='Deposit'))

        db.session.commit()
        flash('Sale agreement created!', 'success')
        return redirect(url_for('dashboard'))
        
    return render_template('new_sale.html', form=form)

# --- DOCUMENTS ---

@app.route('/agreement/<int:sale_id>')
@login_required
def view_agreement(sale_id):
    sale = Sale.query.get_or_404(sale_id)
    start_date = sale.date
    end_date = start_date + timedelta(days=sale.duration_months * 30) 
    return render_template('agreement.html', sale=sale, start_date=start_date, end_date=end_date)

# --- CUSTOMER PORTAL ROUTES ---

@app.route('/portal')
@login_required
def customer_portal():
    profile = Customer.query.filter_by(user_id=current_user.id).first()
    if not profile:
        flash("Profile not found. Please contact Admin.", "danger")
        logout_user()
        return redirect(url_for('login'))
    sales = Sale.query.filter_by(customer_id=profile.id).all()
    return render_template('customer_portal.html', profile=profile, sales=sales)

@app.route('/portal/pay/<int:id>', methods=['GET', 'POST'])
@login_required
def customer_pay(id):
    sale = Sale.query.get_or_404(id)
    form = MobilePaymentForm()
    profile = Customer.query.filter_by(user_id=current_user.id).first()
    if sale.customer_id != profile.id:
        abort(403)

    if sale.balance <= 0:
        flash("This account is fully paid up.", "info")
        return redirect(url_for('customer_portal'))

    if form.validate_on_submit():
        if form.amount.data > sale.balance:
            flash("Amount exceeds remaining balance.", "warning")
        else:
            payment = Payment(
                sale_id=sale.id,
                amount=form.amount.data,
                method=form.network.data,
                reference=f"TXN-{datetime.now().strftime('%Y%m%d%H%M%S')}",
                status='Completed'
            )
            sale.balance -= form.amount.data
            
            # If payment is made, update the next due date to 30 days from now
            # (Optional: Logic might differ based on strictness of schedule vs actual payment date)
            if sale.balance > 0:
                sale.next_payment_due = datetime.utcnow() + timedelta(days=30)
            
            if sale.balance == 0: 
                sale.status = 'Completed'
                sale.next_payment_due = None
            
            db.session.add(payment)
            db.session.commit()
            flash("Payment Successful!", "success")
            return redirect(url_for('view_receipt', payment_id=payment.id))
            
    return render_template('customer_payment.html', sale=sale, form=form)

@app.route('/receipt/<int:payment_id>')
@login_required
def view_receipt(payment_id):
    payment = Payment.query.get_or_404(payment_id)
    profile = Customer.query.filter_by(user_id=current_user.id).first()
    if current_user.role == 'admin':
        pass
    elif payment.sale.customer_id != profile.id:
        abort(403)
    return render_template('receipt.html', payment=payment)

@app.route('/setup_admin')
def setup_admin():
    if not User.query.filter_by(email='admin@keronmotors.com').first():
        admin = User(name='Admin', email='admin@keronmotors.com', role='admin')
        admin.set_password('admin123')
        db.session.add(admin)
        db.session.commit()
        return "Admin created: admin@keronmotors.com / admin123"
    return "Admin exists."

# --- PESAPAL INTEGRATION ROUTES ---

@app.route('/portal/pay_pesapal/<int:sale_id>', methods=['POST'])
@login_required
def initiate_pesapal_payment(sale_id):
    sale = Sale.query.get_or_404(sale_id)
    profile = Customer.query.filter_by(user_id=current_user.id).first()
    
    if sale.customer_id != profile.id or sale.balance <= 0:
        abort(403)

    amount = float(request.form.get('amount'))
    phone = request.form.get('phone')
    currency = 'UGX'
    
    # 1. Get Access Token
    token_response = requests.post(
        'https://pay.pesapal.com/v3/api/Auth/RequestToken',
        json={
            'consumer_key': app.config['PESAPAL_CONSUMER_KEY'],
            'consumer_secret': app.config['PESAPAL_CONSUMER_SECRET']
        }
    )
    
    if token_response.status_code != 200:
        print("PesaPal Token Error:", token_response.text)
        flash("Failed to connect to PesaPal. Check Credentials.", "danger")
        return redirect(url_for('customer_pay', id=sale_id))
        
    access_token = token_response.json().get('token')

    # 2. Submit Order
    pending_payment = Payment(
        sale_id=sale.id,
        amount=amount,
        method='PesaPal',
        reference='',
        status='Pending'
    )
    db.session.add(pending_payment)
    db.session.flush() 

    # --- NEW: BUILD BILLING ADDRESS ---
    customer = sale.customer
    user = current_user
    
    name_parts = customer.name.split()
    first_name = name_parts[0]
    last_name = name_parts[-1] if len(name_parts) > 1 else "" 

    billing_address = {
        "email_address": user.email,
        "phone_number": phone, 
        "first_name": first_name,
        "last_name": last_name,
        "line_1": customer.address,
        "city": "Kampala",
        "state": "Central",
        "country_code": "UG",
        "postal_code": "256"
    }

    payload = {
        'id': str(pending_payment.id),
        'currency': currency,
        'amount': amount,
        'description': f'Payment for Sale #{sale.id} - {sale.vehicle.model}',
        'callback_url': app.config['PESAPAL_CALLBACK_URL'],
        'redirect_mode': '', 
        'notification_mode': 'GET',
        'billing_address': billing_address
    }

    headers = {
        'Authorization': f'Bearer {access_token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }

    order_response = requests.post(
        'https://pay.pesapal.com/v3/api/Transactions/SubmitOrderRequest',
        json=payload,
        headers=headers
    )

    print("PesaPal Order Status Code:", order_response.status_code)
    print("PesaPal Order Response:", order_response.text)

    if order_response.status_code == 200:
        data = order_response.json()
        
        if 'error' in data:
            db.session.rollback()
            flash(f"PesaPal Error: {data.get('error')}", "danger")
            return redirect(url_for('customer_pay', id=sale_id))

        redirect_url = data.get('redirect_url')
        
        if redirect_url:
            pending_payment.reference = data.get('order_tracking_id')
            db.session.commit()
            return redirect(redirect_url)
        else:
            db.session.rollback()
            flash("Payment Failed: No redirect URL received from PesaPal.", "danger")
            return redirect(url_for('customer_pay', id=sale_id))
    else:
        db.session.rollback()
        flash("PesaPal Payment Failed to initialize.", "danger")
        return redirect(url_for('customer_pay', id=sale_id))

@app.route('/pesapal/callback', methods=['GET'])
@login_required
def pesapal_callback():
    tracking_id = request.args.get('OrderTrackingId')
    payment_id = request.args.get('OrderMerchantReference') 

    token_response = requests.post(
        'https://pay.pesapal.com/v3/api/Auth/RequestToken',
        json={
            'consumer_key': app.config['PESAPAL_CONSUMER_KEY'],
            'consumer_secret': app.config['PESAPAL_CONSUMER_SECRET']
        }
    )
    access_token = token_response.json().get('token')

    status_response = requests.post(
        'https://pay.pesapal.com/v3/api/Transactions/GetTransactionStatus',
        json={'orderTrackingId': tracking_id},
        headers={'Authorization': f'Bearer {access_token}', 'Content-Type': 'application/json'}
    )

    if status_response.status_code == 200:
        status_data = status_response.json()
        payment_status = status_data.get('payment_status')
        
        payment = Payment.query.get(int(payment_id))
        
        if payment and payment.status == 'Pending':
            if payment_status == 'COMPLETED':
                payment.status = 'Completed'
                payment.reference = tracking_id
                sale = payment.sale
                sale.balance -= payment.amount
                
                # Update next due date logic for Pesapal callbacks
                if sale.balance > 0:
                     sale.next_payment_due = datetime.utcnow() + timedelta(days=30)
                else:
                     sale.status = 'Completed'
                     sale.next_payment_due = None

                db.session.commit()
                flash("PesaPal Payment Successful!", "success")
                return redirect(url_for('view_receipt', payment_id=payment.id))
            else:
                payment.status = 'Failed'
                db.session.commit()
                flash("Payment Failed or Cancelled.", "danger")
                return redirect(url_for('customer_pay', id=payment.sale_id))

    return redirect(url_for('customer_portal'))

# --- AIRTEL MONEY INTEGRATION ROUTES ---

@app.route('/portal/pay_airtel/<int:sale_id>', methods=['POST'])
@login_required
def initiate_airtel_payment(sale_id):
    sale = Sale.query.get_or_404(sale_id)
    profile = Customer.query.filter_by(user_id=current_user.id).first()
    
    if sale.customer_id != profile.id or sale.balance <= 0:
        abort(403)

    amount = float(request.form.get('amount'))
    phone = request.form.get('phone')
    currency = 'UGX'
    
    pending_payment = Payment(
        sale_id=sale.id,
        amount=amount,
        method='Airtel Money',
        reference='',
        status='Pending'
    )
    db.session.add(pending_payment)
    db.session.flush() 

    transaction_id = str(pending_payment.id) + str(datetime.now().strftime('%S'))

    payload = {
        "country": "UG",
        "currency": currency,
        "amount": amount,
        "msisdn": phone,
        "client_ref": transaction_id,
        "transaction_ref": transaction_id,
        "callback_url": app.config['AIRTEL_CALLBACK_URL']
    }

    headers = {
        'Content-Type': 'application/json',
        'X-Airtel-Merchant-Code': app.config['AIRTEL_MERCHANT_CODE'], 
        'X-Airtel-Transaction-Id': transaction_id
    }

    if app.config.get('AIRTEL_API_KEY') and app.config.get('AIRTEL_API_KEY') != 'YOUR_AIRTEL_API_KEY':
        headers['Authorization'] = f'Bearer {app.config["AIRTEL_API_KEY"]}'

    print("--- Airtel Request ---")
    print("Payload:", payload)
    print("Headers:", headers)

    order_response = requests.post(
        'https://secure.airtel.ug/api/v1/ministatement/push', 
        json=payload,
        headers=headers
    )

    print("Airtel Response Status:", order_response.status_code)
    print("Airtel Response Body:", order_response.text)

    try:
        if order_response.status_code == 200:
            data = order_response.json()
            pending_payment.reference = transaction_id
            db.session.commit()
            flash("Airtel USSD Prompt Sent. Check your phone.", "info")
            return redirect(url_for('customer_pay', id=sale_id))
        else:
            if app.config['AIRTEL_PIN'] == 'YOUR_AIRTEL_PIN':
                 flash("TEST MODE: Airtel Payment Request Sent (Keys not configured yet).", "warning")
                 return redirect(url_for('customer_pay', id=sale_id))
            else:
                db.session.rollback()
                flash("Airtel Payment Failed.", "danger")
                return redirect(url_for('customer_pay', id=sale_id))
    except Exception as e:
        print("Airtel Error:", e)
        flash("Error connecting to Airtel.", "danger")
        return redirect(url_for('customer_pay', id=sale_id))

@app.route('/airtel/callback', methods=['GET', 'POST'])
@login_required
def airtel_callback():
    data = request.get_json() if request.method == 'POST' else request.args
    transaction_id = data.get('transaction_ref') if request.method == 'POST' else data.get('transaction_ref')
    
    if transaction_id:
        payment = Payment.query.filter_by(status='Pending').order_by(Payment.date.desc()).first()
        
        if payment and payment.status == 'Pending':
            if data.get('status') == 'SUCCESS':
                payment.status = 'Completed'
                payment.reference = transaction_id
                sale = payment.sale
                sale.balance -= payment.amount
                
                if sale.balance > 0:
                    sale.next_payment_due = datetime.utcnow() + timedelta(days=30)
                else:
                    sale.status = 'Completed'
                    sale.next_payment_due = None
                    
                db.session.commit()
                flash("Airtel Payment Verified!", "success")
                return redirect(url_for('view_receipt', payment_id=payment.id))
            else:
                payment.status = 'Failed'
                db.session.commit()

    return redirect(url_for('customer_portal'))
    # --- REPORTS ROUTES ---

@app.route('/reports/sales')
@login_required
def sales_report():
    if current_user.role != 'admin': abort(403)
    
    # Get Date Filters
    start_date_str = request.args.get('start_date')
    end_date_str = request.args.get('end_date')

    query = Sale.query.join(Customer).join(Vehicle).order_by(Sale.date.desc())

    if start_date_str and end_date_str:
        start = datetime.strptime(start_date_str, '%Y-%m-%d')
        end = datetime.strptime(end_date_str, '%Y-%m-%d')
        end = datetime.combine(end, datetime.max.time())
        query = query.filter(Sale.date >= start, Sale.date <= end)
    
    sales = query.all()
    
    report_data = []
    for sale in sales:
        total_price = sale.total_amount
        cost_price = sale.vehicle.purchase_price
        amount_paid = total_price - sale.balance
        total_balance = sale.balance
        
        # Logic for Splitting Balance based on your sample:
        # Sample: Total Due 2.5M = 1.6M (Company) + 0.9M (Personal)
        # Profit = Total Price - Cost Price = 12.5M - 11.6M = 0.9M
        # Balance for Me = The profit portion still owed by customer.
        # Balance for Company = The remaining debt (Cost portion).
        
        profit = total_price - cost_price
        if total_balance > 0:
            balance_for_me = min(profit, total_balance)
        else:
            balance_for_me = 0
            
        balance_for_company = total_balance - balance_for_me

        # Determine Sale Type label
        sale_type_label = "Loan" if sale.type == 'Credit' else "Cash"
        
        report_data.append({
            "Client Name": sale.customer.name,
            "NIN": sale.customer.nin,
            "ENGINE SIZE": sale.vehicle.model, # Using Vehicle Model as Engine Size proxy
            "Engine Number": sale.vehicle.engine_number or '',
            "Chassis Number": sale.vehicle.chassis_number or '',
            "Reg Number": sale.vehicle.reg_number or '',
            "Sale Type": sale_type_label,
            "COST PRICE": cost_price,
            "Date Purchased": sale.date.strftime('%d/%m/%Y'),
            "Total Price": total_price,
            "Amount Paid": amount_paid,
            "Total Balance": total_balance,
            "Balance for Company": balance_for_company,
            "Balance for Me": balance_for_me,
            "CONTACT": sale.customer.contact if sale.customer.contact else sale.customer.phone,
            "TIN": sale.customer.tin or ''
        })
        
    return render_template('sales_report.html', sales=report_data, now=datetime.now())

@app.route('/reports/sales/excel')
@login_required
def export_sales_excel():
    if current_user.role != 'admin': abort(403)
    
    # Get Date Filters
    start_date_str = request.args.get('start_date')
    end_date_str = request.args.get('end_date')

    query = Sale.query.join(Customer).join(Vehicle).order_by(Sale.date.desc())

    if start_date_str and end_date_str:
        start = datetime.strptime(start_date_str, '%Y-%m-%d')
        end = datetime.strptime(end_date_str, '%Y-%m-%d')
        end = datetime.combine(end, datetime.max.time())
        query = query.filter(Sale.date >= start, Sale.date <= end)
    
    sales = query.all()
    
    data = []
    for sale in sales:
        total_price = sale.total_amount
        cost_price = sale.vehicle.purchase_price
        total_balance = sale.balance
        profit = total_price - cost_price
        
        if total_balance > 0:
            balance_for_me = min(profit, total_balance)
        else:
            balance_for_me = 0
            
        balance_for_company = total_balance - balance_for_me
        sale_type_label = "Loan" if sale.type == 'Credit' else "Cash"

        data.append({
            "Client Name": sale.customer.name,
            "NIN": sale.customer.nin,
            "ENGINE SIZE": sale.vehicle.model,
            "Engine Number": sale.vehicle.engine_number,
            "Chassis Number": sale.vehicle.chassis_number,
            "Reg Number": sale.vehicle.reg_number,
            "Sale Type": sale_type_label,
            "COST PRICE": cost_price,
            "Date Purchased": sale.date.strftime('%d/%m/%Y'),
            "Total Price": total_price,
            "Amount Paid": total_price - total_balance,
            "Total Balance": total_balance,
            "Balance for Company": balance_for_company,
            "Balance for Me": balance_for_me,
            "CONTACT": sale.customer.contact if sale.customer.contact else sale.customer.phone,
            "TIN": sale.customer.tin
        })
        
    df = pd.DataFrame(data)
    
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Sales Report')
        
    output.seek(0)
    
    filename_suffix = f"_{start_date_str}_to_{end_date_str}" if start_date_str else ""
    return send_file(
        output, 
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True, 
        download_name=f'sales_report{filename_suffix}.xlsx'
    )
# --- SERVICES ROUTES ---

@app.route('/services')
@login_required
def list_services():
    if current_user.role != 'admin': abort(403)
    # Fetch all services joined with vehicle and customer info
    services = Service.query.order_by(Service.date.desc()).all()
    return render_template('services.html', services=services)

@app.route('/services/add', methods=['GET', 'POST'])
@login_required
def add_service():
    if current_user.role != 'admin': abort(403)
    form = ServiceForm()
    # Populate vehicle dropdown (Model | Reg | Type)
    form.vehicle_id.choices = [(v.id, f"{v.model} - {v.reg_number or 'No Reg'} ({v.type})") for v in Vehicle.query.all()]
    
    if form.validate_on_submit():
        vehicle = Vehicle.query.get(form.vehicle_id.data)
        
        new_service = Service(
            vehicle_id=form.vehicle_id.data,
            customer_id=vehicle.sale[0].customer_id if vehicle.sale else None, # Try to link to customer if vehicle sold
            description=form.description.data,
            cost=form.cost.data,
            date=form.date.data
        )
        db.session.add(new_service)
        db.session.commit()
        flash('Service record added successfully!', 'success')
        return redirect(url_for('list_services'))
        
    return render_template('add_service.html', form=form)
# ... (all your previous code remains above this) ...

if __name__ == '__main__':
    # Add these 3 lines:
    with app.app_context():
        db.create_all()  # This creates all the tables based on your Models
        print("Database tables created successfully.")
    
    app.run(debug=True)