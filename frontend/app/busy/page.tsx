import { ErrorScreen } from "@/src/kit/screens/error-screen";
import { GoBack, GoHome } from "@/src/kit/screens/error-actions";

export const metadata = { title: "Too many requests", robots: { index: false } };

export default function Busy() {
  return <ErrorScreen kind="busy" actions={<><GoBack /><GoHome /></>} />;
}
