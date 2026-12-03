// Your profile: who you are, Edit profile and Change password, and what you did lately.
import ProfilePage from "@/src/kit/screens/profile";
import { ACTIONS } from "@/src/modules/inventory/screens/admin";

export { metadata } from "@/src/kit/screens/profile";

export default function Page({ searchParams }: { searchParams: Promise<Record<string, string | string[] | undefined>> }) {
  return <ProfilePage searchParams={searchParams} actions={ACTIONS} />;
}
