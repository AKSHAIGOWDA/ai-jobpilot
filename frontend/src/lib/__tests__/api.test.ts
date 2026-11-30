import { describe, expect, it } from "vitest";
import { cn } from "../utils";
import {
  analyticsApi,
  applicationsApi,
  assistantApi,
  authApi,
  automationApi,
  documentsApi,
  emailApi,
  interviewsApi,
  jobsApi,
  matchesApi,
  notificationsApi,
  profileApi,
  usersApi,
} from "../api";

describe("Frontend utilities and API client", () => {
  it("merges tailwind classes cleanly with cn()", () => {
    expect(cn("px-2 py-1", "px-4")).toBe("py-1 px-4");
    expect(cn("text-sm", false && "hidden", "font-bold")).toBe("text-sm font-bold");
  });

  it("exposes all required API modules", () => {
    expect(typeof authApi.login).toBe("function");
    expect(typeof authApi.register).toBe("function");
    expect(typeof usersApi.createInvitation).toBe("function");
    expect(typeof emailApi.connect).toBe("function");
    expect(typeof emailApi.sync).toBe("function");
    expect(typeof profileApi.uploadResume).toBe("function");
    expect(typeof jobsApi.discover).toBe("function");
    expect(typeof jobsApi.updateSourceConfig).toBe("function");
    expect(typeof matchesApi.list).toBe("function");
    expect(typeof applicationsApi.apply).toBe("function");
    expect(typeof automationApi.updateRules).toBe("function");
    expect(typeof analyticsApi.dashboard).toBe("function");
    expect(typeof notificationsApi.list).toBe("function");
    expect(typeof assistantApi.chat).toBe("function");
    expect(typeof documentsApi.generateResume).toBe("function");
    expect(typeof interviewsApi.list).toBe("function");
  });
});
