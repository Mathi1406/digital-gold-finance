import random
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
import app.models  # noqa: F401
from app.models.auth import Permission, Role, RolePermission, User
from app.models.commerce import Order, OrderItem, Payment, Product
from app.models.customer import Customer
from app.models.gold import GoldAccount, GoldRate, GoldTransaction
from app.models.organization import Branch, Staff
from app.models.scheme import Scheme, SchemeEnrolment, SchemeInstalment
from app.models.system import ActivityLog, Notification
from app.permissions.rbac import ROLE_PERMISSIONS_MAP

settings = get_settings()

FIRST_NAMES = [
    "Aarav", "Ananya", "Vihaan", "Diya", "Aditya", "Kavya", "Rohan", "Meera", "Arjun", "Priya",
    "Karthik", "Divya", "Siddharth", "Nandini", "Vikram", "Lakshmi", "Nikhil", "Shruti", "Pranav", "Sneha",
    "Rahul", "Pooja", "Suresh", "Revathi", "Deepak", "Aishwarya", "Manish", "Harini", "Gaurav", "Swathi",
]
LAST_NAMES = [
    "Sharma", "Iyer", "Nair", "Patel", "Reddy", "Kulkarni", "Mehta", "Rao", "Verma", "Subramanian",
    "Menon", "Gupta", "Joshi", "Krishnan", "Desai", "Bhat", "Agarwal", "Pillai", "Choudhary", "Rajan",
]
CITIES = [
    ("Chennai", "Tamil Nadu", "600001"),
    ("Bengaluru", "Karnataka", "560001"),
    ("Mumbai", "Maharashtra", "400001"),
    ("Hyderabad", "Telangana", "500001"),
    ("Coimbatore", "Tamil Nadu", "641001"),
    ("Kochi", "Kerala", "682001"),
    ("Pune", "Maharashtra", "411001"),
    ("Jaipur", "Rajasthan", "302001"),
]


def _svg_jewellery(label: str, color: str = "#C6A15B") -> str:
    svg = (
        f"<svg xmlns='http://www.w3.org/2000/svg' width='320' height='220' viewBox='0 0 320 220'>"
        f"<rect width='320' height='220' fill='#101B2D'/>"
        f"<circle cx='160' cy='96' r='44' fill='none' stroke='{color}' stroke-width='8'/>"
        f"<polygon points='160,36 172,54 160,64 148,54' fill='#F5EEDB'/>"
        f"<text x='160' y='175' text-anchor='middle' fill='#F7F6F2' font-family='Georgia,serif' font-size='15'>{label}</text>"
        f"</svg>"
    )
    import base64
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


