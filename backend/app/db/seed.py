"""
INDIAN HOMES — Complete Database Seeder
Seeds:
- 9 RBAC roles & permissions
- All 28 Indian States + 8 Union Territories and major cities
- Amenities, Builders, Agents, Role Demo Users
- All 30 required DEMO real estate properties (each with 3+ unique, category-matched images)
- Sample CRM leads, enquiries, site visits, bookings, test payments, rentals, and testimonials
All demo records are clearly marked with is_demo=True.
"""
from datetime import datetime, date, timedelta, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import SessionLocal, Base, engine
from app.core.security import hash_password
from app.models import (
    Role, Permission, User, UserProfile,
    State, City, Location,
    Builder, Agent, Owner, Buyer, Tenant,
    Amenity, Property, PropertyImage, PropertyAmenity, Review,
    Enquiry, Lead, LeadActivity, SiteVisit,
    Booking, Transaction, Payment, RentalAgreement, RentPayment, Commission, Expense,
    Notification, SystemSetting, WebsiteBanner,
)

# Curated, verified high-resolution architectural photography URLs (Unsplash) grouped by property category
IMAGE_POOLS = {
    "apartment": [
        "https://images.unsplash.com/photo-1545324418-cc1a3fa10c00?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1502672260266-1c1ef2d93688?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1560448204-e02f11c3d0e2?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1522708323590-d24dbb6b0267?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1484154218962-a197022b5858?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1560185127-6ed189bf02f4?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1560185007-cde436f6a4d0?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1560184897-ae75f418493e?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1512918728675-ed5a9ecdebfd?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1505691938895-1758d7feb511?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1493809842364-78817add7ffb?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1554995207-c18c203602cb?auto=format&fit=crop&w=1200&q=80",
    ],
    "villa": [
        "https://images.unsplash.com/photo-1613977257363-707ba9348227?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1600596542815-ffad4c1539a9?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1600585154340-be6161a56a0c?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1600607687939-ce8a6c25118c?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1512917774080-9991f1c4c750?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1600566753190-17f0baa2a6c3?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1600585154526-990dced4db0d?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1600047509807-ba8f99d2cdde?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1580587771525-78b9dba3b914?auto=format&fit=crop&w=1200&q=80",
    ],
    "independent_house": [
        "https://images.unsplash.com/photo-1568605114967-8130f3a36994?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1570129477492-45c003edd2be?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1564013799919-ab600027ffc6?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1583608205776-bfd35f0d9f83?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1576941089067-2de3c901e126?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1598228723793-52759bba239c?auto=format&fit=crop&w=1200&q=80",
    ],
    "commercial": [
        "https://images.unsplash.com/photo-1497366216548-37526070297c?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1497366811353-6870744d04b2?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1486406146926-c627a92ad1ab?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1504384308090-c894fdcc538d?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1556761175-4b46a572b786?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1577412647305-991150c7d163?auto=format&fit=crop&w=1200&q=80",
    ],
    "plot": [
        "https://images.unsplash.com/photo-1500382017468-9049fed747ef?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1500530855697-b586d89ba3ee?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1470770841072-f978cf4d019e?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1464822759023-fed622ff2c3b?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1449844908441-8829872d2607?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1513836279014-a89f7a76ae86?auto=format&fit=crop&w=1200&q=80",
    ],
}

INDIAN_STATES = [
    ("Andhra Pradesh", "AP", False), ("Arunachal Pradesh", "AR", False), ("Assam", "AS", False),
    ("Bihar", "BR", False), ("Chhattisgarh", "CG", False), ("Goa", "GA", False),
    ("Gujarat", "GJ", False), ("Haryana", "HR", False), ("Himachal Pradesh", "HP", False),
    ("Jharkhand", "JH", False), ("Karnataka", "KA", False), ("Kerala", "KL", False),
    ("Madhya Pradesh", "MP", False), ("Maharashtra", "MH", False), ("Manipur", "MN", False),
    ("Meghalaya", "ML", False), ("Mizoram", "MZ", False), ("Nagaland", "NL", False),
    ("Odisha", "OD", False), ("Punjab", "PB", False), ("Rajasthan", "RJ", False),
    ("Sikkim", "SK", False), ("Tamil Nadu", "TN", False), ("Telangana", "TS", False),
    ("Tripura", "TR", False), ("Uttar Pradesh", "UP", False), ("Uttarakhand", "UK", False),
    ("West Bengal", "WB", False),
    ("Andaman and Nicobar Islands", "AN", True), ("Chandigarh", "CH", True),
    ("Dadra and Nagar Haveli and Daman and Diu", "DN", True), ("Delhi", "DL", True),
    ("Jammu and Kashmir", "JK", True), ("Ladakh", "LA", True), ("Lakshadweep", "LD", True),
    ("Puducherry", "PY", True),
]

