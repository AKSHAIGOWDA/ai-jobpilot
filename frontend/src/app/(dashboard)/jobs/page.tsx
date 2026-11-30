"use client";

import { useEffect, useState } from "react";
import {
  Bookmark,
  CheckCircle2,
  ExternalLink,
  EyeOff,
  Loader2,
  Plus,
  RefreshCw,
  Search,
  Settings2,
  ShieldCheck,
  Sparkles,
  Star,
} from "lucide-react";
import { toast } from "sonner";
import { useRouter } from "next/navigation";
import { applicationsApi, jobsApi } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

interface JobItem {
  id: string;
  company_name: string;
  job_title: string;
  description?: string;
  location?: string;
  work_mode?: string;
  min_experience?: number;
  max_experience?: number;
  min_salary?: number;
  max_salary?: number;
  currency: string;
  original_url?: string;
  application_url?: string;
  posted_at?: string;
  required_skills?: string[];
  sources?: { source_name: string; source_key: string; source_url?: string }[];
  match_score?: number | null;
  match_recommendation?: string | null;
  verification_status?: string | null;
  verification_score?: number | null;
}

export default function JobsPage() {
  const router = useRouter();
  const [jobs, setJobs] = useState<JobItem[]>([]);
  const [runs, setRuns] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [discovering, setDiscovering] = useState(false);
  const [query, setQuery] = useState("");
  const [location, setLocation] = useState("");
  const [workMode, setWorkMode] = useState("");
  const [importUrl, setImportUrl] = useState("");
  const [importing, setImporting] = useState(false);
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [showSources, setShowSources] = useState(false);
  const [sources, setSources] = useState<any[]>([]);
  const [sourceInputs, setSourceInputs] = useState<Record<string, string>>({});

  const loadJobs = async () => {
    setLoading(true);
    try {
      const data =
        query || location || workMode
          ? await jobsApi.search({
              query: query || undefined,
              location: location || undefined,
              work_mode: workMode || undefined,
            })
          : await jobsApi.list();
      setJobs(data.items || []);
    } catch {
      toast.error("Failed to load jobs");
    } finally {
      setLoading(false);
    }
  };

  const loadRuns = async () => {
    try {
      const r = await jobsApi.discoveryRuns();
      setRuns(r || []);
    } catch {
      // ignore if unauthenticated
    }
  };

  const loadSources = async () => {
    try {
      const s = await jobsApi.sources();
      setSources(s || []);
      const inputs: Record<string, string> = {};
      for (const item of s || []) {
        const cfg = item.configuration || {};
        if (item.source_name === "rss_feed") {
          inputs[item.source_name] = (cfg.feed_urls || []).join(", ");
        } else {
          inputs[item.source_name] = (cfg.company_slugs || []).join(", ");
        }
      }
      setSourceInputs(inputs);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadJobs();
    loadRuns();
    loadSources();
  }, []);

  const handleDiscover = async () => {
    setDiscovering(true);
    try {
      const res = await jobsApi.discover({
        query: query || undefined,
        location: location || undefined,
        work_mode: workMode || undefined,
      });
      toast.success(
        `Discovery complete: ${res.new_jobs} new, ${res.duplicates} duplicates`
      );
      loadJobs();
      loadRuns();
    } catch (err: any) {
      toast.error(err.message || "Discovery failed");
    } finally {
      setDiscovering(false);
    }
  };

  const handleResumeDiscover = async () => {
    setDiscovering(true);
    try {
      const res = await jobsApi.discoverFromResume();
      const queries = res.search_plan?.queries?.join(", ") || "";
      toast.success(
        `Resume search (${queries}): ${res.new_jobs} new, ${res.duplicates} duplicates`
      );
      loadJobs();
      loadRuns();
    } catch (err: any) {
      toast.error(err.message || "Resume discovery failed");
    } finally {
      setDiscovering(false);
    }
  };

  const handleImport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!importUrl) return;
    setImporting(true);
    try {
      await jobsApi.importUrl(importUrl);
      toast.success("Job imported");
      setImportUrl("");
      loadJobs();
    } catch (err: any) {
      toast.error(err.message || "Failed to import URL");
    } finally {
      setImporting(false);
    }
  };

  const handleVerify = async (id: string) => {
    try {
      const res = await jobsApi.verify(id);
      toast.success(`Verification: ${res.status} (Score: ${res.score}/100)`);
    } catch (err: any) {
      toast.error(err.message || "Verification failed");
    }
  };

  const handleMatch = async (id: string) => {
    try {
      const res = await jobsApi.match(id);
      toast.success(`Match Score: ${res.score}% (${res.recommendation})`);
    } catch (err: any) {
      toast.error(err.message || "Matching failed");
    }
  };

  const handleSave = async (id: string) => {
    try {
      await jobsApi.save(id);
      toast.success("Job saved");
    } catch (err: any) {
      toast.error(err.message || "Failed to save job");
    }
  };

  const handleShortlist = async (id: string) => {
    try {
      await jobsApi.shortlist(id);
      toast.success("Job added to shortlist");
    } catch (err: any) {
      toast.error(err.message || "Failed to shortlist job");
    }
  };

  const handleIgnore = async (id: string) => {
    try {
      await jobsApi.ignore(id);
      toast.success("Job ignored");
      setJobs((prev) => prev.filter((j) => j.id !== id));
    } catch (err: any) {
      toast.error(err.message || "Failed to ignore job");
    }
  };

  const handleTrackApply = async (id: string) => {
    try {
      const app = await applicationsApi.create(id);
      toast.success("Added to Applications");
      router.push(`/applications/${app.id}`);
    } catch (err: any) {
      toast.error(err.message || "Failed to create application");
    }
  };

  const handleSaveSource = async (sourceName: string, enabled: boolean) => {
    const raw = sourceInputs[sourceName] || "";
    const items = raw.split(",").map((s) => s.trim()).filter(Boolean);
    const configuration = sourceName === "rss_feed" ? { feed_urls: items } : { company_slugs: items };
    try {
      await jobsApi.updateSourceConfig(sourceName, { enabled, configuration });
      toast.success(`Updated ${sourceName}`);
      loadSources();
    } catch (err: any) {
      toast.error(err.message || "Only Super Admin can update source config");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Discover Jobs</h1>
          <p className="text-muted-foreground">
            Search discovered opportunities, run source adapters, or import a job posting URL.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" onClick={() => setShowSources(!showSources)}>
            <Settings2 className="mr-2 h-4 w-4" />
            Configure Sources
          </Button>
          <Button variant="outline" onClick={handleResumeDiscover} disabled={discovering}>
            <Sparkles className="mr-2 h-4 w-4" />
            Search From Resume
          </Button>
          <Button onClick={handleDiscover} disabled={discovering}>
            {discovering ? (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            ) : (
              <RefreshCw className="mr-2 h-4 w-4" />
            )}
            Run Discovery
          </Button>
        </div>
      </div>

      {showSources && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Source Adapters &amp; Capabilities</CardTitle>
            <CardDescription>
              Add Greenhouse, Lever, or Ashby company slugs (comma-separated, e.g. <code>stripe, vercel</code>) or RSS feed URLs.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            {sources.map((src) => (
              <div key={src.source_name} className="flex flex-col md:flex-row md:items-center gap-2 border-b pb-3 last:border-0">
                <div className="w-44 shrink-0">
                  <div className="font-medium capitalize">{src.source_name.replace("_", " ")}</div>
                  <div className="text-xs text-muted-foreground">
                    {src.manual_only ? "Manual / Search Link Only" : src.can_search ? "Searchable API" : "Manual Import"}
                  </div>
                </div>
                {src.can_search ? (
                  <>
                    <Input
                      placeholder={src.source_name === "rss_feed" ? "https://example.com/jobs.rss, ..." : "company-slug-1, company-slug-2"}
                      value={sourceInputs[src.source_name] || ""}
                      onChange={(e) => setSourceInputs({ ...sourceInputs, [src.source_name]: e.target.value })}
                      className="flex-1"
                    />
                    <Button size="sm" variant="outline" onClick={() => handleSaveSource(src.source_name, true)}>
                      Save &amp; Enable
                    </Button>
                  </>
                ) : (
                  <div className="text-xs text-muted-foreground flex-1">
                    {src.restriction_note || "Use Import Job URL above for individual postings."}
                  </div>
                )}
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {/* Search & Import */}
      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-base">Search & Filter</CardTitle>
          </CardHeader>
          <CardContent>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                loadJobs();
              }}
              className="flex flex-wrap gap-2"
            >
              <Input
                placeholder="Title, skill, or company..."
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                className="flex-1 min-w-[160px]"
              />
              <Input
                placeholder="Location..."
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                className="w-[140px]"
              />
              <select
                value={workMode}
                onChange={(e) => setWorkMode(e.target.value)}
                className="h-10 rounded-md border border-input bg-background px-3 text-sm"
              >
                <option value="">All Modes</option>
                <option value="remote">Remote</option>
                <option value="hybrid">Hybrid</option>
                <option value="onsite">Onsite</option>
              </select>
              <Button type="submit">
                <Search className="h-4 w-4" />
              </Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-base">Import Job URL</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleImport} className="flex gap-2">
              <Input
                type="url"
                placeholder="https://boards.greenhouse.io/..."
                value={importUrl}
                onChange={(e) => setImportUrl(e.target.value)}
                required
              />
              <Button type="submit" disabled={importing}>
                {importing ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>

      {/* Job List */}
      {loading ? (
        <div className="text-muted-foreground">Loading jobs...</div>
      ) : jobs.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center text-muted-foreground">
            No jobs found. Import a job URL above or click &quot;Run Discovery&quot;.
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4">
          {jobs.map((job) => (
            <Card key={job.id}>
              <CardHeader>
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <CardTitle
                      className="text-lg cursor-pointer hover:text-primary"
                      onClick={() => setExpandedId(expandedId === job.id ? null : job.id)}
                    >
                      {job.job_title}
                    </CardTitle>
                    <CardDescription>
                      {job.company_name} • {job.location || "Location unspecified"}
                      {job.work_mode ? ` • ${job.work_mode}` : ""}
                      {job.posted_at ? ` • Posted ${new Date(job.posted_at).toLocaleDateString()}` : ""}
                      {job.min_salary || job.max_salary
                        ? ` • ${job.currency} ${job.min_salary || ""}–${job.max_salary || ""}`
                        : ""}
                    </CardDescription>
                  </div>
                  <div className="flex flex-col items-end gap-1 shrink-0">
                    <div className="flex items-center gap-1.5">
                      {job.match_score != null && (
                        <span className="rounded-full bg-primary/10 text-primary px-2.5 py-0.5 font-mono text-xs font-semibold">
                          {job.match_score}% Match
                        </span>
                      )}
                      {job.verification_status && (
                        <span className="rounded-full bg-secondary px-2.5 py-0.5 font-mono text-xs">
                          {job.verification_status}
                        </span>
                      )}
                    </div>
                    {(job.application_url || job.original_url) && (
                      <a
                        href={job.application_url || job.original_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-xs text-primary flex items-center gap-1 hover:underline"
                      >
                        Apply URL <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                  </div>
                </div>
              </CardHeader>
              <CardContent className="pt-0 space-y-3">
                {job.sources && job.sources.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1.5 text-xs">
                    <span className="text-muted-foreground font-mono">Sources:</span>
                    {job.sources.map((src, idx) => (
                      <a
                        key={`${src.source_key}-${idx}`}
                        href={src.source_url || job.original_url || "#"}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="rounded-full border px-2 py-0.5 font-mono text-[11px] hover:border-primary hover:text-primary"
                      >
                        {src.source_name}
                      </a>
                    ))}
                  </div>
                )}
                {job.required_skills && job.required_skills.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {job.required_skills.slice(0, 8).map((skill) => (
                      <span key={skill} className="rounded-md bg-secondary px-2 py-0.5 text-xs font-medium">
                        {skill}
                      </span>
                    ))}
                  </div>
                )}
                {expandedId === job.id && job.description && (
                  <div className="text-sm text-muted-foreground whitespace-pre-line border-t pt-3 max-h-64 overflow-y-auto">
                    {job.description}
                  </div>
                )}
              </CardContent>
              <CardFooter className="flex flex-wrap gap-2">
                <Button size="sm" onClick={() => handleTrackApply(job.id)}>
                  <CheckCircle2 className="mr-1 h-4 w-4" /> Track / Apply
                </Button>
                <Button variant="outline" size="sm" onClick={() => handleVerify(job.id)}>
                  <ShieldCheck className="mr-1 h-4 w-4" /> Verify
                </Button>
                <Button variant="outline" size="sm" onClick={() => handleMatch(job.id)}>
                  <Sparkles className="mr-1 h-4 w-4" /> Match Score
                </Button>
                <Button variant="ghost" size="sm" onClick={() => handleShortlist(job.id)}>
                  <Star className="mr-1 h-4 w-4" /> Shortlist
                </Button>
                <Button variant="ghost" size="sm" onClick={() => handleSave(job.id)}>
                  <Bookmark className="mr-1 h-4 w-4" /> Save
                </Button>
                <Button variant="ghost" size="sm" onClick={() => handleIgnore(job.id)}>
                  <EyeOff className="mr-1 h-4 w-4" /> Ignore
                </Button>
              </CardFooter>
            </Card>
          ))}
        </div>
      )}

      {/* Recent Discovery Runs */}
      {runs.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Recent Discovery Runs</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {runs.slice(0, 5).map((r) => (
              <div key={r.id} className="flex items-center justify-between border-b pb-2 last:border-0">
                <div>
                  <span className="font-medium">{r.status}</span>
                  {r.metadata?.sources_checked?.length > 0 && (
                    <span className="text-muted-foreground ml-2">
                      Sources: {r.metadata.sources_checked.join(", ")}
                    </span>
                  )}
                </div>
                <div className="text-muted-foreground">
                  +{r.metadata?.new_jobs ?? 0} new / {r.metadata?.duplicates ?? 0} dupes
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