def seed_database(db: Session) -> None:
    if db.query(Role).count() > 0:
        return

    rng = random.Random(42)
    today = date.today()
    now = datetime.now(timezone.utc)

    # 1. Roles & Permissions
    perm_objs: dict[str, Permission] = {}
    all_codes = sorted({c for codes in ROLE_PERMISSIONS_MAP.values() for c in codes})
    for code in all_codes:
        mod = code.split(":")[0]
        p = Permission(code=code, module=mod, description=f"Permission {code}")
        db.add(p)
        perm_objs[code] = p
    db.flush()

    role_objs: dict[str, Role] = {}
    role_meta = [
        ("Super Admin", "Super Administrator", "Full unrestricted access to all CRM, finance, and RBAC modules"),
        ("Admin", "Branch Administrator", "Manage customers, gold accounts, rates, products, orders, schemes, reports"),
        ("Operation Staff", "Operation Staff", "Customer onboarding, gold account viewing, order processing, scheme enrolment"),
        ("Finance Staff", "Finance Staff", "Payment collection, reconciliation, and financial reporting"),
        ("Customer", "Customer Portal User", "View own profile, gold accounts, orders, payments, and schemes"),
    ]
    for name, disp, desc in role_meta:
        r = Role(name=name, display_name=disp, description=desc, is_system=True)
        db.add(r)
        db.flush()
        role_objs[name] = r
        for code in ROLE_PERMISSIONS_MAP[name]:
            db.add(RolePermission(role_id=r.id, permission_id=perm_objs[code].id))
    db.flush()

    # 2. Branches
    branches = [
        Branch(branch_code="BR-001", name="Chennai Flagship Vault", city="Chennai", state="Tamil Nadu", address="142 Cathedral Road, Gopalapuram", phone="044-28110001"),
        Branch(branch_code="BR-002", name="Bengaluru Indiranagar Hub", city="Bengaluru", state="Karnataka", address="88 100ft Road, Indiranagar", phone="080-41120002"),
        Branch(branch_code="BR-003", name="Mumbai BKC Treasury", city="Mumbai", state="Maharashtra", address="24 Bandra Kurla Complex", phone="022-66130003"),
    ]
    db.add_all(branches)
    db.flush()

    # 3. Demo Users & 5 Staff
    demo_pw_hash = hash_password(settings.DEMO_USER_PASSWORD)
    staff_specs = [
        ("admin@demo.com", "Vikramaditya Menon", "Super Admin", "Executive", branches[0], "+91-9800000001"),
        ("manager@demo.com", "Nandini Subramanian", "Admin", "Operations", branches[0], "+91-9800000002"),
        ("operations@demo.com", "Karthik Rajan", "Operation Staff", "Customer Desk", branches[1], "+91-9800000003"),
        ("finance@demo.com", "Priya Deshmukh", "Finance Staff", "Treasury & Finance", branches[2], "+91-9800000004"),
        ("advisor@demo.com", "Rohan Kulkarni", "Operation Staff", "Wealth Advisory", branches[1], "+91-9800000005"),
    ]
    staff_list: list[Staff] = []
    user_by_email: dict[str, User] = {}
    for idx, (email, name, role_name, dept, br, phone) in enumerate(staff_specs, start=1):
        u = User(
            email=email,
            full_name=name,
            mobile_number=phone,
            password_hash=demo_pw_hash,
            role_id=role_objs[role_name].id,
            is_active=True,
            is_demo=True,
        )
        db.add(u)
        db.flush()
        user_by_email[email] = u
        st = Staff(
            staff_code=f"STF-{idx:04d}",
            user_id=u.id,
            branch_id=br.id,
            full_name=name,
            email=email,
            mobile_number=phone,
            department=dept,
            joining_date=today - timedelta(days=365 + idx * 30),
            status="Active",
        )
        db.add(st)
        staff_list.append(st)
    db.flush()

    # Demo Customer Login User
    demo_cust_user = User(
        email="customer@demo.com",
        full_name="Ananya Sharma",
        mobile_number="+91-9800010001",
        password_hash=demo_pw_hash,
        role_id=role_objs["Customer"].id,
        is_active=True,
        is_demo=True,
    )
    db.add(demo_cust_user)
    db.flush()
    admin_user = user_by_email["admin@demo.com"]

    # 4. Gold Rates (Current + 15 days history for trend chart)
    base_rates = {"24K": Decimal("13000.00"), "22K": Decimal("12000.00"), "18K": Decimal("9800.00"), "Silver": Decimal("180.00")}
    rate_seq = 1
    for days_ago in range(14, 0, -1):
        d = today - timedelta(days=days_ago)
        for purity, base_val in base_rates.items():
            delta = Decimal(str(rng.randint(-120, 140))) if purity != "Silver" else Decimal(str(rng.randint(-5, 6)))
            db.add(GoldRate(
                rate_code=f"RATE-{rate_seq:05d}",
                metal_type="Silver" if purity == "Silver" else "Gold",
                purity=purity,
                rate_per_gram=base_val + delta,
                effective_date=d,
                effective_time=time(9, 30, 0),
                status="Inactive",
                is_demo=True,
                created_by_user_id=admin_user.id,
            ))
            rate_seq += 1

    for purity, val in base_rates.items():
        db.add(GoldRate(
            rate_code=f"RATE-{rate_seq:05d}",
            metal_type="Silver" if purity == "Silver" else "Gold",
            purity=purity,
            rate_per_gram=val,
            effective_date=today,
            effective_time=time(9, 30, 0),
            status="Active",
            is_demo=True,
            created_by_user_id=admin_user.id,
        ))
        rate_seq += 1
    db.flush()

    # 5. 100 Fictional Customers
    customers: list[Customer] = []
    for i in range(1, 101):
        city, state, pin = rng.choice(CITIES)
        if i == 1:
            name = "Ananya Sharma"
            email = "customer@demo.com"
            mobile = "+91-9800010001"
            u_id = demo_cust_user.id
            kyc = "Verified"
            verif = "Verified"
            c_status = "Active"
        else:
            fn = rng.choice(FIRST_NAMES)
            ln = rng.choice(LAST_NAMES)
            name = f"{fn} {ln}"
            email = f"{fn.lower()}.{ln.lower()}.{i}@example.com"
            mobile = f"+91-98000{i:05d}"
            u_id = None
            kyc = rng.choices(["Verified", "Pending", "Submitted"], weights=[65, 20, 15])[0]
            verif = "Verified" if kyc == "Verified" else "Unverified"
            c_status = rng.choices(["Active", "Inactive"], weights=[88, 12])[0]

        reg_date = today - timedelta(days=rng.randint(1, 320))
        c = Customer(
            customer_code=f"CUST-{i:05d}",
            user_id=u_id,
            assigned_staff_id=rng.choice(staff_list).id,
            branch_id=rng.choice(branches).id,
            full_name=name,
            mobile_number=mobile,
            email=email,
            date_of_birth=date(rng.randint(1972, 2001), rng.randint(1, 12), rng.randint(1, 28)),
            gender=rng.choice(["Female", "Male"]),
            address=f"{rng.randint(10, 450)}, MG Road, Sector {rng.randint(1, 25)}",
            city=city,
            state=state,
            pincode=pin,
            registration_date=reg_date,
            customer_type=rng.choices(["Retail", "HNI", "Corporate"], weights=[75, 20, 5])[0],
            customer_status=c_status,
            kyc_status=kyc,
            verification_status=verif,
            verification_date=reg_date + timedelta(days=2) if verif == "Verified" else None,
            document_type="Demo ID Card",
            document_reference=f"DEMO-DOC-{i:05d}",
        )
        db.add(c)
        customers.append(c)
    db.flush()

    # 6. 120 Digital Gold Accounts
    gold_accounts: list[GoldAccount] = []
    purities = ["22K", "24K", "18K"]
    for i in range(1, 121):
        cust = customers[i - 1] if i <= 100 else rng.choice(customers[:40])
        purity = "22K" if i == 1 else ("24K" if i == 101 else rng.choice(purities))
        open_date = cust.registration_date + timedelta(days=rng.randint(0, 10))
        acc = GoldAccount(
            account_code=f"GA-{i:05d}",
            account_number=f"AUG-{purity}-{i:06d}",
            customer_id=cust.id,
            account_type=f"{purity} Gold",
            gold_purity=purity,
            opening_date=min(open_date, today),
            opening_balance=Decimal("0.0000"),
            current_balance=Decimal("0.0000"),
            total_purchased_gold=Decimal("0.0000"),
            total_redeemed_gold=Decimal("0.0000"),
            account_status="Active" if i % 25 != 0 else "Frozen",
        )
        db.add(acc)
        gold_accounts.append(acc)
    db.flush()

    # 7. 500 Gold Transactions (keep balances non-negative!)
    txn_seq = 1
    for idx in range(500):
        acc = gold_accounts[idx % len(gold_accounts)]
        rate = base_rates[acc.gold_purity]
        bal = Decimal(str(acc.current_balance))
        if idx < 240 or bal < Decimal("2.0000"):
            t_type = rng.choice(["Purchase", "Credit", "Purchase"])
            grams = Decimal(str(round(rng.uniform(0.5, 8.5), 4)))
            new_bal = (bal + grams).quantize(Decimal("0.0001"))
            if t_type == "Purchase":
                acc.total_purchased_gold = (Decimal(str(acc.total_purchased_gold)) + grams).quantize(Decimal("0.0001"))
        else:
            t_type = rng.choice(["Redemption", "Debit"])
            grams = Decimal(str(round(rng.uniform(0.2, min(2.0, float(bal) * 0.4)), 4)))
            new_bal = (bal - grams).quantize(Decimal("0.0001"))
            if t_type == "Redemption":
                acc.total_redeemed_gold = (Decimal(str(acc.total_redeemed_gold)) + grams).quantize(Decimal("0.0001"))

        amt = (grams * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        acc.current_balance = new_bal
        t_dt = now - timedelta(days=rng.randint(0, 180), hours=rng.randint(0, 23))
        db.add(GoldTransaction(
            transaction_code=f"TXN-{txn_seq:06d}",
            gold_account_id=acc.id,
            transaction_type=t_type,
            grams=grams,
            rate_per_gram=rate,
            amount=amt,
            balance_before=bal,
            balance_after=new_bal,
            description=f"Demo {t_type} ({acc.gold_purity})",
            transaction_date=t_dt,
            created_by_user_id=admin_user.id,
        ))
        txn_seq += 1
    db.flush()

    # 8. 20 Jewellery Products
    product_specs = [
        ("Royal Antique Gold Necklace", "Gold Necklaces", "Gold", "22K", "34.5000", "32.8000", "1.7000", "24500.00", "8.50"),
        ("Classic Temple Bridal Haram", "Gold Necklaces", "Gold", "22K", "58.2000", "55.0000", "3.2000", "38000.00", "9.00"),
        ("Solitaire Halo Gold Ring", "Gold Rings", "Gold", "18K", "4.8000", "4.2000", "0.6000", "4200.00", "6.00"),
        ("Signet Heritage Band", "Gold Rings", "Gold", "22K", "6.5000", "6.5000", "0.0000", "3800.00", "5.50"),
        ("24K Sovereign Gold Coin 5g", "Gold Coins", "Gold", "24K", "5.0000", "5.0000", "0.0000", "1250.00", "1.00"),
        ("24K Sovereign Gold Coin 10g", "Gold Coins", "Gold", "24K", "10.0000", "10.0000", "0.0000", "2200.00", "1.00"),
        ("24K Lakshmi Gold Coin 2g", "Gold Coins", "Gold", "24K", "2.0000", "2.0000", "0.0000", "650.00", "1.50"),
        ("Rope Twill Gold Chain", "Gold Chains", "Gold", "22K", "16.4000", "16.4000", "0.0000", "9600.00", "6.50"),
        ("Box Link Men's Gold Chain", "Gold Chains", "Gold", "22K", "22.0000", "22.0000", "0.0000", "11800.00", "6.00"),
        ("Delicate Daily Wear Chain", "Gold Chains", "Gold", "18K", "8.2000", "8.2000", "0.0000", "5400.00", "5.00"),
        ("Jhumka Heritage Earrings", "Gold Earrings", "Gold", "22K", "11.5000", "10.9000", "0.6000", "7200.00", "7.50"),
        ("Diamond Studded Drop Earrings", "Gold Earrings", "Gold", "18K", "6.4000", "5.6000", "0.8000", "6800.00", "7.00"),
        ("Peacock Chandbali Earrings", "Gold Earrings", "Gold", "22K", "14.2000", "13.4000", "0.8000", "8900.00", "8.00"),
        ("Kundan Gold Bangle Pair", "Gold Bangles", "Gold", "22K", "28.6000", "26.8000", "1.8000", "18500.00", "8.00"),
        ("Sleek CNC Gold Kada", "Gold Bangles", "Gold", "22K", "18.0000", "18.0000", "0.0000", "10200.00", "6.50"),
        ("Rose Gold Infinity Bangle", "Gold Bangles", "Gold", "18K", "12.4000", "12.1000", "0.3000", "8400.00", "6.00"),
        ("Floral Cocktail Gold Ring", "Gold Rings", "Gold", "18K", "5.9000", "5.1000", "0.8000", "5100.00", "6.50"),
        ("Pearl Choker Gold Necklace", "Gold Necklaces", "Gold", "22K", "24.8000", "21.5000", "3.3000", "16400.00", "7.50"),
        ("Pure Silver Pooja Kalash", "Silver Items", "Silver", "Silver", "150.0000", "150.0000", "0.0000", "3200.00", "3.00"),
        ("Pure Silver Bullion Bar 50g", "Silver Items", "Silver", "Silver", "50.0000", "50.0000", "0.0000", "600.00", "1.00"),
    ]
    products: list[Product] = []
    for idx, (name, cat, metal, pur, gw, nw, sw, mk, wst) in enumerate(product_specs, start=1):
        p = Product(
            product_code=f"PRD-{idx:05d}",
            name=name,
            category=cat,
            metal_type=metal,
            purity=pur,
            gross_weight=Decimal(gw),
            net_weight=Decimal(nw),
            stone_weight=Decimal(sw),
            making_charges=Decimal(mk),
            wastage_percentage=Decimal(wst),
            image_url=_svg_jewellery(cat),
            description=f"Crafted {pur} {metal.lower()} piece from our {cat.lower()} demo collection.",
            availability_status="In Stock" if idx % 7 != 0 else "Low Stock",
        )
        db.add(p)
        products.append(p)
    db.flush()

    # 9. 80 Orders
    orders: list[Order] = []
    order_types = ["Digital Gold Purchase", "Jewellery Purchase", "Gold Redemption", "Gold Exchange"]
    for i in range(1, 81):
        cust = customers[0] if i <= 4 else rng.choice(customers)
        cust_accs = [a for a in gold_accounts if a.customer_id == cust.id]
        acc = cust_accs[0] if cust_accs else gold_accounts[0]
        o_type = rng.choices(order_types, weights=[45, 30, 15, 10])[0]
        o_status = rng.choices(["Completed", "Pending", "Confirmed", "Processing", "Cancelled"], weights=[55, 15, 12, 10, 8])[0]
        p_status = "Paid" if o_status in {"Completed", "Confirmed", "Processing"} else ("Not Applicable" if o_type == "Gold Redemption" else "Pending")
        wt = Decimal(str(round(rng.uniform(1.0, 12.0), 4)))
        rate = base_rates[acc.gold_purity]
        prod_amt = (wt * rate).quantize(Decimal("0.01"))
        mk = Decimal("1500.00") if o_type == "Jewellery Purchase" else Decimal("0.00")
        gst = ((prod_amt + mk) * Decimal("0.03")).quantize(Decimal("0.01"))
        total = prod_amt + mk + gst
        o_dt = now - timedelta(days=rng.randint(0, 150))
        o = Order(
            order_code=f"ORD-{i:05d}",
            customer_id=cust.id,
            gold_account_id=acc.id,
            order_date=o_dt,
            order_type=o_type,
            gold_weight=wt,
            gold_purity=acc.gold_purity,
            gold_rate=rate,
            product_amount=prod_amt,
            making_charges=mk,
            wastage_charges=Decimal("0.00"),
            gst_amount=gst,
            discount_amount=Decimal("0.00"),
            total_amount=total,
            payment_status=p_status,
            order_status=o_status,
            created_by_user_id=admin_user.id,
        )
        if o_type == "Jewellery Purchase":
            pr = rng.choice(products)
            o.items.append(OrderItem(
                product_id=pr.id,
                item_name=pr.name,
                quantity=1,
                weight_grams=pr.net_weight,
                rate_per_gram=base_rates[pr.purity],
                making_charges=pr.making_charges,
                wastage_charges=Decimal("0.00"),
                line_total=prod_amt + mk,
            ))
        db.add(o)
        orders.append(o)
    db.flush()

    # 10. 5 Savings Schemes
    scheme_specs = [
        ("Swarna Vriddhi Monthly 11M", "Monthly Gold Savings", "2000.00", "50000.00", 11, "Monthly", 11, "8.00", "100% making charge waiver on 12th month redemption", "22K"),
        ("Aurelia Digital Gold Flexi", "Flexible Savings", "500.00", "100000.00", 12, "Monthly", 12, "4.50", "4.5% bonus gold on maturity", "24K"),
        ("Akshaya Fixed Gold Plan", "Fixed Amount Savings", "5000.00", "25000.00", 6, "Monthly", 6, "5.00", "5% maturity bonus", "22K"),
        ("Dhanteras One-Time Vault", "One-Time Gold Savings", "10000.00", "500000.00", 12, "One-Time", 1, "6.00", "6% annual loyalty gold bonus", "24K"),
        ("Daily Micro Digital Gold", "Digital Gold Savings", "100.00", "10000.00", 12, "Monthly", 12, "3.00", "3% bonus gold on completion", "22K"),
    ]
    schemes: list[Scheme] = []
    for idx, (name, stype, mn, mx, dur, freq, inst_n, ben, bdesc, pur) in enumerate(scheme_specs, start=1):
        s = Scheme(
            scheme_code=f"SCH-{idx:04d}",
            scheme_name=name,
            scheme_type=stype,
            minimum_amount=Decimal(mn),
            maximum_amount=Decimal(mx),
            duration_months=dur,
            instalment_frequency=freq,
            number_of_instalments=inst_n,
            eligibility="Active KYC-verified or Retail demo customers",
            benefit_percentage=Decimal(ben),
            benefit_description=bdesc,
            gold_purity=pur,
            start_date=today - timedelta(days=180),
            status="Active",
        )
        db.add(s)
        schemes.append(s)
    db.flush()

    # 11. 50 Scheme Enrolments & 100 Instalments
    enrolments: list[SchemeEnrolment] = []
    for i in range(1, 51):
        cust = customers[0] if i <= 2 else rng.choice(customers)
        sch = rng.choice(schemes)
        e_date = today - timedelta(days=rng.randint(15, 220))
        m_date = e_date + timedelta(days=30 * sch.duration_months)
        inst_amt = Decimal(str(rng.choice([2000, 3000, 5000, 10000])))
        inst_amt = max(sch.minimum_amount, min(sch.maximum_amount, inst_amt))
        enr = SchemeEnrolment(
            scheme_account_code=f"SA-{i:05d}",
            customer_id=cust.id,
            scheme_id=sch.id,
            enrolment_date=e_date,
            maturity_date=m_date,
            instalment_amount=inst_amt,
            total_paid=Decimal("0.00"),
            gold_accumulated=Decimal("0.0000"),
            paid_instalments=0,
            outstanding_instalments=sch.number_of_instalments,
            status="Active",
        )
        db.add(enr)
        enrolments.append(enr)
    db.flush()

    # 12. 120 Simulated Payments (80 linked to orders/general + 40 from instalments)
    methods = ["UPI (simulated)", "Bank Transfer (simulated)", "Card (simulated)", "Cash"]
    pay_seq = 1
    for i in range(1, 121):
        ord_obj = orders[i - 1] if i <= 80 else None
        cust = customers[ord_obj.customer_id - 1] if ord_obj else rng.choice(customers)
        amt = ord_obj.total_amount if ord_obj else Decimal(str(rng.choice([2500, 5000, 10000, 15000])))
        p_stat = "Successful" if (ord_obj and ord_obj.payment_status == "Paid") else rng.choices(["Successful", "Pending", "Failed"], weights=[72, 18, 10])[0]
        p_dt = now - timedelta(days=rng.randint(0, 140))
        db.add(Payment(
            payment_code=f"PAY-{pay_seq:05d}",
            receipt_number=f"RCPT-{pay_seq:06d}",
            customer_id=cust.id,
            order_id=ord_obj.id if ord_obj else None,
            payment_date=p_dt,
            payment_amount=amt,
            payment_method=rng.choice(methods),
            transaction_reference=f"SIM-REF-{pay_seq:06d}",
            payment_status=p_stat,
            collected_by_user_id=user_by_email["finance@demo.com"].id,
            is_reconciled=(p_stat == "Successful" and i % 4 != 0),
        ))
        pay_seq += 1
    db.flush()

    # 100 Scheme Instalments
    inst_seq = 1
    for idx in range(100):
        enr = enrolments[idx % len(enrolments)]
        if enr.outstanding_instalments <= 0:
            continue
        sch = next(s for s in schemes if s.id == enr.scheme_id)
        rate = base_rates[sch.gold_purity]
        g_cred = (enr.instalment_amount / rate).quantize(Decimal("0.0001"))
        p_date = enr.enrolment_date + timedelta(days=30 * enr.paid_instalments)
        db.add(SchemeInstalment(
            instalment_code=f"INST-{inst_seq:05d}",
            enrolment_id=enr.id,
            instalment_number=enr.paid_instalments + 1,
            due_date=p_date,
            paid_date=min(p_date, today),
            amount=enr.instalment_amount,
            gold_rate=rate,
            gold_credited=g_cred,
            status="Paid",
        ))
        enr.paid_instalments += 1
        enr.outstanding_instalments = max(0, enr.outstanding_instalments - 1)
        enr.total_paid = (Decimal(str(enr.total_paid)) + enr.instalment_amount).quantize(Decimal("0.01"))
        enr.gold_accumulated = (Decimal(str(enr.gold_accumulated)) + g_cred).quantize(Decimal("0.0001"))
        if enr.outstanding_instalments == 0:
            enr.status = "Matured"
        inst_seq += 1

    # 13. 30 Notifications
    notif_templates = [
        ("New Customer Registered", "Customer onboarding completed in CRM.", "Customer", "info"),
        ("Payment Successful", "Simulated UPI payment reconciled.", "Payment", "success"),
        ("Scheme Maturity Approaching", "Customer scheme matures within 30 days.", "Scheme", "warning"),
        ("Customer KYC Pending", "Review pending demo KYC documentation.", "Customer", "warning"),
        ("Order Completed", "Digital gold order fulfilled and credited.", "Order", "success"),
    ]
    for i in range(1, 31):
        t, m, cat, sev = notif_templates[i % len(notif_templates)]
        db.add(Notification(
            title=f"{t} #{i}",
            message=m,
            category=cat,
            severity=sev,
            is_read=(i > 8),
        ))

    # 14. 100 Activity Logs
    act_templates = [
        ("Create Customer", "Customers", "Registered demo customer profile"),
        ("Purchase", "Gold Accounts", "Credited digital gold purchase"),
        ("Simulate Payment Success", "Payments", "Simulated payment marked Successful"),
        ("Create Order", "Orders", "Created gold order at demo rate"),
        ("Record Instalment", "Schemes", "Recorded monthly scheme instalment"),
    ]
    for i in range(1, 101):
        act, mod, desc = act_templates[i % len(act_templates)]
        db.add(ActivityLog(
            user_id=admin_user.id,
            user_email=admin_user.email,
            action=act,
            module=mod,
            record_id=f"REC-{i:04d}",
            description=f"{desc} (#{i})",
            created_at=now - timedelta(hours=i * 3),
        ))

    db.commit()


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
        print("Database seeded successfully with demo data.")
    finally:
        db.close()
