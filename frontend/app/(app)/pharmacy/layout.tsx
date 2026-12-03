// The signed-in frame: the same sidebar every Ovio app wears, with what
// isn't set up yet (a medicine with no price) counted in red.
import type { ReactNode } from "react";
import { ShellLayout } from "@/src/modules/pharmacy/shell/shell-layout";
import { getFrame } from "@/src/modules/pharmacy/lib/api";

export default async function Layout({ children }: { children: ReactNode }) {
  // Who and what isn't set up: one request (GET /frame).
  const { unset } = await getFrame();
  return <ShellLayout unset={unset}>{children}</ShellLayout>;
}
