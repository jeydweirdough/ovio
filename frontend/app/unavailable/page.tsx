import { ErrorScreen } from "@/src/kit/screens/error-screen";
import { GoBack, GoHome } from "@/src/kit/screens/error-actions";

export const metadata = { title: "Service unavailable", robots: { index: false } };

export default function Unavailable() {
  return <ErrorScreen kind="unavailable" actions={<><GoBack /><GoHome /></>} />;
}
