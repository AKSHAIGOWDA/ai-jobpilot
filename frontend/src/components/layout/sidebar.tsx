"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Bell,
  Bot,
  Briefcase,
  Calendar,
  FileText,
  Globe,
  Kanban,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Settings,
  Sparkles,
  Sun,
  User,
  Workflow,
  X,
} from "lucide-react";
import { useTheme } from "next-themes";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { authApi } from "@/lib/api";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/jobs", label: "Discover Jobs", icon: Briefcase },
  { href: "/sources", label: "Job Sources", icon: Globe },
  { href: "/matches", label: "My Matches", icon: Sparkles },
  { href: "/applications", label: "Applications", icon: Kanban },
  { href: "/automation", label: "Automation Rules", icon: Workflow },
  { href: "/resumes", label: "Resume Manager", icon: FileText },
  { href: "/interviews", label: "Interview Prep", icon: Calendar },
  { href: "/assistant", label: "AI Assistant", icon: Bot },
  { href: "/notifications", label: "Notifications", icon: Bell },
  { href: "/profile", label: "Profile", icon: User },
  { href: "/settings", label: "Settings", icon: Settings },
];

const ACCENT_SWATCHES = [
  { id: "forest", label: "Forest", color: "#1f6b45" },
  { id: "cobalt", label: "Cobalt", color: "#2342e8" },
  { id: "ember", label: "Ember", color: "#b83c0b" },
  { id: "plum", label: "Plum", color: "#7a2eb8" },
];

export function Sidebar() {
  const pathname = usePathname();
  const router = useRouter();
  const { theme, setTheme } = useTheme();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [accent, setAccent] = useState("forest");

  useEffect(() => {
    const saved = localStorage.getItem("jobpilot-accent") || "forest";
    setAccent(saved);
    document.documentElement.setAttribute("data-accent", saved);
  }, []);

  const selectAccent = (id: string) => {
    setAccent(id);
    localStorage.setItem("jobpilot-accent", id);
    document.documentElement.setAttribute("data-accent", id);
  };

  const handleLogout = async () => {
    try {
      await authApi.logout();
      toast.success("Signed out");
      router.push("/login");
    } catch {
      router.push("/login");
    }
  };

  const navContent = (
    <div className="flex h-full flex-col justify-between py-5">
      <div>
        <div className="flex items-center gap-3 px-4 mb-7">
          <div className="h-9 w-9 rounded-[9px] bg-foreground text-background flex items-center justify-center font-display font-bold text-sm tracking-tight">
            JP
          </div>
          <div className="leading-tight">
            <span className="font-display font-bold text-base tracking-tight block">AI JobPilot</span>
            <span className="font-mono text-[11px] text-muted-foreground uppercase tracking-wider">Workspace</span>
          </div>
        </div>
        <nav className="space-y-1 px-2.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href || pathname.startsWith(item.href + "/");
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className={cn(
                  "flex items-center gap-3 rounded-full px-3.5 py-2 text-sm font-medium transition-colors",
                  active
                    ? "bg-primary text-primary-foreground"
                    : "text-muted-foreground hover:bg-secondary hover:text-foreground"
                )}
              >
                <Icon className="h-4 w-4" />
                {item.label}
              </Link>
            );
          })}
        </nav>
      </div>
      <div className="px-3 space-y-2 border-t pt-4">
        <div className="flex items-center justify-between px-2 py-1">
          <span className="font-mono text-[11px] uppercase tracking-wider text-muted-foreground">Accent</span>
          <div className="flex items-center gap-1.5" role="radiogroup" aria-label="Accent color">
            {ACCENT_SWATCHES.map((s) => (
              <button
                key={s.id}
                type="button"
                title={s.label}
                aria-label={`${s.label} accent`}
                onClick={() => selectAccent(s.id)}
                style={{ backgroundColor: s.color }}
                className={cn(
                  "h-4 w-4 rounded-full transition-transform",
                  accent === s.id ? "ring-2 ring-offset-2 ring-foreground scale-110" : "opacity-75 hover:opacity-100"
                )}
              />
            ))}
          </div>
        </div>
        <Button
          variant="ghost"
          className="w-full justify-start gap-3"
          onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
        >
          {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          {theme === "dark" ? "Light Mode" : "Dark Mode"}
        </Button>
        <Button
          variant="ghost"
          className="w-full justify-start gap-3 text-destructive hover:text-destructive"
          onClick={handleLogout}
        >
          <LogOut className="h-4 w-4" />
          Sign Out
        </Button>
      </div>
    </div>
  );

  return (
    <>
      {/* Mobile header */}
      <div className="lg:hidden flex items-center justify-between border-b bg-background px-4 py-3">
        <div className="flex items-center gap-2.5">
          <div className="h-8 w-8 rounded-[8px] bg-foreground text-background flex items-center justify-center font-display font-bold text-xs">
            JP
          </div>
          <span className="font-display font-bold">AI JobPilot</span>
        </div>
        <Button variant="ghost" size="icon" onClick={() => setMobileOpen(!mobileOpen)}>
          {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </Button>
      </div>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="lg:hidden fixed inset-0 z-50 bg-background/80 backdrop-blur-sm">
          <div className="fixed inset-y-0 left-0 w-64 bg-background border-r">
            {navContent}
          </div>
        </div>
      )}

      {/* Desktop sidebar */}
      <aside className="hidden lg:block w-64 shrink-0 border-r bg-background min-h-screen">
        {navContent}
      </aside>
    </>
  );
}