MAJOR_CITIES = [
    ("Bengaluru", "bengaluru", "KA", 12.9716, 77.5946, True, "https://images.unsplash.com/photo-1596176530529-78163a4f7af2?auto=format&fit=crop&w=800&q=80"),
    ("Hyderabad", "hyderabad", "TS", 17.3850, 78.4867, True, "https://images.unsplash.com/photo-1572445271230-a78b5944a659?auto=format&fit=crop&w=800&q=80"),
    ("Mumbai", "mumbai", "MH", 19.0760, 72.8777, True, "https://images.unsplash.com/photo-1529253355930-ddbe423a2ac7?auto=format&fit=crop&w=800&q=80"),
    ("Pune", "pune", "MH", 18.5204, 73.8567, True, "https://images.unsplash.com/photo-1567157577867-05ccb1388e66?auto=format&fit=crop&w=800&q=80"),
    ("Gurugram", "gurugram", "HR", 28.4595, 77.0266, True, "https://images.unsplash.com/photo-1587474260584-136574528ed5?auto=format&fit=crop&w=800&q=80"),
    ("Noida", "noida", "UP", 28.5355, 77.3910, True, "https://images.unsplash.com/photo-1570168007204-dfb528c6958f?auto=format&fit=crop&w=800&q=80"),
    ("Greater Noida", "greater-noida", "UP", 28.4744, 77.5040, False, "https://images.unsplash.com/photo-1486406146926-c627a92ad1ab?auto=format&fit=crop&w=800&q=80"),
    ("Jaipur", "jaipur", "RJ", 26.9124, 75.7873, True, "https://images.unsplash.com/photo-1477587458883-47145ed94245?auto=format&fit=crop&w=800&q=80"),
    ("Lucknow", "lucknow", "UP", 26.8467, 80.9462, False, "https://images.unsplash.com/photo-1587474260584-136574528ed5?auto=format&fit=crop&w=800&q=80"),
    ("Chennai", "chennai", "TN", 13.0827, 80.2707, True, "https://images.unsplash.com/photo-1582510003544-4d00b7f74220?auto=format&fit=crop&w=800&q=80"),
    ("Kochi", "kochi", "KL", 9.9312, 76.2673, True, "https://images.unsplash.com/photo-1602216056096-3b40cc0c9944?auto=format&fit=crop&w=800&q=80"),
    ("Bhubaneswar", "bhubaneswar", "OD", 20.2961, 85.8245, False, "https://images.unsplash.com/photo-1564013799919-ab600027ffc6?auto=format&fit=crop&w=800&q=80"),
]

