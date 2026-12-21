export const BUILDING_AGE_OPTIONS = [
  "New Building",
  "1 Year Property",
  "2 Year Property",
  "3 Years",
  "4 Years",
  "5 Years",
  "5–10 Years",
  "10+ Years",
] as const;

export type BuildingAgeOption = (typeof BUILDING_AGE_OPTIONS)[number];
