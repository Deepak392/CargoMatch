"use client";

import Link from "next/link";
import {usePathname, useRouter} from "next/navigation";
import {useEffect, useState, type ReactNode} from "react";
import {btnGhost, Card, Loading} from "../../components/ui";
import {ADMIN_SESSION_ENDED, adminSignOut, ApiError, getAdminSession} from "../../lib/api/client";

const pages = [
  {href: "/admin/dispatch", label: "Dispatch desk"},
  {href: "/admin/requests", label: "Transport requests"},
  {href: "/admin/catalogue", label: "Provider catalogue"},
];

export default function AdminLayout({children}: {children: ReactNode}) {
  const pathname = usePathname();
  const router = useRouter();
  const [authorizedPath, setAuthorizedPath] = useState("");
  const [checkError, setCheckError] = useState("");
  const [signOutError, setSignOutError] = useState("");
  const [signingOut, setSigningOut] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const isLogin = pathname === "/admin/login";

  useEffect(() => {
    if (isLogin) return;
    let disposed = false;
    let ended = false;
    function returnToLogin() {
      ended = true;
      setAuthorizedPath("");
      router.replace(`/admin/login?next=${encodeURIComponent(pathname)}`);
    }
    async function check() {
      try {
        const {authenticated} = await getAdminSession();
        if (disposed || ended) return;
        if (authenticated) {
          setAuthorizedPath(pathname);
          setCheckError("");
        } else {
          returnToLogin();
        }
      } catch (error) {
        if (!disposed && !ended) setCheckError(error instanceof ApiError ? error.message : "Could not verify your admin session.");
      }
    }
    void check();
    const timer = window.setInterval(check, 60000);
    window.addEventListener("focus", check);
    window.addEventListener(ADMIN_SESSION_ENDED, returnToLogin);
    return () => {
      disposed = true;
      window.clearInterval(timer);
      window.removeEventListener("focus", check);
      window.removeEventListener(ADMIN_SESSION_ENDED, returnToLogin);
    };
  }, [pathname, isLogin, attempt, router]);

  async function signOut() {
    setSigningOut(true);
    setSignOutError("");
    try {
      await adminSignOut();
      setAuthorizedPath("");
      router.replace("/admin/login");
    } catch (error) {
      setSignOutError(error instanceof ApiError ? error.message : "Could not sign out. Try again.");
    } finally {
      setSigningOut(false);
    }
  }

  if (isLogin) return children;
  if (checkError) return <Card className="mx-auto max-w-lg space-y-3">
    <p role="alert">{checkError}</p>
    <button className={btnGhost} onClick={() => {setCheckError(""); setAttempt(value => value + 1);}}>Retry</button>
  </Card>;
  if (authorizedPath !== pathname) return <Loading label="Checking admin access…" />;
  return <div className="space-y-6">
    <Card className="flex flex-wrap items-center justify-between gap-3">
      <nav className="flex flex-wrap gap-2" aria-label="Admin workspace">
        {pages.map(({href, label}) => <Link key={href} href={href} className={btnGhost}
          aria-current={pathname === href ? "page" : undefined}>{label}</Link>)}
      </nav>
      <button className={btnGhost} onClick={signOut} disabled={signingOut}>{signingOut ? "Signing out…" : "Sign out"}</button>
    </Card>
    {signOutError && <p role="alert" className="cm-notice" data-tone="red">{signOutError}</p>}
    {children}
  </div>;
}
