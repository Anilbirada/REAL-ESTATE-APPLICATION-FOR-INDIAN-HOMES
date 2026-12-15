"use client";

import React from "react";
import { MapPin, ExternalLink } from "lucide-react";

interface PropertyMapProps {
  latitude?: number | null;
  longitude?: number | null;
  title: string;
  address?: string;
}

export default function PropertyMap({ latitude, longitude, title, address }: PropertyMapProps) {
  const lat = latitude ?? 12.9716;
  const lng = longitude ?? 77.5946;
  const googleKey = process.env.NEXT_PUBLIC_GOOGLE_MAPS_API_KEY;

  const embedUrl = googleKey
    ? `https://www.google.com/maps/embed/v1/place?key=${googleKey}&q=${lat},${lng}&zoom=14`
    : `https://www.openstreetmap.org/export/embed.html?bbox=${lng - 0.025}%2C${lat - 0.018}%2C${lng + 0.025}%2C${lat + 0.018}&layer=mapnik&marker=${lat}%2C${lng}`;

  const externalMapsUrl = `https://www.google.com/maps/search/?api=1&query=${lat},${lng}`;

  return (
    <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50 px-4 py-3">
        <div className="flex items-center gap-2 text-sm font-semibold text-slate-800">
          <MapPin className="h-4 w-4 text-blue-600" />
          <span>{address || title}</span>
        </div>
        <a
          href={externalMapsUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:underline"
        >
          Open in Google Maps <ExternalLink className="h-3.5 w-3.5" />
        </a>
      </div>
      <iframe
        title={`Map for ${title}`}
        src={embedUrl}
        className="h-72 w-full border-0"
        loading="lazy"
        referrerPolicy="no-referrer-when-downgrade"
      />
    </div>
  );
}
