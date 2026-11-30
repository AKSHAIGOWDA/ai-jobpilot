"use client";

import { useEffect, useState } from "react";
import { Loader2, Save } from "lucide-react";
import { toast } from "sonner";
import { profileApi } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export default function ProfilePage() {
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    phone: "",
    location: "",
    summary: "",
    total_experience: "",
    current_designation: "",
    current_company: "",
    current_salary: "",
    expected_salary: "",
    notice_period: "",
    preferred_locations: "",
    preferred_work_mode: "remote,hybrid",
    linkedin_url: "",
    github_url: "",
    portfolio_url: "",
  });

  useEffect(() => {
    profileApi
      .get()
      .then((p) => {
        setForm({
          phone: p.phone || "",
          location: p.location || "",
          summary: p.summary || "",
          total_experience: p.total_experience?.toString() || "",
          current_designation: p.current_designation || "",
          current_company: p.current_company || "",
          current_salary: p.current_salary?.toString() || "",
          expected_salary: p.expected_salary?.toString() || "",
          notice_period: p.notice_period || "",
          preferred_locations: (p.preferred_locations || []).join(", "),
          preferred_work_mode: (p.preferred_work_mode || []).join(", "),
          linkedin_url: p.linkedin_url || "",
          github_url: p.github_url || "",
          portfolio_url: p.portfolio_url || "",
        });
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await profileApi.update({
        phone: form.phone || null,
        location: form.location || null,
        summary: form.summary || null,
        total_experience: form.total_experience ? parseFloat(form.total_experience) : null,
        current_designation: form.current_designation || null,
        current_company: form.current_company || null,
        current_salary: form.current_salary ? parseFloat(form.current_salary) : null,
        expected_salary: form.expected_salary ? parseFloat(form.expected_salary) : null,
        notice_period: form.notice_period || null,
        preferred_locations: form.preferred_locations
          ? form.preferred_locations.split(",").map((s) => s.trim()).filter(Boolean)
          : [],
        preferred_work_mode: form.preferred_work_mode
          ? form.preferred_work_mode.split(",").map((s) => s.trim()).filter(Boolean)
          : [],
        linkedin_url: form.linkedin_url || null,
        github_url: form.github_url || null,
        portfolio_url: form.portfolio_url || null,
      });
      toast.success("Candidate profile saved");
    } catch (err: any) {
      toast.error(err.message || "Failed to save profile");
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <div className="text-muted-foreground">Loading profile...</div>;
  }

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Candidate Profile</h1>
        <p className="text-muted-foreground">
          Your master profile used for AI job matching, resume tailoring, and authorized applications.
        </p>
      </div>

      <form onSubmit={handleSave} className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle>Personal & Contact</CardTitle>
            <CardDescription>Basic details and current location</CardDescription>
          </CardHeader>
          <CardContent className="grid gap-4 md:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="phone">Phone</Label>
              <Input id="phone" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} placeholder="+91 9876543210" />
            </div>
            <div className="space-y-2">
              <Label htmlFor="location">Current Location</Label>
              <Input id="location" value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} placeholder="Bengaluru, India" />
            </div>
            <div className="space-y-2 md:col-span-2">
              <Label htmlFor="summary">Professional Summary</Label>
              <textarea
                id="summary"
                rows={4}
                className="flex w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                value={form.summary}
                onChange={(e) => setForm({ ...form, summary: e.target.value })}
                placeholder="Brief summary of your experience, core strengths, and career goals..."
              />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Experience & Compensation (INR)</CardTitle>
            <CardDescription>Used for matching and application form preparation</CardDescription>
          </CardHeader>
          <CardContent className="grid gap-4 md:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="exp">Total Experience (Years)</Label>
              <Input id="exp" type="number" step="0.5" value={form.total_experience} onChange={(e) => setForm({ ...form, total_experience: e.target.value })} />
            </div>
            <div className="space-y-2">
              <Label htmlFor="notice">Notice Period</Label>
              <Input id="notice" value={form.notice_period} onChange={(e) => setForm({ ...form, notice_period: e.target.value })} placeholder="30 days / Immediate" />
            </div>
            <div className="space-y-2">
              <Label htmlFor="desig">Current Designation</Label>
              <Input id="desig" value={form.current_designation} onChange={(e) => setForm({ ...form, current_designation: e.target.value })} placeholder="Data Engineer" />
            </div>
            <div className="space-y-2">
              <Label htmlFor="comp">Current Company</Label>
              <Input id="comp" value={form.current_company} onChange={(e) => setForm({ ...form, current_company: e.target.value })} />
            </div>
            <div className="space-y-2">
              <Label htmlFor="csal">Current CTC (INR / Year)</Label>
              <Input id="csal" type="number" value={form.current_salary} onChange={(e) => setForm({ ...form, current_salary: e.target.value })} placeholder="1800000" />
            </div>
            <div className="space-y-2">
              <Label htmlFor="esal">Expected CTC (INR / Year)</Label>
              <Input id="esal" type="number" value={form.expected_salary} onChange={(e) => setForm({ ...form, expected_salary: e.target.value })} placeholder="2400000" />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Preferences & Links</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-4 md:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="prefLoc">Preferred Locations (comma-separated)</Label>
              <Input id="prefLoc" value={form.preferred_locations} onChange={(e) => setForm({ ...form, preferred_locations: e.target.value })} placeholder="Bengaluru, Hyderabad, Remote" />
            </div>
            <div className="space-y-2">
              <Label htmlFor="prefMode">Work Mode (comma-separated)</Label>
              <Input id="prefMode" value={form.preferred_work_mode} onChange={(e) => setForm({ ...form, preferred_work_mode: e.target.value })} placeholder="remote, hybrid, onsite" />
            </div>
            <div className="space-y-2">
              <Label htmlFor="linkedin">LinkedIn URL</Label>
              <Input id="linkedin" value={form.linkedin_url} onChange={(e) => setForm({ ...form, linkedin_url: e.target.value })} />
            </div>
            <div className="space-y-2">
              <Label htmlFor="github">GitHub URL</Label>
              <Input id="github" value={form.github_url} onChange={(e) => setForm({ ...form, github_url: e.target.value })} />
            </div>
          </CardContent>
        </Card>

        <Button type="submit" disabled={saving}>
          {saving ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Save className="mr-2 h-4 w-4" />}
          Save Profile
        </Button>
      </form>
    </div>
  );
}