# Exact 30 required demo properties from Section 19
DEMO_PROPERTIES = [
    (1, "Premium 3 BHK Apartment", "Whitefield", "Bengaluru", "Karnataka", "560066", "apartment", "buy", 12500000, "₹1.25 Cr", 3, 3, 2, 1850, 1480, "semi_furnished", 2, 12.9698, 77.7500, True, False, False, True, "ready_to_move"),
    (2, "Luxury 4 BHK Villa", "Sarjapur", "Bengaluru", "Karnataka", "562125", "villa", "buy", 28000000, "₹2.80 Cr", 4, 4, 3, 3450, 2900, "fully_furnished", 2, 12.8615, 77.7867, True, True, False, True, "ready_to_move"),
    (3, "Modern 2 BHK Flat", "Electronic City", "Bengaluru", "Karnataka", "560100", "apartment", "buy", 7200000, "₹72 Lakh", 2, 2, 1, 1180, 960, "semi_furnished", 1, 12.8452, 77.6602, False, False, True, False, "ready_to_move"),
    (4, "Residential Plot", "Devanahalli", "Bengaluru", "Karnataka", "562110", "plot", "buy", 6500000, "₹65 Lakh", 0, 0, 0, 2400, 2400, "unfurnished", 0, 13.2473, 77.7139, False, False, True, True, "ready_to_move"),
    (5, "Independent House", "Jayanagar", "Bengaluru", "Karnataka", "560041", "independent_house", "buy", 21000000, "₹2.10 Cr", 4, 4, 2, 2800, 2400, "semi_furnished", 2, 12.9308, 77.5838, True, True, False, False, "ready_to_move"),
    (6, "Premium 3 BHK Apartment", "HSR Layout", "Bengaluru", "Karnataka", "560102", "apartment", "buy", 15500000, "₹1.55 Cr", 3, 3, 2, 1960, 1590, "fully_furnished", 2, 12.9121, 77.6446, True, False, False, False, "ready_to_move"),
    (7, "Luxury Villa", "Gachibowli", "Hyderabad", "Telangana", "500032", "villa", "buy", 24000000, "₹2.40 Cr", 4, 5, 3, 3600, 3100, "fully_furnished", 2, 17.4401, 78.3489, True, True, False, True, "ready_to_move"),
    (8, "2 BHK Apartment", "Kondapur", "Hyderabad", "Telangana", "500084", "apartment", "buy", 8500000, "₹85 Lakh", 2, 2, 1, 1290, 1050, "semi_furnished", 1, 17.4600, 78.3657, False, False, True, False, "ready_to_move"),
    (9, "Commercial Office Space", "HITEC City", "Hyderabad", "Telangana", "500081", "commercial", "buy", 18000000, "₹1.80 Cr", 0, 2, 0, 2500, 2150, "fully_furnished", 4, 17.4435, 78.3772, True, False, False, False, "ready_to_move"),
    (10, "Residential Plot", "Shankarpally", "Hyderabad", "Telangana", "501203", "plot", "buy", 5500000, "₹55 Lakh", 0, 0, 0, 2200, 2200, "unfurnished", 0, 17.4563, 78.1338, False, False, True, True, "ready_to_move"),
    (11, "Premium Apartment", "Powai", "Mumbai", "Maharashtra", "400076", "apartment", "buy", 27500000, "₹2.75 Cr", 3, 3, 2, 1650, 1380, "fully_furnished", 2, 19.1176, 72.9060, True, True, False, False, "ready_to_move"),
    (12, "Luxury 3 BHK Flat", "Andheri West", "Mumbai", "Maharashtra", "400053", "apartment", "buy", 32000000, "₹3.20 Cr", 3, 3, 2, 1780, 1490, "fully_furnished", 2, 19.1364, 72.8296, True, True, False, True, "under_construction"),
    (13, "Commercial Office", "Lower Parel", "Mumbai", "Maharashtra", "400013", "commercial", "buy", 45000000, "₹4.50 Cr", 0, 4, 0, 3200, 2750, "fully_furnished", 6, 18.9977, 72.8376, True, True, False, False, "ready_to_move"),
    (14, "Affordable Apartment", "Thane", "Mumbai", "Maharashtra", "400607", "apartment", "buy", 7800000, "₹78 Lakh", 2, 2, 1, 980, 810, "semi_furnished", 1, 19.2183, 72.9781, False, False, True, True, "ready_to_move"),
    (15, "Independent House", "Baner", "Pune", "Maharashtra", "411045", "independent_house", "buy", 16000000, "₹1.60 Cr", 4, 4, 2, 2600, 2200, "semi_furnished", 2, 18.5590, 73.7868, False, False, False, False, "ready_to_move"),
    (16, "Premium 3 BHK Flat", "Hinjewadi", "Pune", "Maharashtra", "411057", "apartment", "buy", 11500000, "₹1.15 Cr", 3, 3, 2, 1620, 1310, "semi_furnished", 1, 18.5913, 73.7389, True, False, False, True, "ready_to_move"),
    (17, "Luxury Villa", "Whitefield", "Pune", "Maharashtra", "411014", "villa", "buy", 23000000, "₹2.30 Cr", 4, 4, 3, 3300, 2850, "fully_furnished", 2, 18.5679, 73.9143, True, True, False, False, "ready_to_move"),
    (18, "Residential Plot", "Wagholi", "Pune", "Maharashtra", "412207", "plot", "buy", 4800000, "₹48 Lakh", 0, 0, 0, 2000, 2000, "unfurnished", 0, 18.5808, 73.9787, False, False, True, False, "ready_to_move"),
    (19, "Premium Apartment", "Golf Course Road", "Gurugram", "Haryana", "122002", "apartment", "buy", 26000000, "₹2.60 Cr", 3, 4, 2, 2400, 1980, "fully_furnished", 2, 28.4501, 77.0996, True, True, False, False, "ready_to_move"),
    (20, "Luxury Villa", "Sector 65", "Gurugram", "Haryana", "122018", "villa", "buy", 42000000, "₹4.20 Cr", 5, 5, 4, 4500, 3900, "fully_furnished", 3, 28.4042, 77.0689, True, True, False, True, "under_construction"),
    (21, "3 BHK Apartment", "Noida Sector 150", "Noida", "Uttar Pradesh", "201310", "apartment", "buy", 13500000, "₹1.35 Cr", 3, 3, 2, 1950, 1580, "semi_furnished", 2, 28.4326, 77.4847, False, False, False, True, "ready_to_move"),
    (22, "Residential Plot", "Greater Noida", "Greater Noida", "Uttar Pradesh", "201308", "plot", "buy", 4200000, "₹42 Lakh", 0, 0, 0, 1800, 1800, "unfurnished", 0, 28.4744, 77.5040, False, False, True, False, "ready_to_move"),
    (23, "Premium Flat", "Vaishali Nagar", "Jaipur", "Rajasthan", "302021", "apartment", "buy", 8500000, "₹85 Lakh", 3, 3, 2, 1650, 1340, "semi_furnished", 1, 26.9116, 75.7438, False, False, True, False, "ready_to_move"),
    (24, "Independent House", "Gomti Nagar", "Lucknow", "Uttar Pradesh", "226010", "independent_house", "buy", 12000000, "₹1.20 Cr", 4, 3, 2, 2400, 2050, "semi_furnished", 2, 26.8500, 81.0000, False, False, False, False, "ready_to_move"),
    (25, "Luxury Apartment", "Anna Nagar", "Chennai", "Tamil Nadu", "600040", "apartment", "buy", 14500000, "₹1.45 Cr", 3, 3, 2, 1820, 1510, "fully_furnished", 2, 13.0850, 80.2101, True, False, False, False, "ready_to_move"),
    (26, "2 BHK Flat", "OMR", "Chennai", "Tamil Nadu", "600097", "apartment", "buy", 6800000, "₹68 Lakh", 2, 2, 1, 1150, 940, "semi_furnished", 1, 12.9165, 80.2275, False, False, True, True, "ready_to_move"),
    (27, "Commercial Property", "T. Nagar", "Chennai", "Tamil Nadu", "600017", "commercial", "buy", 21000000, "₹2.10 Cr", 0, 3, 0, 2800, 2400, "semi_furnished", 4, 13.0418, 80.2341, False, False, False, False, "ready_to_move"),
    (28, "Premium Apartment", "Kakkanad", "Kochi", "Kerala", "682030", "apartment", "buy", 9500000, "₹95 Lakh", 3, 3, 2, 1680, 1390, "semi_furnished", 1, 10.0159, 76.3419, False, False, False, True, "ready_to_move"),
    (29, "Luxury Villa", "Panampilly Nagar", "Kochi", "Kerala", "682036", "villa", "buy", 25000000, "₹2.50 Cr", 4, 4, 3, 3400, 2950, "fully_furnished", 2, 9.9614, 76.2981, True, True, False, False, "ready_to_move"),
    (30, "Residential Plot", "Patia", "Bhubaneswar", "Odisha", "751024", "plot", "buy", 3800000, "₹38 Lakh", 0, 0, 0, 1800, 1800, "unfurnished", 0, 20.3533, 85.8266, False, False, True, False, "ready_to_move"),
]

