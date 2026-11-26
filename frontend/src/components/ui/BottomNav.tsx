"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Home, MessageCircle, Zap, Layers, Users } from "lucide-react";

const NAV_ITEMS = [
  { href: "/dashboard", icon: Home, label: "Home" },
  { href: "/plan", icon: Layers, label: "Plan" },
  { href: "/ask", icon: MessageCircle, label: "Ask AI" },
  { href: "/impact", icon: Zap, label: "Impact" },
  { href: "/community", icon: Users, label: "Community" },
];

export default function BottomNav() {
  const path = usePathname();
  return (
    <nav aria-label="Primary navigation" className="fixed bottom-0 left-0 right-0 bg-white border-t border-gray-200 z-20 safe-area-pb">
      <div className="max-w-lg mx-auto flex">
        {NAV_ITEMS.map((item) => {
          const active = path === item.href;
          return (
            <Link
              key={item.href}
              href={item.href}
              aria-current={active ? "page" : undefined}
              className={`flex-1 flex flex-col items-center py-3 gap-0.5 transition-colors ${
                active ? "text-sky-700 font-semibold" : "text-gray-600 hover:text-gray-900"
              }`}
            >
              <item.icon className="w-5 h-5" aria-hidden="true" />
              <span className="text-xs font-medium">{item.label}</span>
            </Link>
          );
        })}
      </div>
    </nav>
  );
}
