"use client";

import { Check, FlaskConical, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { Badge } from "@/src/components/ui/badge";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "@/src/components/ui/dialog";
import { Input } from "@/src/components/ui/input";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/src/components/ui/tooltip";

/** One sample account, as the Platform lists it (GET /public/demo-accounts, this computer only). */
export type SampleAccount = { email: string; password: string; name: string; role: string; group: string; does: string };

/** What the sign-in form listens for: the account picked here, to fill in (login-form.tsx). */
export const SAMPLE_PICKED = "ovio:sample-account";

const initials = (name: string) => name.split(/\s+/).slice(0, 2).map((w) => w[0]).join("").toUpperCase();

/**
 * The sample accounts (2026-12-04): a flask button beside the sign-in title opens the list, one per kind of
 * work, grouped by the part of Ovio they mostly use; picking one fills in the email and password (it doesn't
 * sign in). Shown only when the Platform offers them, which it never does in production.
 */
export function SampleAccounts({ accounts }: { accounts: SampleAccount[] }) {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const [picked, setPicked] = useState<string | null>(null);

  const groups = useMemo(() => {
    const words = q.trim().toLowerCase();
    const shown = words ? accounts.filter((a) => `${a.name} ${a.role} ${a.group} ${a.does} ${a.email}`.toLowerCase().includes(words)) : accounts;
    const out = new Map<string, SampleAccount[]>();
    for (const a of shown) out.set(a.group, [...(out.get(a.group) ?? []), a]);
    return [...out.entries()];
  }, [accounts, q]);

  const pick = (a: SampleAccount) => {
    window.dispatchEvent(new CustomEvent(SAMPLE_PICKED, { detail: { email: a.email, password: a.password } }));
    setPicked(a.email);
    setOpen(false);
  };

  if (accounts.length === 0) return null;
  const password = accounts[0].password;

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <Tooltip>
        <TooltipTrigger asChild>
          <DialogTrigger asChild>
            <button
              type="button"
              aria-label="Sample accounts"
              className="inline-flex size-9 shrink-0 items-center justify-center rounded-full border border-border bg-background text-muted-foreground shadow-xs transition-colors hover:bg-muted hover:text-foreground"
            >
              <FlaskConical className="size-4" aria-hidden />
            </button>
          </DialogTrigger>
        </TooltipTrigger>
        <TooltipContent>Sample accounts</TooltipContent>
      </Tooltip>
      <DialogContent className="flex max-h-[85dvh] flex-col gap-0 p-0 sm:max-w-2xl">
        <DialogHeader className="border-b px-6 pt-6 pb-4">
          <DialogTitle className="flex items-center gap-2">
            <FlaskConical className="size-5 text-muted-foreground" aria-hidden />
            Sample accounts
          </DialogTitle>
          <DialogDescription>
            One for each kind of work, so you can see every part of Ovio as the person who does it. Pick one to fill in its email and
            password. All of them use <code className="rounded bg-muted px-1.5 py-0.5 font-mono text-xs text-foreground">{password}</code>.
            Shown on this computer only, never online.
          </DialogDescription>
          <div className="relative mt-3">
            <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
            <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search a role, an app or what they do" className="pl-9" autoFocus />
          </div>
        </DialogHeader>
        <div className="min-h-0 flex-1 overflow-y-auto px-6 py-4">
          {groups.length === 0 && <p className="py-8 text-center text-sm text-muted-foreground">No sample account matches “{q}”.</p>}
          {groups.map(([group, list]) => (
            <section key={group} className="mb-5 last:mb-0">
              <h3 className="mb-2 text-xs font-medium tracking-wide text-muted-foreground uppercase">{group}</h3>
              <ul className="grid gap-2 sm:grid-cols-2">
                {list.map((a) => (
                  <li key={a.email}>
                    <button
                      type="button"
                      onClick={() => pick(a)}
                      className="group flex h-full w-full items-start gap-3 rounded-xl border border-border bg-card p-3 text-left transition-colors hover:border-foreground/30 hover:bg-muted/60 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
                    >
                      <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-muted text-xs font-semibold text-foreground group-hover:bg-background">
                        {picked === a.email ? <Check className="size-4" aria-hidden /> : initials(a.name)}
                      </span>
                      <span className="min-w-0 flex-1 space-y-1">
                        <span className="flex flex-wrap items-center gap-1.5">
                          <span className="truncate text-sm font-medium text-foreground">{a.name}</span>
                          <Badge variant="secondary" className="font-normal">{a.role}</Badge>
                        </span>
                        <span className="block truncate text-xs text-muted-foreground">{a.email}</span>
                        <span className="block text-xs leading-relaxed text-muted-foreground">{a.does}</span>
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </div>
      </DialogContent>
    </Dialog>
  );
}
