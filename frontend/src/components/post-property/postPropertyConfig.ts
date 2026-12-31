export type PostCategoryId =
  | "sale_houses_apartments"
  | "rent_houses_apartments"
  | "sale_new_projects"
  | "lands_plots"
  | "rent_shops_offices"
  | "sale_shops_offices"
  | "pg_guest_houses";

export interface PostCategoryMeta {
  id: PostCategoryId;
  label: string;
  shortDesc: string;
  defaultListingType: "buy" | "rent" | "pg";
  defaultBackendCategory: string;
  purposeBadge: "Sell" | "Rent" | "Commercial" | "PG";
}

export const POST_CATEGORIES: PostCategoryMeta[] = [
  {
    id: "sale_houses_apartments",
    label: "For Sale: Houses & Apartments",
    shortDesc: "Flats, Apartments, Independent Houses, Villas, Farm Houses & Duplexes for sale",
    defaultListingType: "buy",
    defaultBackendCategory: "apartment",
    purposeBadge: "Sell",
  },
  {
    id: "rent_houses_apartments",
    label: "For Rent: Houses & Apartments",
    shortDesc: "Flats, Builder Floors, Individual Houses, Villas & Duplexes for rent",
    defaultListingType: "rent",
    defaultBackendCategory: "apartment",
    purposeBadge: "Rent",
  },
  {
    id: "sale_new_projects",
    label: "For Sale: New Projects & Properties",
    shortDesc: "New Launch & Under Construction residential or commercial RERA projects",
    defaultListingType: "buy",
    defaultBackendCategory: "apartment",
    purposeBadge: "Sell",
  },
  {
    id: "lands_plots",
    label: "Lands & Plots",
    shortDesc: "Residential & commercial plots or land parcels for sale or rent",
    defaultListingType: "buy",
    defaultBackendCategory: "plot",
    purposeBadge: "Sell",
  },
  {
    id: "rent_shops_offices",
    label: "For Rent: Shops & Offices",
    shortDesc: "Commercial office spaces, retail shops & showrooms for rent or lease",
    defaultListingType: "rent",
    defaultBackendCategory: "commercial",
    purposeBadge: "Commercial",
  },
  {
    id: "sale_shops_offices",
    label: "For Sale: Shops & Offices",
    shortDesc: "Commercial office spaces, retail shops & showrooms for sale",
    defaultListingType: "buy",
    defaultBackendCategory: "commercial",
    purposeBadge: "Commercial",
  },
  {
    id: "pg_guest_houses",
    label: "PG & Guest Houses",
    shortDesc: "Paying Guest accommodations, Guest Houses & Roommate sharing",
    defaultListingType: "pg",
    defaultBackendCategory: "pg_coliving",
    purposeBadge: "PG",
  },
];

export const SALE_HOUSE_TYPES = [
  { label: "Flats / Apartments", backendCategory: "apartment", subtype: "flats_apartments" },
  { label: "Independent / Builder Floors", backendCategory: "independent_house", subtype: "builder_floors" },
  { label: "Farm House", backendCategory: "villa", subtype: "farm_house" },
  { label: "House & Villa", backendCategory: "villa", subtype: "house_villa" },
  { label: "Duplex", backendCategory: "independent_house", subtype: "duplex" },
] as const;

export const RENT_HOUSE_TYPES = [
  { label: "Flats / Apartments", backendCategory: "apartment", subtype: "flats_apartments" },
  { label: "Independent / Builder Floors", backendCategory: "independent_house", subtype: "builder_floors" },
  { label: "Individual House / Villa", backendCategory: "villa", subtype: "individual_house_villa" },
  { label: "Duplex", backendCategory: "independent_house", subtype: "duplex" },
] as const;

export const COMMERCIAL_SUBTYPES = [
  { label: "Office Space", subtype: "office" },
  { label: "Shop / Showroom", subtype: "shop" },
] as const;

export const PG_SUBTYPES = [
  { label: "Guest Houses", subtype: "guest_houses" },
  { label: "PG", subtype: "pg" },
  { label: "Roommate", subtype: "roommate" },
] as const;

export const NEW_PROJECT_PROPERTY_TYPES = [
  { label: "Apartments / Flats", backendCategory: "apartment" },
  { label: "Villas / Row Houses", backendCategory: "villa" },
  { label: "Independent Houses", backendCategory: "independent_house" },
  { label: "Residential Plots", backendCategory: "plot" },
  { label: "Commercial Offices / Shops", backendCategory: "commercial" },
] as const;

export const ROOM_CONFIGURATION_OPTIONS = [
  "0 RK",
  "1 RK",
  "1 BHK",
  "2 BHK",
  "3 BHK",
  "4 BHK",
  "5 BHK",
  "6+ BHK",
] as const;

export const BHK_OPTIONS = ["0 RK", "1 RK", "1 BHK", "2 BHK", "3 BHK", "4 BHK", "5 BHK", "6+ BHK"] as const;
export const BATHROOM_OPTIONS = ["1", "2", "3", "4", "4+"] as const;
export const CAR_PARKING_OPTIONS = ["0", "1", "2", "3", "3+"] as const;

export const FURNISHING_OPTIONS = [
  { label: "Furnished", value: "fully_furnished" },
  { label: "Semi-Furnished", value: "semi_furnished" },
  { label: "Unfurnished", value: "unfurnished" },
] as const;

export const FACING_OPTIONS = [
  "East",
  "North",
  "North-East",
  "North-West",
  "South",
  "South-East",
  "South-West",
  "West",
] as const;

export const MONTHS = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
] as const;

