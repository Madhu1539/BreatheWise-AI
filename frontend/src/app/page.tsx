"use client";
import Link from "next/link";
import { Wind, Shield, BarChart3, Users } from "lucide-react";

const features = [
  { icon: Wind, title: "Real-time AQI", desc: "Live NAQI readings from CPCB & OpenAQ stations near you" },
  { icon: Shield, title: "Personalised Plans", desc: "AI-generated daily action plans tailored to your household" },
  { icon: BarChart3, title: "Impact Tracking", desc: "See how your choices affect your exposure in numbers" },
  { icon: Users, title: "Community Actions", desc: "Join local groups to push for cleaner air together" },
];

const AQI_SCALE = [
  { label: "Good", color: "bg-emerald-500", range: "0-50" },
  { label: "Satisfactory", color: "bg-green-400", range: "51-100" },
  { label: "Moderate", color: "bg-yellow-400", range: "101-200" },
  { label: "Poor", color: "bg-orange-500", range: "201-300" },
  { label: "Very Poor", color: "bg-red-600", range: "301-400" },
  { label: "Severe", color: "bg-purple-800", range: "401+" },
];

export default function LandingPage() {
  return (
    <div className="flex flex-col min-h-screen bg-gradient-to-b from-sky-50 to-white">
      <nav aria-label="Main navigation" className="flex items-center justify-between px-6 py-4 border-b border-sky-100 bg-white/80 backdrop-blur sticky top-0 z-10">
        <div className="flex items-center gap-2">
          <Wind className="text-sky-600 w-6 h-6" aria-hidden="true" />
          <span className="font-bold text-gray-900 text-lg">BreatheWise</span>
        </div>
        <div className="flex gap-3">
          <Link href="/auth/login" className="px-4 py-2 text-sm font-medium text-gray-700 hover:text-sky-700 transition-colors">
            Sign In
          </Link>
          <Link href="/auth/register" className="px-4 py-2 text-sm font-medium text-white bg-sky-600 rounded-lg hover:bg-sky-700 transition-colors">
            Get Started
          </Link>
        </div>
      </nav>

      <main className="flex-1">
        <section className="text-center px-6 py-20 max-w-3xl mx-auto">
          <div className="inline-flex items-center gap-2 bg-sky-100 text-sky-800 text-sm font-medium px-3 py-1 rounded-full mb-6">
            <span className="w-2 h-2 rounded-full bg-sky-600 animate-pulse" aria-hidden="true" />
            Live air quality monitoring
          </div>
          <h1 className="text-5xl font-extrabold text-gray-900 leading-tight mb-4">
            Breathe smarter.<br />
            <span className="text-sky-700">Live healthier.</span>
          </h1>
          <p className="text-xl text-gray-600 mb-10 max-w-xl mx-auto">
            BreatheWise AI monitors urban air pollution and gives you personalised, science-backed
            guidance to protect your family every single day.
          </p>
          <div className="flex flex-col sm:flex-row gap-3 justify-center">
            <Link href="/auth/register" className="px-8 py-3.5 text-base font-semibold text-white bg-sky-600 rounded-xl hover:bg-sky-700 transition-colors shadow-md shadow-sky-200">
              Get Started Free
            </Link>
            <Link href="/auth/login" className="px-8 py-3.5 text-base font-semibold text-gray-700 bg-white border border-gray-200 rounded-xl hover:bg-gray-50 transition-colors">
              Sign In
            </Link>
          </div>
        </section>

        <section className="px-6 max-w-3xl mx-auto mb-16">
          <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
            <p className="text-xs font-semibold text-gray-600 uppercase tracking-wider mb-4">India National AQI Scale</p>
            <div className="grid grid-cols-3 sm:grid-cols-6 gap-2">
              {AQI_SCALE.map((a) => (
                <div key={a.label} className="flex flex-col items-center gap-1">
                  <div className={`w-10 h-10 rounded-lg ${a.color}`} aria-hidden="true" />
                  <span className="text-xs font-medium text-gray-700 text-center">{a.label}</span>
                  <span className="text-xs text-gray-600">{a.range}</span>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className="px-6 max-w-5xl mx-auto mb-20">
          <h2 className="text-3xl font-bold text-gray-900 text-center mb-12">
            Everything you need to protect your household
          </h2>
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-6">
            {features.map((f) => (
              <div key={f.title} className="bg-white rounded-2xl border border-gray-100 shadow-sm p-6 flex flex-col gap-3 hover:shadow-md transition-shadow">
                <div className="w-10 h-10 rounded-xl bg-sky-50 flex items-center justify-center">
                  <f.icon className="w-5 h-5 text-sky-600" aria-hidden="true" />
                </div>
                <h3 className="font-semibold text-gray-900">{f.title}</h3>
                <p className="text-sm text-gray-600 leading-relaxed">{f.desc}</p>
              </div>
            ))}
          </div>
        </section>
      </main>

      <footer className="text-center py-6 text-sm text-gray-600 border-t border-gray-100">
        &copy; 2026 BreatheWise AI &middot; Data from CPCB &amp; OpenAQ
      </footer>
    </div>
  );
}

