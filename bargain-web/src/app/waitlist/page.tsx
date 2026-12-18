import { redirect } from "next/navigation";

// BargainHuntrs is publicly available; the prelaunch waitlist page previously
// promised batch invites and founder pricing that no longer exist. Preserve
// old links by sending visitors to the real free-signup flow instead.
export default function WaitlistPage() {
  redirect("/signup");
}
