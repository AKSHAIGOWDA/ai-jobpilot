"use client";

import { useEffect, useState } from "react";
import { Loader2, Save, ShieldAlert } from "lucide-react";
import { toast } from "sonner";
import { automationApi } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export default function AutomationPage() {
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [enabled, setEnabled] = useState(false);
  const [minMatch, setMinMatch] = useState("85");
  const [minVerify, setMinVerify] = useState("80");
  const [dailyLimit, setDailyLimit] = useState("5");
  const [allowedTitles, setAllowedTitles] = useState("");
  const [allowedLocations, setAllowedLocations] = useState("");
  const [excludedCompanies, setExcludedCompanies] = useState("");

  useEffect(() => {
    automationApi
      .getRules()
      .then((r) => {
        setEnabled(Boolean(r.enabled));
        setMinMatch(String(r.min_match_score ?? 85));
        setMinVerify(String(r.min_verification_score ?? 80));
        setDailyLimit(String(r.daily_application_limit ?? 5));
        setAllowedTitles((r.allowed_titles || []).join(", "));
        setAllowedLocations((r.allowed_locations || []).join(", "));
        setExcludedCompanies((r.excluded_companies || []).join(", "));
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await automationApi.updateRules({
        enabled,
        min_match_score: parseFloat(minMatch),
        min_verification_score: parseInt(minVerify, 10),
        daily_application_limit: parseInt(dailyLimit, 10),
        allowed_titles: allowedTitles.split(",").map((s) => s.trim()).filter(Boolean),
        allowed_locations: allowedLocations.split(",").map((s) => s.trim()).filter(Boolean),
        excluded_companies: excludedCompanies.split(",").map((s) => s.trim()).filter(Boolean),
      });
      toast.success("Automation rules saved");
    } catch (err: any) {
      toast.error(err.message || "Failed to save rules");
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <div className="text-muted-foreground">Loading automation rules...</div>;

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Automation Rules</h1>
        <p className="text-muted-foreground">
          Configure strict thresholds and safeguards for authorized automatic applications.
        </p>
      </div>

      <Card className="border-amber-500/40 bg-amber-500/5">
        <CardContent className="pt-6 flex items-start gap-3 text-sm">
          <ShieldAlert className="h-5 w-5 text-amber-500 shrink-0 mt-0.5" />
          <div>
            Automatic applications only run on explicitly permitted sources, never bypass CAPTCHAs, and pause whenever
            uncertain questions or legal declarations appear.
          </div>
        </CardContent>
      </Card>

      <form onSubmit={handleSave} className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle>Eligibility & Limits</CardTitle>
            <CardDescription>Minimum scores and daily cap</CardDescription>
          </CardHeader>
          <CardContent className="grid gap-4 md:grid-cols-2">
            <div className="flex items-center gap-3 md:col-span-2">
              <input
                id="enabled"
                type="checkbox"
                checked={enabled}
                onChange={(e) => setEnabled(e.target.checked)}
                className="h-4 w-4"
              />
              <Label htmlFor="enabled">Enable Automatic Application Workflow</Label>
            </div>
            <div className="space-y-2">
              <Label htmlFor="minMatch">Minimum Match Score (0-100)</Label>
              <Input id="minMatch" type="number" value={minMatch} onChange={(e) => setMinMatch(e.target.value)} />
            </div>
            <div className="space-y-2">
              <Label htmlFor="minVerify">Minimum Verification Score (0-100)</Label>
              <Input id="minVerify" type="number" value={minVerify} onChange={(e) => setMinVerify(e.target.value)} />
            </div>
            <div className="space-y-2">
              <Label htmlFor="dailyLimit">Daily Application Limit</Label>
              <Input id="dailyLimit" type="number" value={dailyLimit} onChange={(e) => setDailyLimit(e.target.value)} />
            </div>
            <div className="space-y-2">
              <Label htmlFor="titles">Allowed Job Titles (comma-separated)</Label>
              <Input id="titles" value={allowedTitles} onChange={(e) => setAllowedTitles(e.target.value)} placeholder="Data Engineer, Senior Data Engineer" />
            </div>
            <div className="space-y-2">
              <Label htmlFor="locs">Allowed Locations (comma-separated)</Label>
              <Input id="locs" value={allowedLocations} onChange={(e) => setAllowedLocations(e.target.value)} placeholder="Bengaluru, Hyderabad, Remote" />
            </div>
            <div className="space-y-2">
              <Label htmlFor="excl">Excluded Companies (comma-separated)</Label>
              <Input id="excl" value={excludedCompanies} onChange={(e) => setExcludedCompanies(e.target.value)} />
            </div>
          </CardContent>
        </Card>

        <Button type="submit" disabled={saving}>
          {saving ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Save className="mr-2 h-4 w-4" />}
          Save Rules
        </Button>
      </form>
    </div>
  );
}
