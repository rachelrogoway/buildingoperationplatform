"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import clsx from "clsx";

const nav = [
  { href: "/dashboard", label: "Dashboard", icon: "◈" },
  { href: "/devices", label: "Devices", icon: "⊡" },
  { href: "/alerts", label: "Alerts", icon: "⚠" },
  { href: "/events", label: "Events", icon: "≡" },
  { href: "/schedules", label: "Schedules", icon: "◷" },
  { href: "/reports", label: "Reports", icon: "⊕" },
  { href: "/rules", label: "Rules", icon: "⚡" },
  { href: "/settings", label: "Settings", icon: "⚙" },
];

export default function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="fixed inset-y-0 left-0 w-56 bg-[#1E293B] flex flex-col z-50">
      {/* Logo */}
      <div className="px-5 py-6 border-b border-slate-700">
        <div className="text-white font-semibold text-sm tracking-wide">Building Operation</div>
        <div className="text-slate-400 text-xs mt-0.5">Platform</div>
      </div>

      {/* Nav */}
      <nav className="flex-1 px-3 py-4 space-y-1">
        {nav.map((item) => {
          const active = pathname.startsWith(item.href);
          return (
            <Link
              key={item.href}
              href={item.href}
              className={clsx(
                "flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors",
                active
                  ? "bg-blue-600 text-white"
                  : "text-slate-400 hover:text-white hover:bg-slate-700"
              )}
            >
              <span className="text-base leading-none">{item.icon}</span>
              {item.label}
            </Link>
          );
        })}
      </nav>

      {/* Footer */}
      <div className="px-5 py-4 border-t border-slate-700">
        <div className="text-slate-500 text-xs">v1.0 — Demo Mode</div>
      </div>
    </aside>
  );
}
