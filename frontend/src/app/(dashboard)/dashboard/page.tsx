"use client";

import { useEffect, useState } from "react";
import { Briefcase, CheckCircle2, Percent, Send, Sparkles, Trophy, Calendar } from "lucide-react";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { analyticsApi } from "@/lib/api";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

interface DashboardStats {
  total_jobs_discovered: number;
  verified_jobs: number;
  strong_matches: number;
  applications_submitted: number;
  interviews_scheduled: number;
  offers_received: number;
  application_success_rate: number;
}

export default function DashboardPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [statusData, setStatusData] = useState<{ status: string; count: number }[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      analyticsApi.dashboard().then(setStats).catch(() => {}),
      analyticsApi.applications().then(setStatusData).catch(() => {}),
    ]).finally(() => setLoading(false));
  }, []);

  const cards = [
    { label: "Jobs Discovered", value: stats?.total_jobs_discovered ?? 0, icon: Briefcase },
    { label: "Verified Jobs", value: stats?.verified_jobs ?? 0, icon: CheckCircle2 },
    { label: "Strong Matches", value: stats?.strong_matches ?? 0, icon: Sparkles },
    { label: "Applications Submitted", value: stats?.applications_submitted ?? 0, icon: Send },
    { label: "Interviews Scheduled", value: stats?.interviews_scheduled ?? 0, icon: Calendar },
    { label: "Offers Received", value: stats?.offers_received ?? 0, icon: Trophy },
    { label: "Offer Rate", value: `${stats?.application_success_rate ?? 0}%`, icon: Percent },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Dashboard</h1>
        <p className="text-muted-foreground">Overview of your job discovery, matching, and applications.</p>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        {cards.map((c) => {
          const Icon = c.icon;
          return (
            <Card key={c.label}>
              <CardHeader className="flex flex-row items-center justify-between pb-2">
                <CardTitle className="text-sm font-medium text-muted-foreground">{c.label}</CardTitle>
                <Icon className="h-4 w-4 text-muted-foreground" />
              </CardHeader>
              <CardContent>
                <div className="text-2xl font-bold">{loading ? "—" : c.value}</div>
              </CardContent>
            </Card>
          );
        })}
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Application Status Distribution</CardTitle>
            <CardDescription>Live breakdown from your tracked applications</CardDescription>
          </CardHeader>
          <CardContent className="h-64">
            {statusData.length === 0 ? (
              <div className="h-full flex items-center justify-center text-sm text-muted-foreground">
                No applications tracked yet.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={statusData}>
                  <XAxis dataKey="status" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="count" fill="hsl(var(--primary))" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Quick Workflow</CardTitle>
            <CardDescription>Recommended steps for your job search</CardDescription>
          </CardHeader>
          <CardContent className="text-sm text-muted-foreground space-y-2.5">
            <p>1. Complete your <a href="/profile" className="text-primary underline">Candidate Profile</a> (skills, experience, INR salary).</p>
            <p>2. Upload &amp; parse your master resume in <a href="/resumes" className="text-primary underline">Resume Manager</a>.</p>
            <p>3. Discover or import jobs in <a href="/jobs" className="text-primary underline">Discover Jobs</a> and run Verify + Match.</p>
            <p>4. Connect Gmail in <a href="/settings" className="text-primary underline">Settings</a> and configure <a href="/automation" className="text-primary underline">Automation Rules</a>.</p>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
