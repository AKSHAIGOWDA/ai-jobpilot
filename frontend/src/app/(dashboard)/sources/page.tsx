"use client";

import { useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, ExternalLink, Globe, Loader2, Plus, Save, Search } from "lucide-react";
import { toast } from "sonner";
import { jobsApi } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

const CATEGORIES = [
  { key: "all", label: "All Sources" },
  { key: "indian_portal", label: "Indian Portals" },
  { key: "international_remote", label: "International & Remote" },
  { key: "ats", label: "ATS" },
  { key: "career_page", label: "Career Pages" },
  { key: "feed", label: "RSS & Manual" },
];

export default function SourcesPage() {
  const [sources, setSources] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [category, setCategory] = useState("all");
  const [searchQuery, setSearchQuery] = useState("Data Engineer");
  const [searchLocation, setSearchLocation] = useState("Bengaluru");
  const [configInputs, setConfigInputs] = useState<Record<string, string>>({});

  // Custom source form
  const [showAdd, setShowAdd] = useState(false);
  const [newName, setNewName] = useState("");
  const [newUrl, setNewUrl] = useState("");
  const [newType, setNewType] = useState("career_page");

  const load = async () => {
    setLoading(true);
    try {
      const data = await jobsApi.sources(searchQuery, searchLocation);
      setSources(data || []);
      const inputs: Record<string, string> = {};
      for (const s of data || []) {
        const cfg = s.configuration || {};
        if (s.source_name === "rss_feed") inputs[s.source_name] = (cfg.feed_urls || []).join(", ");
        else if (s.source_name === "career_page") inputs[s.source_name] = (cfg.urls || []).join(", ");
        else inputs[s.source_name] = (cfg.company_slugs || []).join(", ");
      }
      setConfigInputs(inputs);
    } catch {
      toast.error("Failed to load job sources");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const toggleSource = async (s: any) => {
    try {
      await jobsApi.updateSourceConfig(s.source_name, { enabled: !s.enabled });
      toast.success(`${s.display_name} ${!s.enabled ? "enabled" : "disabled"}`);
      load();
    } catch (err: any) {
      toast.error(err.message || "Admin access required");
    }
  };

  const saveConfig = async (s: any) => {
    const raw = configInputs[s.source_name] || "";
    const items = raw.split(",").map((x) => x.trim()).filter(Boolean);
    const configuration =
      s.source_name === "rss_feed"
        ? { feed_urls: items }
        : s.source_name === "career_page"
        ? { urls: items }
        : { company_slugs: items };
    try {
      await jobsApi.updateSourceConfig(s.source_name, { configuration });
      toast.success(`Saved config for ${s.display_name}`);
      load();
    } catch (err: any) {
      toast.error(err.message || "Admin access required");
    }
  };

  const handleAddCustom = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await jobsApi.addCustomSource({
        name: newName,
        display_name: newName,
        category: newType,
        source_type: newType,
        base_url: newUrl,
        access_method: newType === "feed" ? "rss_feed" : "public_html",
        configuration: newType === "feed" ? { feed_urls: [newUrl] } : { urls: [newUrl] },
      });
      toast.success("Custom source added");
      setNewName("");
      setNewUrl("");
      setShowAdd(false);
      load();
    } catch (err: any) {
      toast.error(err.message || "Failed to add source");
    }
  };

  const filtered = sources.filter((s) => {
    if (category === "all") return true;
    if (category === "feed") return s.category === "feed" || s.category === "manual";
    return s.category === category;
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Job Sources</h1>
          <p className="text-muted-foreground">
            Manage Indian portals, international boards, ATS integrations, and manual search links.
          </p>
        </div>
        <Button variant="outline" onClick={() => setShowAdd(!showAdd)}>
          <Plus className="mr-2 h-4 w-4" /> Add Custom Source
        </Button>
      </div>

      {showAdd && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Add Custom Source (Admin)</CardTitle>
            <CardDescription>Add a company career page or RSS feed without code changes.</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleAddCustom} className="grid gap-3 md:grid-cols-4">
              <Input placeholder="Source name (e.g. Razorpay Careers)" value={newName} onChange={(e) => setNewName(e.target.value)} required />
              <Input type="url" placeholder="https://..." value={newUrl} onChange={(e) => setNewUrl(e.target.value)} required />
              <select value={newType} onChange={(e) => setNewType(e.target.value)} className="h-10 rounded-md border bg-background px-3 text-sm">
                <option value="career_page">Company Career Page</option>
                <option value="feed">RSS / Atom Feed</option>
              </select>
              <Button type="submit">Add Source</Button>
            </form>
          </CardContent>
        </Card>
      )}

      {/* Search Link Preview Bar + Category Tabs */}
      <div className="flex flex-col md:flex-row gap-3 items-start md:items-center justify-between">
        <div className="flex flex-wrap gap-1.5">
          {CATEGORIES.map((c) => (
            <Button
              key={c.key}
              variant={category === c.key ? "default" : "outline"}
              size="sm"
              onClick={() => setCategory(c.key)}
            >
              {c.label}
            </Button>
          ))}
        </div>
        <div className="flex gap-2 w-full md:w-auto">
          <Input placeholder="Query for manual links" value={searchQuery} onChange={(e) => setSearchQuery(e.target.value)} className="w-40" />
          <Input placeholder="Location" value={searchLocation} onChange={(e) => setSearchLocation(e.target.value)} className="w-32" />
          <Button variant="outline" size="icon" onClick={load} title="Update search links">
            <Search className="h-4 w-4" />
          </Button>
        </div>
      </div>

      {loading ? (
        <div className="text-muted-foreground flex items-center gap-2">
          <Loader2 className="h-4 w-4 animate-spin" /> Loading sources...
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {filtered.map((s) => (
            <Card key={s.source_name}>
              <CardHeader className="pb-3">
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-3">
                    <div className="h-9 w-9 rounded-[9px] bg-secondary flex items-center justify-center font-mono text-xs font-bold uppercase">
                      {(s.display_name || s.source_name).slice(0, 2)}
                    </div>
                    <div>
                      <CardTitle className="text-base">{s.display_name || s.source_name}</CardTitle>
                      <CardDescription className="font-mono text-xs">
                        {s.category} • {s.access_method}
                      </CardDescription>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <span
                      className={`rounded-full px-2.5 py-0.5 font-mono text-[11px] font-medium ${
                        s.integration_status === "IMPLEMENTED"
                          ? "bg-primary/10 text-primary"
                          : "bg-secondary text-muted-foreground"
                      }`}
                    >
                      {s.integration_status}
                    </span>
                    <input
                      type="checkbox"
                      checked={Boolean(s.enabled)}
                      onChange={() => toggleSource(s)}
                      className="h-4 w-4 cursor-pointer"
                      title="Enable / Disable"
                    />
                  </div>
                </div>
              </CardHeader>
              <CardContent className="space-y-3 text-xs">
                <div className="flex flex-wrap gap-x-4 gap-y-1 text-muted-foreground">
                  <span>Jobs discovered: <strong className="text-foreground">{s.jobs_discovered_count ?? 0}</strong></span>
                  <span>Automation: <strong className="text-foreground">{s.automation_supported ? "Supported" : "Manual"}</strong></span>
                  <span>Last sync: <strong className="text-foreground">{s.last_synced_at ? new Date(s.last_synced_at).toLocaleString() : "Never"}</strong></span>
                </div>

                {s.restriction_note && (
                  <p className="text-muted-foreground">{s.restriction_note}</p>
                )}

                {["greenhouse", "lever", "ashby", "smartrecruiters", "rss_feed", "career_page"].includes(s.source_name) && (
                  <div className="flex gap-2">
                    <Input
                      className="h-8 text-xs"
                      placeholder={
                        s.source_name === "rss_feed"
                          ? "Feed URLs (comma-separated)"
                          : s.source_name === "career_page"
                          ? "Career page URLs (comma-separated)"
                          : "Company slugs (comma-separated)"
                      }
                      value={configInputs[s.source_name] || ""}
                      onChange={(e) => setConfigInputs({ ...configInputs, [s.source_name]: e.target.value })}
                    />
                    <Button size="sm" variant="outline" onClick={() => saveConfig(s)}>
                      <Save className="h-3 w-3 mr-1" /> Save
                    </Button>
                  </div>
                )}

                {s.recent_errors?.length > 0 && (
                  <div className="text-destructive flex items-start gap-1">
                    <AlertCircle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
                    <span>{s.recent_errors[0].message}</span>
                  </div>
                )}

                {s.search_url && (
                  <a
                    href={s.search_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-primary hover:underline font-medium"
                  >
                    <Globe className="h-3 w-3" /> Open Official Search <ExternalLink className="h-3 w-3" />
                  </a>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
