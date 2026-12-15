import React, { Suspense } from "react";
import { PropertiesExplorer } from "@/app/properties/page";

export default async function CityListingPage({
  params,
}: {
  params: Promise<{ listingType: string; city: string }>;
}) {
  const { listingType } = await params;
  const validType = listingType === "rent" ? "rent" : "buy";

  return (
    <Suspense fallback={<div className="p-12 text-center text-slate-500">Loading Bengaluru properties...</div>}>
      <PropertiesExplorer initialListingType={validType} />
    </Suspense>
  );
}
