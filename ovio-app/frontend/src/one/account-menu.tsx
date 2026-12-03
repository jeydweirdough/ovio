"use client";

import { ChevronDown, Eye, LogOut } from "lucide-react";
import Link from "next/link";
import { useRef } from "react";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/src/components/ui/dropdown-menu";
import { Avatar } from "@/src/platform/ui/avatar";
import { signOut } from "./actions";
import { VIEW_AS_EVENT } from "./view-as";

type Company = { slug: string; name: string; current: boolean };

/** One of the module's own pages for you (your profile there), listed under your name. */
export type AccountLink = { href: string; label: string };

/**
 * Who is signed in, the company they're working in, their own pages in the module they're in, and
 * sign out. (An operator switches company in the sidebar, src/platform/shell/sidebar.tsx.) `compact`:
 * just the picture, at the top right of a module's pages (as before the one app).
 *
 * Drawn in a portal (shadcn DropdownMenu): the top bar clips what overflows it (app-shell.tsx), so a
 * menu positioned inside it was cut off and nothing showed when the picture was clicked.
 */
export function AccountMenu({ id, name, email, companies, links = [], compact = false, viewAs = false }: { id: string; name: string; email: string; companies: Company[]; links?: AccountLink[]; compact?: boolean; /** Offer View as (src/one/view-as.tsx) under their own pages. */ viewAs?: boolean }) {
  const current = companies.find((c) => c.current);
  const out = useRef<HTMLFormElement>(null);

  return (
    <>
      <DropdownMenu modal={false}>
        <DropdownMenuTrigger asChild>
          <button
            suppressHydrationWarning
            type="button"
            aria-label={compact ? `${name}: your account` : undefined}
            title={compact ? name : undefined}
            className={compact ? "grid size-10 place-items-center rounded-full transition-colors hover:bg-sheet" : "inline-flex h-10 items-center gap-2.5 rounded-full py-1 pr-2.5 pl-1 transition-colors hover:bg-bench"}
          >
            <Avatar name={name} id={id} size="sm" />
            {!compact && (
              <>
                <span className="hidden min-w-0 text-left sm:block">
                  <span className="block max-w-[12rem] truncate text-sm font-medium text-ink">{name}</span>
                  {current && <span className="block max-w-[12rem] truncate text-meta text-ink-3">{current.name}</span>}
                </span>
                <ChevronDown className="size-4 text-ink-3" aria-hidden />
              </>
            )}
          </button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" sideOffset={8} className="w-72 min-w-72 p-2">
          <DropdownMenuLabel className="px-2.5 py-2 font-normal">
            <p className="truncate text-sm font-medium text-foreground">{name}</p>
            <p className="truncate text-meta text-muted-foreground">{email}</p>
            {current && <p className="mt-0.5 truncate text-meta text-muted-foreground">{current.name}</p>}
          </DropdownMenuLabel>
          {(links.length > 0 || viewAs) && (
            <>
              <DropdownMenuSeparator />
              <DropdownMenuGroup>
                {links.map((l) => (
                  <DropdownMenuItem key={l.href} asChild className="px-2.5 py-2">
                    <Link href={l.href}>{l.label}</Link>
                  </DropdownMenuItem>
                ))}
                {/* View as, with your own things (decided 2026-10-26): the dialog lives outside this menu (view-as.tsx). */}
                {viewAs && (
                  <DropdownMenuItem className="px-2.5 py-2" onSelect={() => window.dispatchEvent(new Event(VIEW_AS_EVENT))}>
                    <Eye aria-hidden />
                    View as
                  </DropdownMenuItem>
                )}
              </DropdownMenuGroup>
            </>
          )}
          {/* Switching company is in the sidebar, for operators only (decided 2026-10-29): everyone else has one company. */}
          <DropdownMenuSeparator />
          <DropdownMenuItem className="px-2.5 py-2" onSelect={() => out.current?.requestSubmit()}>
            <LogOut aria-hidden />
            Sign out
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
      {/* Outside the menu, so closing the menu doesn't remove the form before it is sent. */}
      <form ref={out} action={signOut} hidden />
    </>
  );
}
