// Shown in /companies/duplicates's place the moment a link to it is clicked: the shape of the
// page it opens, so the data fills in where the eye already is.
import { ListSkeleton } from "@/src/kit/ui/skeleton";

export default function Loading() {
  return <ListSkeleton title="Possible duplicates" />;
}
