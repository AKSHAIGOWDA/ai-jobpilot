"use client";

import { useEffect, useState } from "react";
import { Kanban, List, Play } from "lucide-react";
import { toast } from "sonner";
import { applicationsApi } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

interface ApplicationItem {
  id: string;
  job_id: string;
  status: string;
  applied_at?: string;
  submission_confirmed: boolean;
  next_action?: string;
  notes?: string;
  updated_at: string;
}

const KANBAN_COLUMNS = [
  { key: "SHORTLISTED", label: "Shortlisted" },
  { key: "READY_TO_APPLY", label: "Ready to Apply" },
  { key: "APPLIED", label: "Applied" },
  { key: "RECRUITER_SCREENING", label: "Screening" },
  { key: "INTERVIEW_SCHEDULED", label: "Interview" },
  { key: "OFFER_RECEIVED", label: "Offer" },
];

export default function ApplicationsPage() {
  const [apps, setApps] = useState<ApplicationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [view, setView] = useState<"kanban" | "table">("kanban");

  const load = () => {
    setLoading(true);
    applicationsApi
      .list()
      .then((d) => setApps(d.items || []))
      .catch(() => {})
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const handleStatusChange = async (id: string, newStatus: string) => {
    try {
      await applicationsApi.updateStatus(id, newStatus);
      toast.success(`Status updated to ${newStatus}`);
      load();
    } catch (err: any) {
      toast.error(err.message || "Update failed");
    }
  };

  const handlePrepare = async (id: string) => {
    try {
      const res = await applicationsApi.apply(id);
      toast.info(res.message || `Status: ${res.status}`);
      load();
    } catch (err: any) {
      toast.error(err.message || "Preparation failed");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Applications</h1>
          <p className="text-muted-foreground">Track your applications across every recruitment stage.</p>
        </div>
        <div className="flex gap-2">
          <Button variant={view === "kanban" ? "default" : "outline"} size="sm" onClick={() => setView("kanban")}>
            <Kanban className="mr-1 h-4 w-4" /> Kanban
          </Button>
          <Button variant={view === "table" ? "default" : "outline"} size="sm" onClick={() => setView("table")}>
            <List className="mr-1 h-4 w-4" /> Table
          </Button>
        </div>
      </div>

      {loading ? (
        <div className="text-muted-foreground">Loading applications...</div>
      ) : view === "kanban" ? (
        <div className="grid gap-4 md:grid-cols-3 lg:grid-cols-6 overflow-x-auto">
          {KANBAN_COLUMNS.map((col) => {
            const items = apps.filter((a) => a.status === col.key);
            return (
              <Card key={col.key} className="min-w-[210px]">
                <CardHeader className="pb-3">
                  <CardTitle className="text-sm font-semibold flex items-center justify-between">
                    {col.label}
                    <span className="rounded-full bg-secondary px-2 py-0.5 text-xs">{items.length}</span>
                  </CardTitle>
                </CardHeader>
                <CardContent className="space-y-2">
                  {items.length === 0 ? (
                    <p className="text-xs text-muted-foreground">No items</p>
                  ) : (
                    items.map((item) => (
                      <div key={item.id} className="rounded-md border p-3 text-xs space-y-2 bg-background">
                        <a href={`/applications/${item.id}`} className="font-medium truncate block text-primary hover:underline">
                          Job #{item.job_id.slice(0, 8)}
                        </a>
                        {item.next_action && (
                          <div className="text-muted-foreground line-clamp-2">{item.next_action}</div>
                        )}
                        <div className="flex items-center gap-1 pt-1">
                          <select
                            value={item.status}
                            onChange={(e) => handleStatusChange(item.id, e.target.value)}
                            className="h-7 w-full rounded border bg-background px-1 text-xs"
                          >
                            {KANBAN_COLUMNS.map((c) => (
                              <option key={c.key} value={c.key}>
                                {c.label}
                              </option>
                            ))}
                          </select>
                          <Button variant="outline" size="sm" className="h-7 px-2" onClick={() => handlePrepare(item.id)}>
                            <Play className="h-3 w-3" />
                          </Button>
                        </div>
                      </div>
                    ))
                  )}
                </CardContent>
              </Card>
            );
          })}
        </div>
      ) : (
        <Card>
          <CardContent className="p-0">
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="border-b bg-muted/50">
                  <tr>
                    <th className="p-3 text-left font-medium">Job ID</th>
                    <th className="p-3 text-left font-medium">Status</th>
                    <th className="p-3 text-left font-medium">Next Action</th>
                    <th className="p-3 text-left font-medium">Confirmed</th>
                    <th className="p-3 text-right font-medium">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {apps.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="p-6 text-center text-muted-foreground">
                        No applications tracked yet.
                      </td>
                    </tr>
                  ) : (
                    apps.map((item) => (
                      <tr key={item.id} className="border-b last:border-0">
                        <td className="p-3 font-mono text-xs">{item.job_id.slice(0, 8)}</td>
                        <td className="p-3">{item.status}</td>
                        <td className="p-3 text-muted-foreground max-w-md truncate">{item.next_action || "—"}</td>
                        <td className="p-3">{item.submission_confirmed ? "Yes" : "No"}</td>
                        <td className="p-3 text-right">
                          <Button variant="outline" size="sm" onClick={() => handlePrepare(item.id)}>
                            Prepare
                          </Button>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
