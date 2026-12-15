import Link from "next/link";
import { Building2, Mail, MapPin, Phone, ShieldCheck } from "lucide-react";

const BENGALURU_REGIONS = [
  { name: "North Bengaluru", slug: "north" },
  { name: "South Bengaluru", slug: "south" },
  { name: "East Bengaluru", slug: "east" },
  { name: "West Bengaluru", slug: "west" },
  { name: "Central Bengaluru", slug: "central" },
];

const POPULAR_LOCALITIES = [
  { name: "Whitefield", slug: "whitefield" },
  { name: "Indiranagar", slug: "indiranagar" },
  { name: "HSR Layout", slug: "hsr-layout" },
  { name: "Yelahanka", slug: "yelahanka" },
  { name: "Jayanagar", slug: "jayanagar" },
  { name: "Electronic City", slug: "electronic-city" },
  { name: "Hebbal", slug: "hebbal" },
  { name: "Sarjapur Road", slug: "sarjapur-road" },
  { name: "Rajajinagar", slug: "rajajinagar" },
  { name: "MG Road", slug: "mg-road" },
];

export default function Footer() {
  return (
    <footer className="border-t border-slate-200 bg-slate-50 text-slate-700">
      <div className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
        <div className="grid gap-10 md:grid-cols-2 lg:grid-cols-4">
          <div>
            <img src="/logo.png" alt="INDIAN HOMES" className="h-12 w-auto object-contain" />
            <p className="mt-4 text-sm leading-relaxed text-slate-600">
              Bengaluru&apos;s end-to-end real estate marketplace and enterprise property management ecosystem covering all
              5 regions and 74 localities of Bengaluru, Karnataka.
            </p>
            <div className="mt-4 inline-flex items-center gap-2 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">
              <ShieldCheck className="h-3.5 w-3.5" />
              Bengaluru, Karnataka • RERA-Ready
            </div>
          </div>

          <div>
            <h3 className="text-sm font-bold uppercase tracking-wider text-slate-900">Bengaluru Regions</h3>
            <ul className="mt-4 space-y-2 text-sm">
              <li>
                <Link href="/properties/bengaluru" className="font-semibold text-blue-600 hover:underline">
                  All Bengaluru Properties
                </Link>
              </li>
              {BENGALURU_REGIONS.map((r) => (
                <li key={r.slug}>
                  <Link href={`/properties/bengaluru/${r.slug}`} className="text-slate-600 transition hover:text-blue-600">
                    {r.name}
                  </Link>
                </li>
              ))}
            </ul>
          </div>

          <div>
            <h3 className="text-sm font-bold uppercase tracking-wider text-slate-900">Popular Localities</h3>
            <ul className="mt-4 grid grid-cols-2 gap-2 text-sm">
              {POPULAR_LOCALITIES.map((l) => (
                <li key={l.slug}>
                  <Link href={`/properties/bengaluru/${l.slug}`} className="text-slate-600 transition hover:text-blue-600">
                    {l.name}
                  </Link>
                </li>
              ))}
            </ul>
          </div>

          <div>
            <h3 className="text-sm font-bold uppercase tracking-wider text-slate-900">Contact INDIAN HOMES</h3>
            <ul className="mt-4 space-y-3 text-sm text-slate-600">
              <li className="flex items-start gap-2.5">
                <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-blue-600" />
                <span>Whitefield Main Road, East Bengaluru, Karnataka 560066</span>
              </li>
              <li className="flex items-center gap-2.5">
                <Phone className="h-4 w-4 shrink-0 text-blue-600" />
                <span>+91 1800-120-4663 (Toll Free)</span>
              </li>
              <li className="flex items-center gap-2.5">
                <Mail className="h-4 w-4 shrink-0 text-blue-600" />
                <span>support@indianhomes.in</span>
              </li>
              <li className="flex items-center gap-2.5">
                <Building2 className="h-4 w-4 shrink-0 text-purple-600" />
                <Link href="/dashboard" className="font-semibold text-blue-600 hover:underline">
                  Enterprise CRM &amp; Dashboard →
                </Link>
              </li>
            </ul>
          </div>
        </div>

        <div className="mt-10 border-t border-slate-200 pt-6 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between text-xs text-slate-500">
          <p>© {new Date().getFullYear()} INDIAN HOMES — Bengaluru Real Estate Platform.</p>
          <p>
            Listings marked <span className="font-semibold text-amber-700">DEMO</span> are illustrative demonstration records,
            not verified live market listings. Peripheral areas (Devanahalli, Anekal) represent extended Bengaluru market coverage.
          </p>
        </div>
      </div>
    </footer>
  );
}
