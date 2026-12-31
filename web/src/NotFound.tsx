import { to } from "./router";
import { look } from "./ui/basics";
import { Logo } from "./ui/Logo";

export function NotFound() {
  return (
    <main className="grid min-h-dvh place-content-center justify-items-center gap-6 px-4 text-center">
      <title>Page not found · Praman</title>
      <Logo />
      <h1 className="text-4xl font-semibold">There is no page here</h1>
      <a {...to("/")} className={look("main", true)}>
        Go to the home page
      </a>
    </main>
  );
}
