"""
Safe, Idempotent CRM & Executive Dashboard Demo Data Seeder.

Rules enforced:
- Every demo record is tagged `is_demo=True` (never mixed with production KPIs by default).
- Never overwrites or deletes real customer/business data.
- Uses synthetic demo phone numbers (+91900008XXXX) and @demo.indianhomes.local emails.
- Idempotent: re-running does not create duplicate demo records.
- Safe clear function removes ONLY `is_demo=True` records.
"""
from datetime import datetime, date, timedelta, timezone
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.core.security import normalize_phone
from app.models.users import User, Role
from app.models.actors import Agent
from app.models.properties import Property
from app.models.crm import CrmCustomer, Enquiry, Lead, LeadActivity, CrmFollowUp, SiteVisit


DEMO_AGENTS = [
    ("Karthik Reddy", "+919000081001", "karthik.agent@demo.indianhomes.local", "IHP-AGT-DEMO1", "Whitefield & East Bengaluru"),
    ("Divya Menon", "+919000081002", "divya.agent@demo.indianhomes.local", "IHP-AGT-DEMO2", "HSR Layout & Sarjapur Road"),
    ("Suresh Gowda", "+919000081003", "suresh.agent@demo.indianhomes.local", "IHP-AGT-DEMO3", "Hebbal & North Bengaluru"),
    ("Ananya Sharma", "+919000081004", "ananya.agent@demo.indianhomes.local", "IHP-AGT-DEMO4", "JP Nagar & South Bengaluru"),
    ("Prashanth Rao", "+919000081005", "prashanth.agent@demo.indianhomes.local", "IHP-AGT-DEMO5", "Rajajinagar & Central Bengaluru"),
]

DEMO_CUSTOMERS = [
    ("IHP-CUST-D001", "Siddharth Nair", "+919000082001", "siddharth.n@demo.indianhomes.local", "buyer", "buy", "Whitefield", 9500000, 14000000),
    ("IHP-CUST-D002", "Meera Krishnan", "+919000082002", "meera.k@demo.indianhomes.local", "tenant", "rent", "HSR Layout", 35000, 55000),
    ("IHP-CUST-D003", "Vikramaditya Joshi", "+919000082003", "vikram.j@demo.indianhomes.local", "investor", "commercial", "Electronic City", 18000000, 32000000),
    ("IHP-CUST-D004", "Nandini Deshpande", "+919000082004", "nandini.d@demo.indianhomes.local", "buyer", "buy", "Sarjapur Road", 11000000, 16500000),
    ("IHP-CUST-D005", "Rajeshwari Bhat", "+919000082005", "rajeshwari.b@demo.indianhomes.local", "seller", "buy", "JP Nagar", 14500000, 18000000),
    ("IHP-CUST-D006", "Aravind Subramanian", "+919000082006", "aravind.s@demo.indianhomes.local", "tenant", "rent", "Marathahalli", 28000, 42000),
    ("IHP-CUST-D007", "Kavitha Hegde", "+919000082007", "kavitha.h@demo.indianhomes.local", "landlord", "rent", "Hebbal", 45000, 65000),
    ("IHP-CUST-D008", "Rohan Malhotra", "+919000082008", "rohan.m@demo.indianhomes.local", "buyer", "buy", "Yelahanka", 8500000, 12000000),
    ("IHP-CUST-D009", "Deepak Kulkarni", "+919000082009", "deepak.k@demo.indianhomes.local", "buyer", "buy", "Banashankari", 12000000, 17500000),
    ("IHP-CUST-D010", "Priya Venkatesh", "+919000082010", "priya.v@demo.indianhomes.local", "investor", "commercial", "Rajajinagar", 22000000, 40000000),
    ("IHP-CUST-D011", "Harishankar Pai", "+919000082011", "hari.p@demo.indianhomes.local", "seller", "buy", "Whitefield", 16000000, 21000000),
    ("IHP-CUST-D012", "Sneha Chatterjee", "+919000082012", "sneha.c@demo.indianhomes.local", "tenant", "rent", "Sarjapur Road", 32000, 48000),
]

DEMO_LEAD_CONFIGS = [
    ("IHP-LD-D001", 0, "website", "new", "urgent", "apartment", -1),
    ("IHP-LD-D002", 1, "whatsapp", "contacted", "high", "apartment", -2),
    ("IHP-LD-D003", 2, "referral", "qualified", "high", "office", -4),
    ("IHP-LD-D004", 3, "property_enquiry", "property_shortlisted", "high", "villa", -6),
    ("IHP-LD-D005", 4, "phone", "visit_scheduled", "medium", "independent_house", -8),
    ("IHP-LD-D006", 5, "social_media", "negotiation", "high", "apartment", -10),
    ("IHP-LD-D007", 6, "agent_referral", "converted", "high", "apartment", -14),
    ("IHP-LD-D008", 7, "walk_in", "converted", "medium", "plot", -18),
    ("IHP-LD-D009", 8, "website", "lost", "low", "independent_house", -22),
    ("IHP-LD-D010", 9, "whatsapp", "qualified", "urgent", "shop", -3),
    ("IHP-LD-D011", 10, "referral", "on_hold", "medium", "villa", -12),
    ("IHP-LD-D012", 11, "property_enquiry", "new", "high", "apartment", 0),
]


