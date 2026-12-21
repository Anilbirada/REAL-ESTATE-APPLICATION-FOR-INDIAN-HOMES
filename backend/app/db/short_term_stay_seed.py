"""Idempotent Bengaluru Short-Term Stay Seeder (6 curated stays across all 5 zones)."""
import json
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models.locations import Region, Location
from app.models.short_term_stays import ShortTermStay, ShortTermRoom

DEMO_STAYS = [
    {
        "stay_code": "IH-STS-BLR01",
        "slug": "indiranagar-executive-serviced-suite-bengaluru",
        "title": "Indiranagar Executive Serviced Suite (Hourly & Daily)",
        "description": "Sunlit boutique serviced suite off 100 Feet Road, Indiranagar. High-speed fiber Wi-Fi, ergonomic workspace, kitchenette, and 24x7 self check-in—ideal for business trips, layovers, and weekend getaways in Bengaluru.",
        "stay_type": "serviced_apartment",
        "region_slug": "east",
        "locality": "Indiranagar",
        "pincode": "560038",
        "address": "12th Main, HAL 2nd Stage, Indiranagar, Bengaluru 560038",
        "hourly_rate_inr": 450,
        "daily_rate_inr": 3200,
        "min_hours": 3,
        "cleaning_fee_inr": 300,
        "max_guests": 3,
        "bedrooms": 1,
        "bathrooms": 1,
        "is_featured": True,
        "rating": 4.9,
        "review_count": 42,
        "amenities": ["High Speed Wi-Fi", "Air Conditioning", "Dedicated Workspace", "Kitchenette", "24x7 Security", "Power Backup", "Smart TV"],
        "images": [
            "https://images.unsplash.com/photo-1522708323590-d24dbb6b0267?auto=format&fit=crop&w=1200&q=80",
            "https://images.unsplash.com/photo-1502672260266-1c1ef2d93688?auto=format&fit=crop&w=1200&q=80",
            "https://images.unsplash.com/photo-1560448204-e02f11c3d0e2?auto=format&fit=crop&w=1200&q=80",
        ],
        "rooms": [
            {"room_name": "Executive Studio Suite", "room_type": "studio", "max_guests": 2, "hourly_rate_inr": 450, "daily_rate_inr": 3200, "total_units": 3},
            {"room_name": "1 BHK Luxury Balcony Suite", "room_type": "suite", "max_guests": 3, "hourly_rate_inr": 650, "daily_rate_inr": 4500, "total_units": 2},
        ],
    },
    {
        "stay_code": "IH-STS-BLR02",
        "slug": "koramangala-boutique-garden-studio-bengaluru",
        "title": "Koramangala 4th Block Boutique Garden Studio",
        "description": "Designer studio stay steps from Koramangala cafes and startup hubs. Flexible 3-hour day-use slots and overnight daily stays with contactless check-in and complimentary coffee bar.",
        "stay_type": "studio",
        "region_slug": "south",
        "locality": "Koramangala",
        "pincode": "560034",
        "address": "80 Feet Road, 4th Block Koramangala, Bengaluru 560034",
        "hourly_rate_inr": 399,
        "daily_rate_inr": 2800,
        "min_hours": 3,
        "cleaning_fee_inr": 250,
        "max_guests": 2,
        "bedrooms": 1,
        "bathrooms": 1,
        "is_featured": True,
        "rating": 4.8,
        "review_count": 37,
        "amenities": ["High Speed Wi-Fi", "Air Conditioning", "Coffee Maker", "Power Backup", "Lift", "CCTV"],
        "images": [
            "https://images.unsplash.com/photo-1505691938895-1758d7feb511?auto=format&fit=crop&w=1200&q=80",
            "https://images.unsplash.com/photo-1493809842364-78817add7ffb?auto=format&fit=crop&w=1200&q=80",
        ],
        "rooms": [
            {"room_name": "Garden View Studio", "room_type": "studio", "max_guests": 2, "hourly_rate_inr": 399, "daily_rate_inr": 2800, "total_units": 4},
        ],
    },
    {
        "stay_code": "IH-STS-BLR03",
        "slug": "whitefield-itpl-corporate-residence-bengaluru",
        "title": "Whitefield ITPL Corporate Serviced Residence",
        "description": "Spacious 2 BHK corporate residence 5 minutes from ITPL and Whitefield Metro. Book by the hour for day-use work retreats or daily for extended project visits.",
        "stay_type": "serviced_apartment",
        "region_slug": "east",
        "locality": "Whitefield",
        "pincode": "560066",
        "address": "EPIP Zone, Near ITPL Main Road, Whitefield, Bengaluru 560066",
        "hourly_rate_inr": 500,
        "daily_rate_inr": 3600,
        "min_hours": 3,
        "cleaning_fee_inr": 350,
        "max_guests": 4,
        "bedrooms": 2,
        "bathrooms": 2,
        "is_featured": True,
        "rating": 4.8,
        "review_count": 29,
        "amenities": ["High Speed Wi-Fi", "Covered Parking", "Gymnasium", "Power Backup", "24x7 Security", "Washing Machine"],
        "images": [
            "https://images.unsplash.com/photo-1560185127-6ed189bf02f4?auto=format&fit=crop&w=1200&q=80",
            "https://images.unsplash.com/photo-1560185007-cde436f6a4d0?auto=format&fit=crop&w=1200&q=80",
        ],
        "rooms": [
            {"room_name": "2 BHK Corporate Apartment", "room_type": "apartment", "max_guests": 4, "hourly_rate_inr": 500, "daily_rate_inr": 3600, "total_units": 2},
            {"room_name": "Executive Private Room", "room_type": "deluxe", "max_guests": 2, "hourly_rate_inr": 350, "daily_rate_inr": 2400, "total_units": 3},
        ],
    },
    {
        "stay_code": "IH-STS-BLR04",
        "slug": "hebbal-airport-corridor-transit-suite-bengaluru",
        "title": "Hebbal Airport Corridor Transit & Day-Use Suite",
        "description": "Quick 25-minute drive to Kempegowda International Airport. Ideal for flight transit rest, hourly refresh stays, and family overnight bookings near Manyata Tech Park.",
        "stay_type": "guest_suite",
        "region_slug": "north",
        "locality": "Hebbal",
        "pincode": "560024",
        "address": "Bellary Road, Near Esteem Mall, Hebbal, Bengaluru 560024",
        "hourly_rate_inr": 350,
        "daily_rate_inr": 2500,
        "min_hours": 3,
        "cleaning_fee_inr": 250,
        "max_guests": 3,
        "bedrooms": 1,
        "bathrooms": 1,
        "is_featured": True,
        "rating": 4.7,
        "review_count": 24,
        "amenities": ["High Speed Wi-Fi", "Air Conditioning", "Covered Parking", "24x7 Security", "Power Backup"],
        "images": [
            "https://images.unsplash.com/photo-1512918728675-ed5a9ecdebfd?auto=format&fit=crop&w=1200&q=80",
            "https://images.unsplash.com/photo-1554995207-c18c203602cb?auto=format&fit=crop&w=1200&q=80",
        ],
        "rooms": [
            {"room_name": "Airport Transit Deluxe Room", "room_type": "deluxe", "max_guests": 2, "hourly_rate_inr": 350, "daily_rate_inr": 2500, "total_units": 4},
        ],
    },
    {
        "stay_code": "IH-STS-BLR05",
        "slug": "mg-road-cbd-luxury-boutique-loft-bengaluru",
        "title": "MG Road CBD Luxury Boutique Loft",
        "description": "Premium central Bengaluru loft overlooking Cubbon Park belt, 3 minutes from MG Road Metro. Available for hourly executive meetings, day-use, and luxury daily stays.",
        "stay_type": "boutique_room",
        "region_slug": "central",
        "locality": "MG Road",
        "pincode": "560001",
        "address": "Church Street Cross, Off MG Road, Bengaluru 560001",
        "hourly_rate_inr": 600,
        "daily_rate_inr": 4800,
        "min_hours": 3,
        "cleaning_fee_inr": 400,
        "max_guests": 3,
        "bedrooms": 1,
        "bathrooms": 1,
        "is_featured": True,
        "rating": 4.9,
        "review_count": 51,
        "amenities": ["High Speed Wi-Fi", "Air Conditioning", "Smart TV", "Dedicated Workspace", "Lift", "24x7 Security"],
        "images": [
            "https://images.unsplash.com/photo-1560184897-ae75f418493e?auto=format&fit=crop&w=1200&q=80",
            "https://images.unsplash.com/photo-1484154218962-a197022b5858?auto=format&fit=crop&w=1200&q=80",
        ],
        "rooms": [
            {"room_name": "CBD Designer Loft", "room_type": "suite", "max_guests": 3, "hourly_rate_inr": 600, "daily_rate_inr": 4800, "total_units": 2},
        ],
    },
    {
        "stay_code": "IH-STS-BLR06",
        "slug": "rajajinagar-metro-family-homestay-bengaluru",
        "title": "Rajajinagar Metro Family Homestay & Private Suite",
        "description": "Peaceful, spotless family homestay close to Orion Mall and Rajajinagar Metro Station. Flexible hourly and daily booking with home-style comfort and covered parking.",
        "stay_type": "homestay",
        "region_slug": "west",
        "locality": "Rajajinagar",
        "pincode": "560010",
        "address": "2nd Block, Dr. Rajkumar Road, Rajajinagar, Bengaluru 560010",
        "hourly_rate_inr": 320,
        "daily_rate_inr": 2300,
        "min_hours": 3,
        "cleaning_fee_inr": 200,
        "max_guests": 4,
        "bedrooms": 2,
        "bathrooms": 2,
        "is_featured": False,
        "rating": 4.7,
        "review_count": 19,
        "amenities": ["High Speed Wi-Fi", "Covered Parking", "Kitchenette", "Power Backup", "Water Supply"],
        "images": [
            "https://images.unsplash.com/photo-1600585154340-be6161a56a0c?auto=format&fit=crop&w=1200&q=80",
            "https://images.unsplash.com/photo-1568605114967-8130f3a36994?auto=format&fit=crop&w=1200&q=80",
        ],
        "rooms": [
            {"room_name": "Family 2 BHK Suite", "room_type": "apartment", "max_guests": 4, "hourly_rate_inr": 320, "daily_rate_inr": 2300, "total_units": 2},
        ],
    },
]


