"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  ArrowLeft,
  ExternalLink,
  FileText,
  Loader2,
  Play,
  Save,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { toast } from "sonner";
import { applicationsApi, documentsApi, jobsApi } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";

export default function ApplicationDetailPage() {
  const params = useParams();
  const appId = params.id as string;

  const [app, setApp] = useState<any>(null);
  const [job, setJob] = useState<any>(null);
  const [verification, setVerification] = useState<any>(null);
  const [docs, setDocs] = useState<any[]>([]);
  const [coverLetterPreview, setCoverLetterPreview] = useState<string>("");
  const [notes, setNotes] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const a = await applicationsApi.get(appId);
      setApp(a);
      setNotes(a.notes || "");
      const [j, d] = await Promise.all([
        jobsApi.get(a.job_id).catch(() => null),
        applicationsApi.documents(appId).catch(() => []),
      ]);
      setJob(j);
      setDocs(d);
      if (j) {
        jobsApi.getVerification(j.id).then(setVerification).catch(() => {});
      }
    } catch {
      toast.error("Failed to load application");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (appId) load();
  }, [appId]);

  const handleSaveNotes = async () => {
    setBusy(true);
    try {
      await applicationsApi.addNotes(appId, notes);
      toast.success("Notes saved");
    } catch (err: any) {
      toast.error(err.message || "Failed to save notes");
    } finally {
      setBusy(false);
    }
  };

  const handleGenerateResume = async () => {
    if (!job) return;
    setBusy(true);
    try {
      await documentsApi.generateResume(job.id, appId);
      toast.success("Tailored resume generated");
      load();
    } catch (err: any) {
      toast.error(err.message || "Generation failed");
    } finally {
      setBusy(false);
    }
  };

  const handleGenerateCoverLetter = async () => {
    if (!job) return;
    setBusy(true);
    try {
      const res = await documentsApi.generateCoverLetter(job.id, appId);
      setCoverLetterPreview(res.cover_letter || "");
      toast.success("Cover letter generated");
      load();
    } catch (err: any) {
      toast.error(err.message || "Generation failed");
    } finally {
      setBusy(false);
    }
  };

  const handlePrepareApply = async () => {
    setBusy(true);
    try {
      const res = await applicationsApi.apply(appId);
      toast.info(res.message || `Status: ${res.status}`);
      load();
    } catch (err: any) {
      toast.error(err.message || "Preparation failed");
    } finally {
      setBusy(false);
    }
  };

  if (loading) return <div className="text-muted-foreground">Loading application...</div>;
  if (!app) return <div className="text-destructive">Application not found.</div>;

  return (
    <div className="space-y-6 max-w-4xl">
      <div className="flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Link href="/applications">
            <Button variant="ghost" size="icon">
              <ArrowLeft className="h-4 w-4" />
            </Button>
          </Link>
          <div>
            <h1 className="text-2xl font-bold tracking-tight">
              {job ? `${job.job_title} — ${job.company_name}` : `Application #${app.id.slice(0, 8)}`}
            </h1>
            <p className="text-sm text-muted-foreground">
              Status: <span className="font-semibold text-foreground">{app.status}</span>
              {app.applied_at ? ` • Applied ${new Date(app.applied_at).toLocaleDateString()}` : ""}
            </p>
          </div>
        </div>
        <Button onClick={handlePrepareApply} disabled={busy}>
          {busy ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Play className="mr-2 h-4 w-4" />}
          Prepare / Apply
        </Button>
      </div>

      {app.next_action && (
        <Card className="border-primary/30 bg-primary/5">
          <CardContent className="pt-6 text-sm">
            <span className="font-semibold">Next Action:</span> {app.next_action}
          </CardContent>
        </Card>
      )}

      {/* Job Details */}
      {job && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Job Overview</CardTitle>
            <CardDescription>
              {job.location || "Location unspecified"} {job.work_mode ? `• ${job.work_mode}` : ""}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            {(job.application_url || job.original_url) && (
              <a
                href={job.application_url || job.original_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 text-primary hover:underline"
              >
                Open Official Application URL <ExternalLink className="h-3 w-3" />
              </a>
            )}
            {job.description && (
              <div className="text-muted-foreground whitespace-pre-line max-h-48 overflow-y-auto border-t pt-3">
                {job.description}
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Verification Report */}
      {verification && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-primary" /> Verification Report ({verification.score}/100 — {verification.status})
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs space-y-2">
            {verification.warning_flags?.length > 0 && (
              <div className="text-amber-600">
                Warnings: {verification.warning_flags.map((w: any) => w.detail).join("; ")}
              </div>
            )}
            {verification.missing_evidence?.length > 0 && (
              <div className="text-muted-foreground">
                Missing evidence: {verification.missing_evidence.join(", ")}
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Documents */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between space-y-0">
          <div>
            <CardTitle className="text-base flex items-center gap-2">
              <FileText className="h-4 w-4 text-primary" /> Tailored Documents
            </CardTitle>
            <CardDescription>Factual resume versions and cover letters for this application</CardDescription>
          </div>
          <div className="flex gap-2">
            <Button variant="outline" size="sm" onClick={handleGenerateResume} disabled={busy}>
              <Sparkles className="mr-1 h-4 w-4" /> Tailor Resume
            </Button>
            <Button variant="outline" size="sm" onClick={handleGenerateCoverLetter} disabled={busy}>
              <FileText className="mr-1 h-4 w-4" /> Cover Letter
            </Button>
          </div>
        </CardHeader>
        <CardContent className="space-y-3 text-sm">
          {docs.length === 0 ? (
            <p className="text-muted-foreground text-xs">No tailored documents generated yet.</p>
          ) : (
            docs.map((d) => (
              <div key={d.id} className="flex items-center justify-between border-b pb-2 last:border-0 text-xs">
                <span className="font-medium">{d.document_type} (v{d.version})</span>
                <span className="text-muted-foreground">{new Date(d.created_at).toLocaleString()}</span>
              </div>
            ))
          )}
          {coverLetterPreview && (
            <pre className="whitespace-pre-wrap rounded-md border bg-muted/40 p-3 text-xs">{coverLetterPreview}</pre>
          )}
        </CardContent>
      </Card>

      {/* Notes */}
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Notes</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <Label htmlFor="notes" className="sr-only">Notes</Label>
          <textarea
            id="notes"
            rows={4}
            className="flex w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Recruiter contact, interview notes, follow-up reminders..."
          />
          <Button size="sm" onClick={handleSaveNotes} disabled={busy}>
            <Save className="mr-1 h-4 w-4" /> Save Notes
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
