"use server";

import { refresh } from "next/cache";
import { api } from "@/src/kit/lib/api";
import { attempt, type Result } from "@/src/kit/lib/result";

// Simple screens (2026-12-04): one door to the current module's API (whichever module the page is in); the API checks every rule.

type Json = Record<string, unknown>;

export async function send(method: "post" | "put" | "del", path: string, body?: Json): Promise<Result<Json>> {
  return attempt(async () => {
    const out = method === "del" ? await api.del<Json>(path) : await api[method]<Json>(path, body ?? {});
    refresh();
    return out;
  });
}