def seed_short_term_stays(db: Session) -> int:
    existing_count = db.scalar(select(func.count(ShortTermStay.id))) or 0
    if existing_count > 0:
        return 0

    created = 0
    for item in DEMO_STAYS:
        reg = db.scalar(select(Region).where(Region.slug == item["region_slug"]))
        loc = db.scalar(select(Location).where(func.lower(Location.locality) == item["locality"].lower()))
        stay = ShortTermStay(
            stay_code=item["stay_code"],
            slug=item["slug"],
            title=item["title"],
            description=item["description"],
            stay_type=item["stay_type"],
            state_name="Karnataka",
            city_name="Bengaluru",
            region_id=reg.id if reg else None,
            region_name=reg.name if reg else "Bengaluru",
            location_id=loc.id if loc else None,
            locality=loc.locality if loc else item["locality"],
            address=item["address"],
            pincode=loc.pincode if loc else item["pincode"],
            latitude=loc.latitude if loc else 12.9716,
            longitude=loc.longitude if loc else 77.5946,
            hourly_rate_inr=item["hourly_rate_inr"],
            daily_rate_inr=item["daily_rate_inr"],
            min_hours=item["min_hours"],
            cleaning_fee_inr=item["cleaning_fee_inr"],
            tax_rate_pct=12.0,
            max_guests=item["max_guests"],
            bedrooms=item["bedrooms"],
            bathrooms=item["bathrooms"],
            amenities_json=json.dumps(item["amenities"]),
            images_json=json.dumps(item["images"]),
            primary_image=item["images"][0],
            status="published",
            is_featured=item["is_featured"],
            is_verified=False,
            is_instant_book=True,
            is_demo=True,
            rating=item["rating"],
            review_count=item["review_count"],
        )
        db.add(stay)
        db.flush()
        for r in item["rooms"]:
            db.add(
                ShortTermRoom(
                    stay_id=stay.id,
                    room_name=r["room_name"],
                    room_type=r["room_type"],
                    max_guests=r["max_guests"],
                    hourly_rate_inr=r["hourly_rate_inr"],
                    daily_rate_inr=r["daily_rate_inr"],
                    total_units=r["total_units"],
                    is_active=True,
                )
            )
        created += 1

    db.flush()
    return created