export const TOWERS_OPTIONS = ["1 to 3", "3 to 5", "5 to 10", "10 Plus"] as const;
export const FLOORS_RANGE_OPTIONS = ["1 to 5", "6 to 10", "11 to 20", "20+"] as const;

export const AREA_UNITS = [
  { label: "Sq.ft", value: "sqft", toSqft: 1 },
  { label: "Sq.yd", value: "sqyd", toSqft: 9 },
  { label: "Gunta", value: "gunta", toSqft: 1089 },
  { label: "Acre", value: "acre", toSqft: 43560 },
] as const;

export const COMMON_AMENITIES = [
  "24x7 Security",
  "Power Backup",
  "Covered Parking",
  "Lift",
  "Swimming Pool",
  "Gymnasium",
  "Clubhouse",
  "Children Play Area",
  "CCTV",
  "Water Supply",
  "Rainwater Harvesting",
  "Intercom",
  "Gated Community",
  "High Speed Wi-Fi",
] as const;

export function generateSmartListingCopy(params: {
  postCategory: PostCategoryId;
  typeLabel: string;
  bhk: string;
  bathrooms: string;
  furnishing: string;
  superBuiltup: string;
  plotArea: string;
  areaUnit: string;
  projectName: string;
  locality: string;
  regionName: string;
  facing: string;
  buildingAge: string;
  amenities: string[];
  bachelorsAllowed?: boolean | null;
  mealsIncluded?: boolean | null;
  developerName?: string;
}): { title: string; description: string } {
  const loc = params.locality ? `${params.locality}, Bengaluru` : "Bengaluru";
  const zoneText = params.regionName ? ` (${params.regionName})` : "";
  const furnLabel =
    params.furnishing === "fully_furnished"
      ? "Furnished"
      : params.furnishing === "unfurnished"
      ? "Unfurnished"
      : "Semi-Furnished";

  let title = "";
  let description = "";

  if (params.postCategory === "lands_plots") {
    const areaText = params.plotArea ? `${params.plotArea} ${params.areaUnit || "sq.ft"}` : "Prime";
    title = `${areaText} ${params.facing ? `${params.facing} Facing ` : ""}Plot in ${loc}`.slice(0, 70);
    description = `Well-located ${areaText} plot available in ${loc}${zoneText}. ${
      params.facing ? `Ideal ${params.facing} facing layout. ` : ""
    }${params.projectName ? `Located in ${params.projectName}. ` : ""}Clear title, strong road connectivity, and close to schools, hospitals, and daily conveniences in Bengaluru.`;
  } else if (params.postCategory === "pg_guest_houses") {
    const sub = params.typeLabel || "PG";
    title = `${furnLabel} ${sub} in ${loc}${params.mealsIncluded ? " with Meals" : ""}`.slice(0, 70);
    description = `Clean, comfortable ${furnLabel.toLowerCase()} ${sub} accommodation in ${loc}${zoneText}. ${
      params.mealsIncluded ? "Nutritious daily meals included. " : ""
    }Safe neighborhood with easy access to tech parks, metro/bus stops, and supermarkets.`;
  } else if (params.postCategory === "rent_shops_offices" || params.postCategory === "sale_shops_offices") {
    const purpose = params.postCategory === "rent_shops_offices" ? "for Rent" : "for Sale";
    const sub = params.typeLabel || "Commercial Space";
    const area = params.superBuiltup ? `${params.superBuiltup} sq.ft ` : "";
    title = `${area}${furnLabel} ${sub} ${purpose} in ${loc}`.slice(0, 70);
    description = `Prime ${area}${furnLabel.toLowerCase()} ${sub.toLowerCase()} available ${purpose} in ${loc}${zoneText}. ${
      params.projectName ? `Part of ${params.projectName}. ` : ""
    }High visibility, ample parking, and great connectivity to major Bengaluru business corridors.`;
  } else if (params.postCategory === "sale_new_projects") {
    const proj = params.projectName || "New Residential Project";
    title = `${proj} – New Launch in ${loc}`.slice(0, 70);
    description = `Introducing ${proj}${params.developerName ? ` by ${params.developerName}` : ""} in ${loc}${zoneText}. Thoughtfully designed modern layouts${
      params.superBuiltup ? ` starting from ${params.superBuiltup} sq.ft` : ""
    } with contemporary amenities${params.amenities.length ? ` including ${params.amenities.slice(0, 4).join(", ")}` : ""}.`;
  } else {
    const purpose = params.postCategory === "rent_houses_apartments" ? "for Rent" : "for Sale";
    const bhkText = params.bhk ? `${params.bhk} BHK ` : "";
    const sub = params.typeLabel || "Apartment";
    title = `${bhkText}${furnLabel} ${sub} ${purpose} in ${loc}`.slice(0, 70);
    description = `Spacious ${bhkText}${furnLabel.toLowerCase()} ${sub.toLowerCase()} available ${purpose} in ${loc}${zoneText}. ${
      params.superBuiltup ? `Super built-up area of ${params.superBuiltup} sq.ft` : "Well-ventilated layout"
    }${params.bathrooms ? ` with ${params.bathrooms} bathroom(s)` : ""}${
      params.facing ? `, ${params.facing} facing` : ""
    }${params.buildingAge ? ` (${params.buildingAge})` : ""}. ${
      params.bachelorsAllowed === true ? "Bachelors allowed. " : params.bachelorsAllowed === false ? "Preferred for families. " : ""
    }${params.projectName ? `Located in ${params.projectName}. ` : ""}${
      params.amenities.length ? `Amenities include ${params.amenities.slice(0, 5).join(", ")}.` : ""
    }`.trim();
  }

  return { title, description };
}
