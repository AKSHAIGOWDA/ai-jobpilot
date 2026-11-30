"use client";

import { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, ExternalLink, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { matchesApi } from "@/lib/api";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

interface MatchEntry {
  match: {
    id: string;
    job_id: string;
    score: number;
    matching_skills?: string[];
    missing_skills?: string[];
    recommendation: string;
    explanation?: {
      dimension_scores?: Record<string, number>;
      reasons_for_recommendation?: string[];
      potential_concerns?: string[];
    };
  };
  job: {
    id: string;
    company_name: string;
    job_title: string;
    location?: string;
    work_mode?: string;
    original_url?: string;
  };
}

export default function MatchesPage() {
  const [items, setItems] = useState<MatchEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [minScore, setMinScore] = useState(0);

  const load = (scoreFilter: number) => {
    setLoading(true);
    matchesApi
      .list(scoreFilter)
      .then(setItems)
      .catch(() => toast.error("Failed to load matches"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load(minScore);
  }, [minScore]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">My Matches</h1>
          <p className="text-muted-foreground">
            Explainable job matches scored against your master candidate profile.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-sm text-muted-foreground">Min Score:</span>
          <Input
            type="number"
            min={0}
            max={100}
            value={minScore}
            onChange={(e) => setMinScore(Number(e.target.value) || 0)}
            className="w-24"
          />
        </div>
      </div>

      {loading ? (
        <div className="text-muted-foreground">Loading matches...</div>
      ) : items.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center text-muted-foreground">
            <Sparkles className="h-8 w-8 mx-auto mb-2 opacity-50" />
            No matches found. Go to <a href="/jobs" className="text-primary underline">Discover Jobs</a> and click
            &quot;Match Score&quot; on any job.
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4">
          {items.map(({ match, job }) => (
            <Card key={match.id}>
              <CardHeader>
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <CardTitle className="text-lg">{job.job_title}</CardTitle>
                    <CardDescription>
                      {job.company_name} • {job.location || "Location unspecified"}
                      {job.work_mode ? ` • ${job.work_mode}` : ""}
                    </CardDescription>
                  </div>
                  <div className="text-right shrink-0">
                    <div className="text-2xl font-bold text-primary">{match.score}%</div>
                    <div className="text-xs font-medium text-muted-foreground">
                      {match.recommendation.replace("_", " ")}
                    </div>
                  </div>
                </div>
              </CardHeader>
              <CardContent className="space-y-3 text-sm">
                {match.matching_skills && match.matching_skills.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1.5">
                    <CheckCircle2 className="h-4 w-4 text-green-600 mr-1" />
                    {match.matching_skills.map((s) => (
                      <span key={s} className="rounded-md bg-green-500/10 text-green-700 dark:text-green-400 px-2 py-0.5 text-xs">
                        {s}
                      </span>
                    ))}
                  </div>
                )}
                {match.missing_skills && match.missing_skills.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1.5">
                    <AlertTriangle className="h-4 w-4 text-amber-500 mr-1" />
                    <span className="text-xs text-muted-foreground mr-1">Skill gaps:</span>
                    {match.missing_skills.map((s) => (
                      <span key={s} className="rounded-md bg-amber-500/10 text-amber-700 dark:text-amber-400 px-2 py-0.5 text-xs">
                        {s}
                      </span>
                    ))}
                  </div>
                )}
                {job.original_url && (
                  <a
                    href={job.original_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-xs text-primary hover:underline"
                  >
                    View Original Posting <ExternalLink className="h-3 w-3" />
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
