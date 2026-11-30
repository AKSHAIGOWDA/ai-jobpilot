"use client";

import { useEffect, useState } from "react";
import { Calendar } from "lucide-react";
import { interviewsApi } from "@/lib/api";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export default function InterviewsPage() {
  const [interviews, setInterviews] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    interviewsApi
      .list()
      .then(setInterviews)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Interview Preparation</h1>
        <p className="text-muted-foreground">Upcoming interviews, schedules, and preparation notes.</p>
      </div>
      {loading ? (
        <div className="text-muted-foreground">Loading interviews...</div>
      ) : interviews.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center text-muted-foreground">
            <Calendar className="h-8 w-8 mx-auto mb-2 opacity-50" />
            No interviews scheduled yet.
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4">
          {interviews.map((i) => (
            <Card key={i.id}>
              <CardHeader>
                <CardTitle className="text-base">{i.interview_type}</CardTitle>
                <CardDescription>
                  {i.scheduled_at ? new Date(i.scheduled_at).toLocaleString() : "TBD"} • Status: {i.status}
                </CardDescription>
              </CardHeader>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