def seed_crm_demo_data(db: Session) -> dict:
    """Idempotently seed 5 agents, 12 customers, 12 leads, 10 enquiries, 12 follow-ups, and 6 visits (is_demo=True)."""
    now = datetime.now(timezone.utc)
    today = date.today()

    # 1. Ensure 5 demo agents
    agent_role = db.scalar(select(Role).where(Role.name == "agent"))
    if not agent_role:
        agent_role = Role(name="agent", description="Real Estate Agent")
        db.add(agent_role)
        db.flush()

    agents: list[Agent] = []
    for full_name, phone, email, ag_code, spec in DEMO_AGENTS:
        user = db.scalar(select(User).where(User.email == email))
        if not user:
            user = User(
                full_name=full_name,
                email=email,
                phone=phone,
                password_hash="demo_agent_no_login",
                role_id=agent_role.id,
                is_active=True,
                is_verified=True,
            )
            db.add(user)
            db.flush()
        ag = db.scalar(select(Agent).where(Agent.user_id == user.id))
        if not ag:
            ag = Agent(
                user_id=user.id,
                agent_code=ag_code,
                agency_name="Indian Homes Properties Bengaluru",
                experience_years=6,
                specializations=spec,
                is_verified=True,
                is_demo=True,
            )
            db.add(ag)
            db.flush()
        agents.append(ag)

    # Fetch existing Bengaluru properties to link enquiries & visits
    props = db.scalars(select(Property).where(Property.deleted_at.is_(None)).limit(12)).all()

    # 2. Seed 12 demo customers (idempotent by customer_code)
    customers: list[CrmCustomer] = []
    created_customers = 0
    for idx, (code, name, phone, email, ctype, interest, loc, bmin, bmax) in enumerate(DEMO_CUSTOMERS):
        cust = db.scalar(select(CrmCustomer).where(CrmCustomer.customer_code == code))
        if not cust:
            cust = CrmCustomer(
                customer_code=code,
                assigned_agent_id=agents[idx % len(agents)].id,
                full_name=name,
                email=email,
                phone=phone,
                normalized_phone=normalize_phone(phone, "+91") or phone,
                normalized_email=email.lower(),
                customer_type=ctype,
                property_interest=interest,
                preferred_location=loc,
                budget_min_inr=bmin,
                budget_max_inr=bmax,
                status="converted" if idx in (6, 7) else "active",
                notes=f"[DEMO] Interested in {interest} property in {loc}, Bengaluru.",
                is_demo=True,
                created_at=now - timedelta(days=idx + 1),
            )
            db.add(cust)
            db.flush()
            created_customers += 1
        customers.append(cust)

    # 3. Seed 12 demo leads + 10 enquiries
    leads: list[Lead] = []
    created_leads = 0
    created_enquiries = 0
    for idx, (lcode, cidx, source, lstatus, prio, ptype, day_offset) in enumerate(DEMO_LEAD_CONFIGS):
        cust = customers[cidx]
        prop = props[idx % len(props)] if props else None
        ag = agents[idx % len(agents)]

        lead = db.scalar(select(Lead).where(Lead.lead_code == lcode))
        if not lead:
            enq_id = None
            if idx < 10:
                enq = Enquiry(
                    property_id=prop.id if prop else None,
                    customer_id=cust.id,
                    assigned_agent_id=ag.id,
                    name=cust.full_name,
                    email=cust.email or "",
                    phone=cust.phone,
                    enquiry_type="contact_agent" if idx % 2 == 0 else "whatsapp",
                    preferred_contact_method="whatsapp" if idx % 2 else "phone",
                    source=source,
                    message=f"[DEMO] Enquiry for {ptype} in {cust.preferred_location}, Bengaluru.",
                    status="converted" if lstatus == "converted" else ("new" if lstatus == "new" else "contacted"),
                    is_demo=True,
                    created_at=now + timedelta(days=day_offset),
                )
                db.add(enq)
                db.flush()
                enq_id = enq.id
                created_enquiries += 1

            lead = Lead(
                lead_code=lcode,
                enquiry_id=enq_id,
                customer_id=cust.id,
                property_id=prop.id if prop else None,
                assigned_agent_id=ag.id,
                customer_name=cust.full_name,
                customer_email=cust.email or "",
                customer_phone=cust.phone,
                customer_type=cust.customer_type,
                listing_purpose=cust.property_interest or "buy",
                property_type=ptype,
                preferred_location=cust.preferred_location,
                preferred_city="Bengaluru",
                source=source,
                status=lstatus,
                priority=prio,
                budget_inr=float(cust.budget_min_inr or 0),
                budget_max_inr=float(cust.budget_max_inr or 0),
                last_contacted_at=(now + timedelta(days=day_offset + 1)) if lstatus != "new" else None,
                next_followup_at=now + timedelta(days=(idx % 5) - 2),
                notes=f"[DEMO] {cust.customer_type.title()} looking for {ptype} in {cust.preferred_location}.",
                is_demo=True,
                created_at=now + timedelta(days=day_offset),
            )
            db.add(lead)
            db.flush()
            db.add(
                LeadActivity(
                    lead_id=lead.id,
                    activity_type="status_change",
                    content=f"[DEMO] Lead {lcode} initialized at stage '{lstatus}' via {source}.",
                    created_at=now + timedelta(days=day_offset),
                )
            )
            created_leads += 1
        leads.append(lead)

    # 4. Seed 12 demo follow-ups (mix of overdue, pending, completed, rescheduled)
    fu_statuses = ["overdue", "pending", "completed", "pending", "completed", "overdue", "completed", "completed", "rescheduled", "pending", "overdue", "pending"]
    methods = ["phone", "whatsapp", "email", "in_person"]
    created_followups = 0
    for idx, lead in enumerate(leads):
        fcode = f"IHP-FU-D{idx + 1:03d}"
        exists = db.scalar(select(CrmFollowUp).where(CrmFollowUp.followup_code == fcode))
        if not exists:
            st = fu_statuses[idx % len(fu_statuses)]
            sched = now - timedelta(days=2) if st == "overdue" else (now - timedelta(days=1) if st == "completed" else now + timedelta(days=(idx % 4) + 1))
            fu = CrmFollowUp(
                followup_code=fcode,
                lead_id=lead.id,
                customer_id=lead.customer_id,
                assigned_agent_id=lead.assigned_agent_id,
                scheduled_at=sched,
                contact_method=methods[idx % len(methods)],
                notes=f"[DEMO] Follow up with {lead.customer_name} regarding {lead.preferred_location} shortlist.",
                outcome="Customer interested; requested brochure & site visit." if st == "completed" else None,
                status=st,
                completed_at=(now - timedelta(hours=6)) if st == "completed" else None,
                is_demo=True,
            )
            db.add(fu)
            created_followups += 1

    # 5. Seed 6 demo property visits
    created_visits = 0
    if props:
        existing_demo_visits = db.scalar(select(func.count(SiteVisit.id)).where(SiteVisit.is_demo.is_(True))) or 0
        if existing_demo_visits < 6:
            slots = ["10:00-11:00", "11:30-12:30", "14:00-15:00", "15:30-16:30", "17:00-18:00", "10:00-11:00"]
            vstatuses = ["confirmed", "requested", "completed", "confirmed", "completed", "requested"]
            for idx in range(6):
                lead = leads[idx]
                prop = props[idx % len(props)]
                vdate = today + timedelta(days=idx - 1)
                v = SiteVisit(
                    property_id=prop.id,
                    customer_id=lead.customer_id,
                    lead_id=lead.id,
                    agent_id=lead.assigned_agent_id,
                    visitor_name=lead.customer_name,
                    visitor_email=lead.customer_email,
                    visitor_phone=lead.customer_phone,
                    visit_date=vdate,
                    time_slot=slots[idx],
                    status=vstatuses[idx],
                    notes=f"[DEMO] Scheduled site visit for {prop.title}",
                    is_demo=True,
                )
                db.add(v)
                created_visits += 1

    db.commit()
    return {
        "seeded": True,
        "agents_available": len(agents),
        "created": {
            "customers": created_customers,
            "leads": created_leads,
            "enquiries": created_enquiries,
            "followups": created_followups,
            "visits": created_visits,
        },
        "totals_demo": {
            "customers": db.scalar(select(func.count(CrmCustomer.id)).where(CrmCustomer.is_demo.is_(True))) or 0,
            "leads": db.scalar(select(func.count(Lead.id)).where(Lead.is_demo.is_(True))) or 0,
            "enquiries": db.scalar(select(func.count(Enquiry.id)).where(Enquiry.is_demo.is_(True))) or 0,
            "followups": db.scalar(select(func.count(CrmFollowUp.id)).where(CrmFollowUp.is_demo.is_(True))) or 0,
            "visits": db.scalar(select(func.count(SiteVisit.id)).where(SiteVisit.is_demo.is_(True))) or 0,
        },
    }


def clear_crm_demo_data(db: Session) -> dict:
    """Safely remove ONLY `is_demo=True` CRM records without ever touching real production data."""
    fu_del = db.query(CrmFollowUp).filter(CrmFollowUp.is_demo.is_(True)).delete(synchronize_session=False)
    vis_del = db.query(SiteVisit).filter(SiteVisit.is_demo.is_(True)).delete(synchronize_session=False)
    lead_del = db.query(Lead).filter(Lead.is_demo.is_(True)).delete(synchronize_session=False)
    enq_del = db.query(Enquiry).filter(Enquiry.is_demo.is_(True)).delete(synchronize_session=False)
    cust_del = db.query(CrmCustomer).filter(CrmCustomer.is_demo.is_(True)).delete(synchronize_session=False)
    db.commit()
    return {
        "cleared": True,
        "deleted": {
            "followups": fu_del,
            "visits": vis_del,
            "leads": lead_del,
            "enquiries": enq_del,
            "customers": cust_del,
        },
    }
