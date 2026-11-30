"use client";

import { useEffect, useState } from "react";
import { Copy, Loader2, Mail, RefreshCw, Send, UserPlus } from "lucide-react";
import { toast } from "sonner";
import { authApi, emailApi, usersApi } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export default function SettingsPage() {
  const [user, setUser] = useState<any>(null);

  // Super Admin invitations
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviting, setInviting] = useState(false);
  const [latestInviteLink, setLatestInviteLink] = useState<string | null>(null);
  const [invitations, setInvitations] = useState<any[]>([]);

  // Email integration
  const [emailStatus, setEmailStatus] = useState<any>(null);
  const [imapHost, setImapHost] = useState("imap.gmail.com");
  const [imapUser, setImapUser] = useState("");
  const [imapPass, setImapPass] = useState("");
  const [connectingEmail, setConnectingEmail] = useState(false);

  const loadInvitations = () => {
    usersApi.listInvitations().then(setInvitations).catch(() => {});
  };

  useEffect(() => {
    authApi
      .me()
      .then((u) => {
        setUser(u);
        if (u?.role === "SUPER_ADMIN") {
          loadInvitations();
        }
      })
      .catch(() => {});
    emailApi.status().then(setEmailStatus).catch(() => {});
  }, []);

  const handleInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    setInviting(true);
    try {
      const res = await usersApi.createInvitation(inviteEmail);
      const origin = typeof window !== "undefined" ? window.location.origin : "http://localhost:3000";
      const link = `${origin}/register?email=${encodeURIComponent(res.email)}&token=${encodeURIComponent(
        res.invitation_token || ""
      )}`;
      setLatestInviteLink(link);
      setInviteEmail("");
      toast.success(`Invitation created for ${res.email}`);
      loadInvitations();
    } catch (err: any) {
      toast.error(err.message || "Failed to create invitation");
    } finally {
      setInviting(false);
    }
  };

  const handleConnectEmail = async (e: React.FormEvent) => {
    e.preventDefault();
    setConnectingEmail(true);
    try {
      const res = await emailApi.connect({
        provider: "imap",
        host: imapHost,
        username: imapUser,
        password: imapPass,
      });
      setEmailStatus(res);
      setImapPass("");
      toast.success("Email mailbox connected (credentials encrypted)");
    } catch (err: any) {
      toast.error(err.message || "Failed to connect mailbox");
    } finally {
      setConnectingEmail(false);
    }
  };

  const handleSyncEmail = async () => {
    try {
      const res = await emailApi.sync();
      setEmailStatus((prev: any) => ({ ...prev, last_sync_at: res.last_sync_at }));
      toast.success("Email sync triggered");
    } catch (err: any) {
      toast.error(err.message || "Sync failed");
    }
  };

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-3xl font-bold tracking-tight">Settings</h1>
        <p className="text-muted-foreground">Account, email monitoring, and user invitations.</p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Account</CardTitle>
          <CardDescription>Your AI JobPilot identity</CardDescription>
        </CardHeader>
        <CardContent className="text-sm space-y-2">
          <div><span className="text-muted-foreground">Name:</span> {user?.full_name || "—"}</div>
          <div><span className="text-muted-foreground">Email:</span> {user?.email || "—"}</div>
          <div><span className="text-muted-foreground">Role:</span> {user?.role || "—"}</div>
        </CardContent>
      </Card>

      {/* Email Monitoring Integration */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Mail className="h-5 w-5 text-primary" /> Email Monitoring (IMAP)
          </CardTitle>
          <CardDescription>
            Monitor recruitment replies, interview invitations, and confirmations. Credentials are stored encrypted.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {emailStatus?.connected && (
            <div className="flex items-center justify-between rounded-md border p-3 text-sm bg-muted/40">
              <div>
                <div className="font-medium">Connected ({emailStatus.provider})</div>
                <div className="text-xs text-muted-foreground">
                  Last synced: {emailStatus.last_sync_at ? new Date(emailStatus.last_sync_at).toLocaleString() : "Never"}
                </div>
              </div>
              <Button variant="outline" size="sm" onClick={handleSyncEmail}>
                <RefreshCw className="mr-1 h-4 w-4" /> Sync Now
              </Button>
            </div>
          )}

          <form onSubmit={handleConnectEmail} className="grid gap-3 md:grid-cols-3">
            <div className="space-y-1">
              <Label htmlFor="imapHost">IMAP Host</Label>
              <Input id="imapHost" value={imapHost} onChange={(e) => setImapHost(e.target.value)} required />
            </div>
            <div className="space-y-1">
              <Label htmlFor="imapUser">Email / Username</Label>
              <Input id="imapUser" value={imapUser} onChange={(e) => setImapUser(e.target.value)} required />
            </div>
            <div className="space-y-1">
              <Label htmlFor="imapPass">App Password</Label>
              <Input id="imapPass" type="password" value={imapPass} onChange={(e) => setImapPass(e.target.value)} required />
            </div>
            <div className="md:col-span-3">
              <Button type="submit" disabled={connectingEmail}>
                {connectingEmail && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
                {emailStatus?.connected ? "Update Mailbox" : "Connect Mailbox"}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      {/* Super Admin Invitations */}
      {user?.role === "SUPER_ADMIN" && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <UserPlus className="h-5 w-5 text-primary" /> Invite Friends (Admin)
            </CardTitle>
            <CardDescription>Generate personal invitation links for your private group.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <form onSubmit={handleInvite} className="flex gap-2">
              <Input
                type="email"
                placeholder="friend@example.com"
                value={inviteEmail}
                onChange={(e) => setInviteEmail(e.target.value)}
                required
              />
              <Button type="submit" disabled={inviting}>
                {inviting ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Send className="mr-2 h-4 w-4" />}
                Invite
              </Button>
            </form>

            {latestInviteLink && (
              <div className="rounded-md border bg-muted/40 p-3 text-xs space-y-2">
                <div className="font-medium">Share this invitation link:</div>
                <div className="flex items-center gap-2">
                  <code className="flex-1 break-all bg-background p-2 rounded border">{latestInviteLink}</code>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => {
                      navigator.clipboard.writeText(latestInviteLink);
                      toast.success("Copied invite link");
                    }}
                  >
                    <Copy className="h-4 w-4" />
                  </Button>
                </div>
              </div>
            )}

            {invitations.length > 0 && (
              <div className="space-y-2 text-xs pt-2">
                <div className="font-medium text-muted-foreground">Sent Invitations</div>
                {invitations.map((inv) => (
                  <div key={inv.id} className="flex items-center justify-between border-b pb-1.5 last:border-0">
                    <span>{inv.email}</span>
                    <span className={inv.accepted_at ? "text-green-600" : "text-amber-600"}>
                      {inv.accepted_at ? "Accepted" : "Pending"}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
