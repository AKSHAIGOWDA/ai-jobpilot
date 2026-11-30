"use client";

import { useEffect, useState } from "react";
import { FileText, Loader2, Sparkles, Star, Trash2, Upload } from "lucide-react";
import { toast } from "sonner";
import { profileApi } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

interface ResumeItem {
  id: string;
  filename: string;
  file_type: string;
  is_master: boolean;
  parse_status: string;
  created_at: string;
}

export default function ResumesPage() {
  const [resumes, setResumes] = useState<ResumeItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);

  const loadResumes = () => {
    profileApi
      .listResumes()
      .then(setResumes)
      .catch(() => {})
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadResumes();
  }, []);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>, isMaster: boolean) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    try {
      await profileApi.uploadResume(file, isMaster);
      toast.success("Resume uploaded");
      loadResumes();
    } catch (err: any) {
      toast.error(err.message || "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  const handleParse = async (id: string) => {
    try {
      await profileApi.parseResume(id);
      toast.success("Resume parsed successfully");
      loadResumes();
    } catch (err: any) {
      toast.error(err.message || "Parse failed");
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await profileApi.deleteResume(id);
      toast.success("Resume deleted");
      loadResumes();
    } catch (err: any) {
      toast.error(err.message || "Delete failed");
    }
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Resume Manager</h1>
          <p className="text-muted-foreground">Upload PDF or DOCX resumes and manage your master resume.</p>
        </div>
        <div className="flex gap-2">
          <label className="cursor-pointer">
            <input type="file" accept=".pdf,.docx,.doc" className="hidden" onChange={(e) => handleUpload(e, true)} disabled={uploading} />
            <Button asChild disabled={uploading}>
              <span>
                {uploading ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Upload className="mr-2 h-4 w-4" />}
                Upload Master Resume
              </span>
            </Button>
          </label>
        </div>
      </div>

      {loading ? (
        <div className="text-muted-foreground">Loading resumes...</div>
      ) : resumes.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center text-muted-foreground">
            No resumes uploaded yet. Upload your master PDF or DOCX resume to get started.
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4">
          {resumes.map((r) => (
            <Card key={r.id}>
              <CardHeader className="flex flex-row items-center justify-between space-y-0">
                <div className="flex items-center gap-3">
                  <FileText className="h-5 w-5 text-primary" />
                  <div>
                    <CardTitle className="text-base flex items-center gap-2">
                      {r.filename}
                      {r.is_master && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-primary/10 px-2 py-0.5 text-xs font-medium text-primary">
                          <Star className="h-3 w-3" /> Master
                        </span>
                      )}
                    </CardTitle>
                    <CardDescription>
                      {r.file_type.toUpperCase()} • Parse status: {r.parse_status}
                    </CardDescription>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <Button variant="outline" size="sm" onClick={() => handleParse(r.id)}>
                    <Sparkles className="mr-1 h-4 w-4" /> Parse
                  </Button>
                  <Button variant="ghost" size="icon" className="text-destructive" onClick={() => handleDelete(r.id)}>
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              </CardHeader>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