# Also add 4 rental demo listings so Buy + Rent filters & Rental Management are rich out of the box
RENTAL_DEMO_PROPERTIES = [
    (31, "Furnished 3 BHK Executive Flat (Rent)", "Indiranagar", "Bengaluru", "Karnataka", "560038", "apartment", "rent", 65000, "₹65,000/mo", 3, 3, 2, 1750, 1420, "fully_furnished", 1, 12.9784, 77.6408, True, False, False, False, "ready_to_move"),
    (32, "Modern 2 BHK IT Corridor Flat (Rent)", "Madhapur", "Hyderabad", "Telangana", "500081", "apartment", "rent", 38000, "₹38,000/mo", 2, 2, 1, 1220, 990, "semi_furnished", 1, 17.4486, 78.3908, False, False, True, False, "ready_to_move"),
    (33, "Sea-View 2 BHK Apartment (Rent)", "Bandra West", "Mumbai", "Maharashtra", "400050", "apartment", "rent", 115000, "₹1,15,000/mo", 2, 2, 1, 1180, 980, "fully_furnished", 1, 19.0596, 72.8295, True, True, False, False, "ready_to_move"),
    (34, "Tech Park Commercial Suite (Rent)", "Kharadi", "Pune", "Maharashtra", "411014", "commercial", "rent", 95000, "₹95,000/mo", 0, 2, 0, 1900, 1650, "fully_furnished", 3, 18.5515, 73.9475, False, False, False, False, "ready_to_move"),
]


