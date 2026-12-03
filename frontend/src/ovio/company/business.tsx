"use client";

import { Check } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { toast } from "sonner";
import { Badge } from "@/src/components/ui/badge";
import { Switch } from "@/src/components/ui/switch";
import { Sheet, SectionTitle } from "@/src/kit/ui/sheet";
import { saveBusiness } from "./actions";
import type { Business, BusinessKind } from "./types";

const APP_NAMES: Record<string, string> = { crm: "Selling (CRM)", inventory: "Stock and orders (Inventory)", finance: "The books (Finance)", pharmacy: "Pharmacy" };
const READY: Record<BusinessKind["ready"], [string, string]> = {
  ready: ["Ready", "bg-emerald-50 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200"],
  partly: ["Partly ready", "bg-amber-50 text-amber-800 dark:bg-amber-950 dark:text-amber-200"],
  planned: ["Coming", "bg-muted text-muted-foreground"],
};

/**
 * The company's kind of business and its feature switches (2026-12-04). Picking a kind switches on what it
 * needs (and starts the switches again from it); each switch below stays the company's to change.
 */
export function BusinessSettings({ start }: { start: Business }) {
  const [data, setData] = useState(start);
  const [busy, run] = useTransition();
  const router = useRouter();
  const current = data.kinds.find((k) => k.key === data.kind);

  const save = (change: { kind?: string; features?: Record<string, boolean> }, done: string) =>
    run(async () => {
      const r = await saveBusiness(change);
      if (!r.ok) return void toast.error(r.error);
      setData(r.data);
      toast.success(done);
      router.refresh();
    });

  const pickKind = (k: BusinessKind) => {
    if (k.key === data.kind) return;
    const changed = data.changed.length > 0 ? ` The ${data.changed.length} switch${data.changed.length === 1 ? "" : "es"} you changed will start again from it.` : "";
    if (!window.confirm(`Make this company "${k.name}"? Its features will be switched to what ${k.name} uses.${changed}`)) return;
    save({ kind: k.key }, `Kind of business: ${k.name}.`);
  };

  const byApp = new Map<string, Business["catalogue"]>();
  for (const f of data.catalogue) {
    const key = f.pack ? `pack:${f.pack}` : f.app;
    byApp.set(key, [...(byApp.get(key) ?? []), f]);
  }

  return (
    <div className="space-y-4">
      <Sheet className="px-5 pt-4 pb-5">
        <SectionTitle icon="company">Kind of business</SectionTitle>
        <p className="mt-1 mb-4 text-sm text-muted-foreground">
          The starting point for this company: which features are on, and the roles suggested. Nothing is deleted when you change it;
          switched-off features only leave the menus. {current?.ready !== "ready" && current?.needs ? `Still to come for ${current.name}: ${current.needs}.` : ""}
        </p>
        <ul className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
          {data.kinds.map((k) => {
            const chosen = k.key === data.kind;
            const [label, look] = READY[k.ready];
            return (
              <li key={k.key}>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => pickKind(k)}
                  aria-pressed={chosen}
                  className={`flex h-full w-full flex-col gap-1.5 rounded-xl border p-3 text-left transition-colors focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none ${
                    chosen ? "border-foreground bg-muted/60" : "border-border bg-card hover:border-foreground/30 hover:bg-muted/40"
                  }`}
                >
                  <span className="flex items-center gap-2">
                    <span className="flex-1 text-sm font-medium text-foreground">{k.name}</span>
                    {chosen ? <Check className="size-4 text-foreground" aria-label="Chosen" /> : <span className={`rounded-full px-2 py-0.5 text-[11px] ${look}`}>{label}</span>}
                  </span>
                  <span className="text-xs leading-relaxed text-muted-foreground">{k.who}</span>
                  {k.ready !== "ready" && k.needs && <span className="text-xs text-muted-foreground">Still to come: {k.needs}.</span>}
                </button>
              </li>
            );
          })}
        </ul>
      </Sheet>

      <Sheet className="px-5 pt-4 pb-2">
        <SectionTitle icon="settings">Features</SectionTitle>
        <p className="mt-1 text-sm text-muted-foreground">
          Switch on what your company uses. Off, a feature leaves the menus for everyone at the company; its records are kept.
        </p>
        {[...byApp.entries()].map(([group, features]) => (
          <section key={group} className="mt-4">
            <h3 className="mb-1 flex items-center gap-2 text-xs font-medium tracking-wide text-muted-foreground uppercase">
              {group.startsWith("pack:") ? `${group.slice(5)} pack` : APP_NAMES[group] ?? group}
              {group.startsWith("pack:") && <Badge variant="secondary" className="font-normal normal-case">Add-on</Badge>}
            </h3>
            <ul className="divide-y divide-border">
              {features.map((f) => (
                <li key={f.key} className="flex items-start gap-4 py-3">
                  <span className="min-w-0 flex-1">
                    <span className="block text-sm font-medium text-foreground">
                      {f.name}
                      {data.changed.includes(f.key) && <span className="ml-2 text-xs font-normal text-muted-foreground">(changed from the kind&apos;s)</span>}
                    </span>
                    <span className="block text-xs text-muted-foreground">{f.about}</span>
                  </span>
                  <Switch
                    checked={data.features[f.key]}
                    disabled={busy}
                    aria-label={f.name}
                    onCheckedChange={(on) => save({ features: { [f.key]: on } }, `${f.name} ${on ? "on" : "off"}.`)}
                  />
                </li>
              ))}
            </ul>
          </section>
        ))}
      </Sheet>
    </div>
  );
}
