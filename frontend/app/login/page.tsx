import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { SignInShell } from "@/src/ovio/sign-in-shell";
import { accountCall, accountToken, type Account } from "@/src/kit/lib/account";
import { LoginForm } from "@/src/ovio/login-form";
import { SampleAccounts, type SampleAccount } from "@/src/ovio/sample-accounts";

export const metadata: Metadata = { title: "Sign in to Ovio" };

type Search = Promise<Record<string, string | string[] | undefined>>;


/**
 * The one app's sign-in (decided 2026-10-23): one Ovio account for every
 * module. Someone already signed in goes straight on.
 */
export default async function LoginPage({ searchParams }: { searchParams: Search }) {
  const q = await searchParams;
  const asked = typeof q.next === "string" ? q.next : "/";
  const next = asked.startsWith("/") && !asked.startsWith("//") ? asked : "/";
  const expired = q.expired === "1";

  // A new Ovio with nobody in it yet: set it up first (app/setup).
  const setup = await accountCall<{ needed: boolean }>("/setup").catch(() => null);
  if (setup?.needed) redirect("/setup");

  const token = await accountToken();
  if (token) {
    const me = await accountCall<Account>("/identity/me", undefined, token).catch(() => null);
    if (me) redirect(next);
  }

  // Sample accounts (2026-12-04): the Platform lists them only off production; online the call answers 404 and nothing shows.
  const samples = await accountCall<{ accounts: SampleAccount[] }>("/public/demo-accounts").then((r) => r.accounts, () => []);

  // Studio Admin's two-column login (2026-11-19): src/ovio/sign-in-shell.tsx.
  return (
    <SignInShell title="Sign in to your account" titleAside={samples.length > 0 ? <SampleAccounts accounts={samples} /> : null} intro="Enter your work email and password.">
      {expired && <p className="rounded-lg bg-muted px-4 py-2.5 text-center text-sm text-muted-foreground">Your session ended. Sign in again to pick up where you left off.</p>}
      <LoginForm next={next} email={typeof q.email === "string" ? q.email : ""} />
    </SignInShell>
  );
}