def seed_database():
    Base.metadata.create_all(bind=engine)
    db: Session = SessionLocal()
    try:
        # 1. Roles & Permissions
        role_defs = [
            ("super_admin", "Super Admin", "Full platform control"),
            ("admin", "Admin", "Platform operations and moderation"),
            ("property_manager", "Property Manager", "Property approvals, listings, and rentals"),
            ("sales_manager", "Sales Manager", "CRM pipeline, leads, and sales oversight"),
            ("agent", "Real Estate Agent", "Assigned listings, leads, site visits, commissions"),
            ("builder", "Builder / Developer", "Project listings and developer portfolio"),
            ("owner", "Property Owner", "Sell or rent owned properties"),
            ("buyer", "Buyer", "Search, shortlist, compare, book properties"),
            ("tenant", "Tenant", "Rent properties, track rent & maintenance"),
        ]
        roles: dict[str, Role] = {}
        for name, display, desc in role_defs:
            r = db.scalar(select(Role).where(Role.name == name))
            if not r:
                r = Role(name=name, display_name=display, description=desc)
                db.add(r)
                db.flush()
            roles[name] = r

        perm_codes = [
            ("properties.create", "properties"), ("properties.moderate", "properties"),
            ("crm.manage", "crm"), ("bookings.manage", "bookings"),
            ("finance.view", "finance"), ("documents.verify", "documents"),
            ("admin.users", "admin"), ("admin.settings", "admin"),
        ]
        for code, mod in perm_codes:
            if not db.scalar(select(Permission).where(Permission.code == code)):
                db.add(Permission(code=code, module=mod))
        db.flush()

        # 2. States & Cities
        state_map: dict[str, State] = {}
        for s_name, s_code, is_ut in INDIAN_STATES:
            st = db.scalar(select(State).where(State.code == s_code))
            if not st:
                st = State(name=s_name, code=s_code, is_union_territory=is_ut)
                db.add(st)
                db.flush()
            state_map[s_code] = st

        city_map: dict[str, City] = {}
        for c_name, c_slug, s_code, lat, lng, is_pop, img in MAJOR_CITIES:
            c = db.scalar(select(City).where(City.slug == c_slug))
            if not c:
                c = City(
                    state_id=state_map[s_code].id,
                    name=c_name,
                    slug=c_slug,
                    latitude=lat,
                    longitude=lng,
                    is_popular=is_pop,
                    image_url=img,
                )
                db.add(c)
                db.flush()
            city_map[c_name] = c

        # 3. Amenities
        amenity_list = [
            ("24x7 Security", "security"), ("CCTV Surveillance", "security"), ("Power Backup", "utility"),
            ("Swimming Pool", "lifestyle"), ("Clubhouse", "lifestyle"), ("Gymnasium", "lifestyle"),
            ("Landscaped Garden", "outdoor"), ("Children's Play Area", "outdoor"), ("Covered Parking", "utility"),
            ("High-Speed Lift", "utility"), ("Rainwater Harvesting", "sustainability"), ("Solar Lighting", "sustainability"),
            ("EV Charging Station", "utility"), ("Intercom Facility", "security"), ("Jogging Track", "outdoor"),
            ("Fire Safety System", "security"), ("Vaastu Compliant", "architecture"), ("High-Speed Fibre Internet", "utility"),
        ]
        amenity_map: dict[str, Amenity] = {}
        for a_name, a_cat in amenity_list:
            am = db.scalar(select(Amenity).where(Amenity.name == a_name))
            if not am:
                am = Amenity(name=a_name, category=a_cat)
                db.add(am)
                db.flush()
            amenity_map[a_name] = am

        # 4. Demo Users (One per role + 4 Agents)
        demo_pw_hash = hash_password("IndianHomes@2026")
        demo_users_spec = [
            ("superadmin@indianhomes.in", "Vikramaditya Rao", "+91-9800000001", "super_admin"),
            ("admin@indianhomes.in", "Ananya Deshmukh", "+91-9800000002", "admin"),
            ("pm@indianhomes.in", "Karthik Subramanian", "+91-9800000003", "property_manager"),
            ("sales@indianhomes.in", "Meera Nair", "+91-9800000004", "sales_manager"),
            ("agent.rajesh@indianhomes.in", "Rajesh Sharma", "+91-9800000011", "agent"),
            ("agent.priya@indianhomes.in", "Priya Menon", "+91-9800000012", "agent"),
            ("agent.arjun@indianhomes.in", "Arjun Kulkarni", "+91-9800000013", "agent"),
            ("agent.kavita@indianhomes.in", "Kavita Kapoor", "+91-9800000014", "agent"),
            ("builder@indianhomes.in", "Suresh Reddy", "+91-9800000021", "builder"),
            ("owner@indianhomes.in", "Deepak Malhotra", "+91-9800000031", "owner"),
            ("buyer@indianhomes.in", "Rohan Verma", "+91-9800000041", "buyer"),
            ("tenant@indianhomes.in", "Sneha Iyer", "+91-9800000051", "tenant"),
        ]
        user_map: dict[str, User] = {}
        for email, full_name, phone, role_name in demo_users_spec:
            u = db.scalar(select(User).where(User.email == email))
            if not u:
                from app.core.security import normalize_email, normalize_phone
                u = User(
                    email=email,
                    normalized_email=normalize_email(email),
                    full_name=full_name,
                    phone=phone,
                    normalized_mobile=normalize_phone(phone),
                    password_hash=demo_pw_hash,
                    role_id=roles[role_name].id,
                    is_active=True,
                    is_verified=True,
                    email_verified=True,
                    mobile_verified=True,
                    account_status="active",
                    is_demo=True,
                )
                db.add(u)
                db.flush()
                db.add(UserProfile(user_id=u.id, city="Bengaluru", state="Karnataka", kyc_status="verified"))
                if role_name == "buyer":
                    db.add(Buyer(user_id=u.id, preferred_cities="Bengaluru, Hyderabad", min_budget_inr=7000000, max_budget_inr=20000000))
                elif role_name == "owner":
                    db.add(Owner(user_id=u.id, verification_status="verified"))
                elif role_name == "tenant":
                    db.add(Tenant(user_id=u.id, occupation="Senior Product Manager", preferred_cities="Bengaluru", max_rent_inr=75000, kyc_verified=True))
            user_map[email] = u

        # 5. Demo Agents
        agent_specs = [
            ("agent.rajesh@indianhomes.in", "Apex Skyline Realty (DEMO)", "https://images.unsplash.com/photo-1560250097-0b93528c311a?auto=format&fit=crop&w=400&q=80", "PRM/KA/RERA/1251/446/AG/DEMO01", 11, "Luxury Villas, Apartments, IT Corridors", "Bengaluru, Hyderabad, Chennai", 48, 4.9, 64),
            ("agent.priya@indianhomes.in", "Coastal & Metro Homes (DEMO)", "https://images.unsplash.com/photo-1573496359142-b8d87734a5a2?auto=format&fit=crop&w=400&q=80", "PRM/MH/RERA/A519000/DEMO02", 9, "Premium Flats, Commercial Offices", "Mumbai, Pune, Kochi", 39, 4.8, 52),
            ("agent.arjun@indianhomes.in", "NCR Capital Estates (DEMO)", "https://images.unsplash.com/photo-1519085360753-af0119f7cbe7?auto=format&fit=crop&w=400&q=80", "RC/REP/HARERA/GGM/DEMO03", 8, "Golf Course Residences, Plots", "Gurugram, Noida, Jaipur, Lucknow", 34, 4.7, 41),
            ("agent.kavita@indianhomes.in", "Deccan Prime Advisors (DEMO)", "https://images.unsplash.com/photo-1580489944761-15a19d654956?auto=format&fit=crop&w=400&q=80", "PRM/TS/RERA/AG/DEMO04", 7, "Residential Plots, Independent Homes", "Hyderabad, Bengaluru, Bhubaneswar", 29, 4.8, 37),
        ]
        agents: list[Agent] = []
        for email, agency, photo, rera, exp, spec, cities, deals, rating, revs in agent_specs:
            u = user_map[email]
            ag = db.scalar(select(Agent).where(Agent.user_id == u.id))
            if not ag:
                ag = Agent(
                    user_id=u.id,
                    agency_name=agency,
                    photo_url=photo,
                    rera_license_no=rera,
                    experience_years=exp,
                    specializations=spec,
                    operating_cities=cities,
                    bio=f"DEMO advisor specializing in {spec} across {cities}.",
                    deals_closed=deals,
                    rating=rating,
                    review_count=revs,
                    is_verified=True,
                    is_demo=True,
                )
                db.add(ag)
                db.flush()
            agents.append(ag)

        # 6. Demo Builders
        builder_specs = [
            ("Sovereign Urban Developers (DEMO)", "sovereign-urban-developers", "Bengaluru", 1998, "PRM/KA/RERA/BLD/DEMO101", 42, 36, 4.8),
            ("Crestline Infra & Realty (DEMO)", "crestline-infra-realty", "Mumbai", 2002, "P5190000DEMO202", 35, 29, 4.7),
            ("Deccan Horizon Builders (DEMO)", "deccan-horizon-builders", "Hyderabad", 2006, "P0240000DEMO303", 28, 22, 4.8),
            ("Imperial Skyline Group (DEMO)", "imperial-skyline-group", "Gurugram", 2004, "RC/HARERA/BLD/DEMO404", 31, 25, 4.6),
        ]
        builders: list[Builder] = []
        for comp, slug, hq, yr, rera, tot, comp_p, rating in builder_specs:
            b = db.scalar(select(Builder).where(Builder.slug == slug))
            if not b:
                b = Builder(
                    user_id=user_map["builder@indianhomes.in"].id,
                    company_name=comp,
                    slug=slug,
                    established_year=yr,
                    rera_registration_no=rera,
                    headquarters_city=hq,
                    total_projects=tot,
                    completed_projects=comp_p,
                    rating=rating,
                    description=f"DEMO real estate developer headquartered in {hq} with {comp_p} delivered residential & commercial landmarks.",
                    is_verified=True,
                    is_demo=True,
                )
                db.add(b)
                db.flush()
            builders.append(b)

        # 7. Seed All 30 Required Demo Properties + 4 Rental Demo Listings
        all_demo_props = DEMO_PROPERTIES + RENTAL_DEMO_PROPERTIES
        created_props: list[Property] = []
        now = datetime.now(timezone.utc)

        for idx, row in enumerate(all_demo_props):
            (
                num, title, locality, city_name, state_name, pincode, category,
                listing_type, price_inr, price_display, beds, baths, balc,
                built_up, carpet, furn, parking, lat, lng, is_feat, is_lux,
                is_aff, is_new, poss_status
            ) = row

            code = f"IH-DEMO-{num:03d}"
            existing = db.scalar(select(Property).where(Property.property_code == code))
            if existing:
                created_props.append(existing)
                continue

            slug_clean = f"{title.lower().replace(' ', '-').replace('(', '').replace(')', '')}-{locality.lower().replace(' ', '-').replace('.', '')}-{city_name.lower().replace(' ', '-')}-demo-{num}"
            agent = agents[idx % len(agents)]
            builder = builders[idx % len(builders)] if category in {"apartment", "villa", "commercial"} else None
            city_obj = city_map.get(city_name)

            # Ensure Location record exists
            if city_obj:
                loc = db.scalar(select(Location).where(Location.city_id == city_obj.id, Location.locality == locality))
                if not loc:
                    loc = Location(city_id=city_obj.id, locality=locality, pincode=pincode, latitude=lat, longitude=lng)
                    db.add(loc)
                    db.flush()
            else:
                loc = None

            prop = Property(
                property_code=code,
                slug=slug_clean,
                title=f"{title} in {locality}, {city_name}",
                description=(
                    f"[DEMO LISTING — Illustrative demonstration property, not a verified live listing] "
                    f"Discover this well-planned {title.lower()} located in the prime neighborhood of {locality}, {city_name} ({state_name} - {pincode}). "
                    f"Spanning {built_up:,} sq.ft built-up area with thoughtful natural ventilation, modern finishes, and seamless connectivity to IT parks, schools, hospitals, and metro/highway corridors."
                ),
                listing_type=listing_type,
                category=category,
                posted_by_type="builder" if builder and is_new else ("agent" if idx % 2 == 0 else "owner"),
                status="published",
                is_featured=is_feat,
                is_luxury=is_lux,
                is_affordable=is_aff,
                is_new_project=is_new,
                is_verified=False,  # Demo listings are never marked as verified real-world listings
                is_demo=True,
                state_id=city_obj.state_id if city_obj else None,
                city_id=city_obj.id if city_obj else None,
                location_id=loc.id if loc else None,
                state_name=state_name,
                city_name=city_name,
                locality=locality,
                address=f"Plot {100 + num}, {locality} Main Road, {city_name}, {state_name} {pincode}",
                pincode=pincode,
                latitude=lat,
                longitude=lng,
                price_inr=price_inr,
                price_display=price_display,
                price_per_sqft=round(price_inr / built_up, 2) if listing_type == "buy" else None,
                maintenance_monthly_inr=4500 if category == "apartment" else (7500 if category == "villa" else 3000),
                security_deposit_inr=price_inr * 6 if listing_type == "rent" else None,
                bedrooms=beds,
                bathrooms=baths,
                balconies=balc,
                built_up_area_sqft=built_up,
                carpet_area_sqft=carpet,
                plot_area_sqft=built_up if category in {"plot", "villa", "independent_house"} else None,
                furnishing_status=furn,
                parking_count=parking,
                parking_type="Covered Stilt" if parking > 0 else "Open",
                facing=["East", "North", "North-East", "West"][idx % 4],
                floor_number=(idx % 12) + 2 if category in {"apartment", "commercial"} else 0,
                total_floors=18 if category == "apartment" else (10 if category == "commercial" else 2),
                property_age_years=0 if is_new else (idx % 5) + 1,
                possession_status=poss_status,
                rera_registered=category != "plot" or idx % 2 == 0,
                rera_number=f"RERA/{state_name[:2].upper()}/DEMO/2026/{1000 + num}",
                nearby_schools=f"Delhi Public School {locality} (1.2 km), National Public School (2.4 km)",
                nearby_hospitals=f"Apollo Multispeciality Hospital (1.8 km), Manipal Hospital (3.1 km)",
                nearby_shopping=f"{locality} Central Mall (1.5 km), High Street Retail Plaza (0.9 km)",
                nearby_transport=f"{locality} Metro / Transit Hub (1.1 km), International Airport Link (25 mins)",
                owner_user_id=user_map["owner@indianhomes.in"].id,
                agent_id=agent.id,
                builder_id=builder.id if builder else None,
                views_count=120 + (num * 17) % 340,
                enquiries_count=4 + (num * 3) % 18,
                created_at=now - timedelta(days=(35 - num) * 3),
            )
            db.add(prop)
            db.flush()

            # Attach 3 distinct, category-appropriate images per property
            pool = IMAGE_POOLS.get(category, IMAGE_POOLS["apartment"])
            for img_i in range(3):
                img_url = pool[(idx * 3 + img_i) % len(pool)]
                captions = ["Exterior & Facade View", "Living & Interior Space", "Neighborhood & Amenities"]
                db.add(
                    PropertyImage(
                        property_id=prop.id,
                        image_url=img_url,
                        caption=f"{title} — {captions[img_i]}",
                        is_primary=(img_i == 0),
                        sort_order=img_i,
                    )
                )

            # Attach relevant amenities
            selected_amenities = (
                ["24x7 Security", "Rainwater Harvesting", "Vaastu Compliant", "Landscaped Garden"]
                if category == "plot"
                else [
                    "24x7 Security", "CCTV Surveillance", "Power Backup", "Covered Parking",
                    "High-Speed Lift", "Clubhouse", "Gymnasium", "Swimming Pool", "Fire Safety System",
                ]
            )
            for am_name in selected_amenities:
                if am_name in amenity_map:
                    db.add(PropertyAmenity(property_id=prop.id, amenity_id=amenity_map[am_name].id))

            created_props.append(prop)

        db.flush()

        # 8. Seed Sample CRM Leads, Enquiries, Site Visits, Bookings, Payments, Rentals & Testimonials (idempotent)
        if db.scalar(select(Lead).limit(1)) is None and len(created_props) >= 10:
            buyer_u = user_map["buyer@indianhomes.in"]
            tenant_u = user_map["tenant@indianhomes.in"]
            owner_u = user_map["owner@indianhomes.in"]

            lead_statuses = ["new", "contacted", "interested", "site_visit_scheduled", "negotiation", "converted", "lost"]
            lead_names = [
                ("Siddharth Joshi", "siddharth@example.com", "+91-9811100001", "website"),
                ("Neha Agarwal", "neha@example.com", "+91-9811100002", "whatsapp"),
                ("Pranav Menon", "pranav@example.com", "+91-9811100003", "referral"),
                ("Aishwarya Rao", "aishwarya@example.com", "+91-9811100004", "website"),
                ("Vivek Chatterjee", "vivek@example.com", "+91-9811100005", "portal"),
                ("Divya Krishnan", "divya@example.com", "+91-9811100006", "walkin"),
                ("Manish Tiwari", "manish@example.com", "+91-9811100007", "website"),
            ]
            for i, (lname, lemail, lphone, lsrc) in enumerate(lead_names):
                p = created_props[i]
                enq = Enquiry(
                    property_id=p.id,
                    user_id=buyer_u.id if i == 0 else None,
                    assigned_agent_id=p.agent_id,
                    name=lname,
                    email=lemail,
                    phone=lphone,
                    enquiry_type=lsrc if lsrc in {"whatsapp", "call"} else "general",
                    message=f"Interested in {p.title}. Please share floor plan and visit availability.",
                    status="contacted" if i > 0 else "new",
                    created_at=now - timedelta(days=i * 6),
                )
                db.add(enq)
                db.flush()
                ld = Lead(
                    enquiry_id=enq.id,
                    property_id=p.id,
                    buyer_user_id=buyer_u.id if i == 0 else None,
                    assigned_agent_id=p.agent_id,
                    customer_name=lname,
                    customer_email=lemail,
                    customer_phone=lphone,
                    source=lsrc,
                    status=lead_statuses[i],
                    priority=["high", "medium", "urgent"][i % 3],
                    budget_inr=p.price_inr,
                    preferred_city=p.city_name,
                    next_followup_at=now + timedelta(days=i + 1),
                    notes="DEMO CRM lead seeded for pipeline visualization.",
                    created_at=now - timedelta(days=i * 6),
                )
                db.add(ld)
                db.flush()
                db.add(LeadActivity(lead_id=ld.id, activity_type="note", content=f"Initial enquiry logged from {lsrc}."))

            # Site visits
            for i in range(4):
                p = created_props[i]
                db.add(
                    SiteVisit(
                        property_id=p.id,
                        user_id=buyer_u.id,
                        agent_id=p.agent_id,
                        visitor_name=buyer_u.full_name,
                        visitor_email=buyer_u.email,
                        visitor_phone=buyer_u.phone or "+91-9800000041",
                        visit_date=date.today() + timedelta(days=i + 2),
                        time_slot=["10:00-11:00", "11:30-12:30", "15:00-16:00", "16:30-17:30"][i],
                        status=["confirmed", "completed", "requested", "completed"][i],
                        feedback="Great natural light and spacious layout." if i in (1, 3) else None,
                        rating=5 if i in (1, 3) else None,
                    )
                )

            # Sample Bookings + Test Payments + Commissions + Expenses
            for i in range(3):
                p = created_props[i]
                bk = Booking(
                    booking_number=f"IHB-DEMO-00{i+1}",
                    property_id=p.id,
                    buyer_user_id=buyer_u.id,
                    agent_id=p.agent_id,
                    customer_name=buyer_u.full_name,
                    customer_email=buyer_u.email,
                    customer_phone=buyer_u.phone or "+91-9800000041",
                    booking_amount_inr=250000 * (i + 1),
                    total_property_price_inr=p.price_inr,
                    status=["reserved", "confirmed", "requested"][i],
                    payment_status=["successful", "successful", "pending"][i],
                    notes="DEMO booking record",
                    created_at=now - timedelta(days=15 * (i + 1)),
                )
                db.add(bk)
                db.flush()

                txn = Transaction(
                    transaction_ref=f"TXN-DEMO-00{i+1}",
                    property_id=p.id,
                    booking_id=bk.id,
                    user_id=buyer_u.id,
                    transaction_type="booking_payment",
                    amount_inr=bk.booking_amount_inr,
                    status=bk.payment_status,
                    description=f"Booking token for {p.title} (DEMO TEST MODE)",
                    created_at=now - timedelta(days=15 * (i + 1)),
                )
                db.add(txn)
                db.flush()

                db.add(
                    Payment(
                        receipt_number=f"RCPT-DEMO-00{i+1}",
                        transaction_id=txn.id,
                        booking_id=bk.id,
                        payer_user_id=buyer_u.id,
                        payment_category="booking",
                        provider="razorpay_test",
                        provider_order_id=f"order_demo_00{i+1}",
                        provider_payment_id=f"pay_demo_00{i+1}" if bk.payment_status == "successful" else None,
                        payment_method="upi",
                        amount_inr=bk.booking_amount_inr,
                        status=bk.payment_status,
                        is_test_mode=True,
                        paid_at=now - timedelta(days=15 * (i + 1)) if bk.payment_status == "successful" else None,
                        created_at=now - timedelta(days=15 * (i + 1)),
                    )
                )

                if i < 2 and p.agent_id:
                    db.add(
                        Commission(
                            agent_id=p.agent_id,
                            booking_id=bk.id,
                            property_id=p.id,
                            deal_value_inr=p.price_inr,
                            commission_rate_pct=2.0,
                            commission_amount_inr=round(float(p.price_inr) * 0.02, 2),
                            status="approved" if i == 0 else "pending",
                        )
                    )

            db.add(
                Expense(
                    recorded_by_id=user_map["admin@indianhomes.in"].id,
                    category="marketing",
                    title="Digital Portal Campaigns — Bengaluru & Mumbai (DEMO)",
                    amount_inr=145000,
                    expense_date=date.today() - timedelta(days=10),
                )
            )

            # Rental Agreement + Rent Payments
            rent_prop = created_props[30] if len(created_props) > 30 else created_props[0]
            ra = RentalAgreement(
                agreement_number="IHR-DEMO-001",
                property_id=rent_prop.id,
                tenant_user_id=tenant_u.id,
                landlord_user_id=owner_u.id,
                monthly_rent_inr=65000,
                security_deposit_inr=390000,
                rent_due_day=5,
                start_date=date.today() - timedelta(days=60),
                end_date=date.today() + timedelta(days=305),
                status="active",
                terms_notes="11-month standard Indian residential leave and license agreement (DEMO).",
            )
            db.add(ra)
            db.flush()
            db.add(
                RentPayment(
                    rental_agreement_id=ra.id,
                    billing_month=(date.today() - timedelta(days=30)).strftime("%Y-%m"),
                    due_date=date.today() - timedelta(days=25),
                    amount_inr=65000,
                    status="paid",
                    paid_at=now - timedelta(days=26),
                )
            )
            db.add(
                RentPayment(
                    rental_agreement_id=ra.id,
                    billing_month=date.today().strftime("%Y-%m"),
                    due_date=date.today() + timedelta(days=5),
                    amount_inr=65000,
                    status="pending",
                )
            )

            # Customer Testimonials
            testimonials = [
                ("Seamless Home Buying in Whitefield", "INDIAN HOMES made comparing 3 BHK apartments, scheduling site visits, and tracking booking receipts effortless."),
                ("Transparent RERA & Document Vault", "Every RERA detail and property document was cleanly organized. Our family closed our Hyderabad villa with total peace of mind."),
                ("Best Platform for NRI & Metro Rentals", "Managing monthly rent invoices and maintenance requests in one dashboard saved hours every month."),
            ]
            for t_title, t_comment in testimonials:
                db.add(
                    Review(
                        user_id=buyer_u.id,
                        property_id=created_props[0].id,
                        rating=5,
                        title=t_title,
                        comment=t_comment,
                        is_approved=True,
                        is_featured_testimonial=True,
                    )
                )

            # System settings & banner
            for k, v, cat in [
                ("platform_name", "INDIAN HOMES", "branding"),
                ("default_currency", "INR", "finance"),
                ("booking_auto_mark_sold", "false", "workflow"),
                ("payment_gateway_mode", "test", "finance"),
            ]:
                if not db.scalar(select(SystemSetting).where(SystemSetting.key == k)):
                    db.add(SystemSetting(key=k, value=v, category=cat))

            if not db.scalar(select(WebsiteBanner).limit(1)):
                db.add(
                    WebsiteBanner(
                        title="Find Your Dream Home Across India",
                        subtitle="Explore apartments, luxury villas, commercial spaces & residential plots across top Indian cities.",
                        image_url="https://images.unsplash.com/photo-1600596542815-ffad4c1539a9?auto=format&fit=crop&w=1600&q=80",
                        cta_label="Explore Properties",
                        cta_url="/properties",
                        sort_order=1,
                        is_active=True,
                    )
                )

            db.add(
                Notification(
                    user_id=user_map["superadmin@indianhomes.in"].id,
                    event_type="system",
                    title="INDIAN HOMES Platform Seeded",
                    message="30+ DEMO properties, Indian states/cities, RBAC roles, and analytics data are live.",
                    action_url="/dashboard/admin",
                )
            )

        from app.db.bengaluru_seed import seed_bengaluru_ecosystem
        from app.db.marketplace_seed import seed_marketplace_enhancements
        from app.db.short_term_stay_seed import seed_short_term_stays
        blr_summary = seed_bengaluru_ecosystem(db)
        mkt_summary = seed_marketplace_enhancements(db)
        seed_short_term_stays(db)
        db.commit()
        print(
            f"Seeded successfully! Regions: {blr_summary['regions']}, "
            f"Localities: {blr_summary['localities']}, "
            f"Bengaluru DEMO properties: {blr_summary['bengaluru_demo_properties']} "
            f"(+ {mkt_summary['added_pg_flatmate']} PG/Flatmate; archived legacy: {blr_summary['archived_legacy_properties']})"
        )
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
