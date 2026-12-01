import Link from "next/link";
export default function Shell({children}: {children: React.ReactNode}) {
  return <div className="min-h-screen flex flex-col">
    <header className="border-b bg-white">
      <nav aria-label="Main" className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
        <Link href="/" className="text-xl font-bold">Cargo<span className="text-brand">Match</span></Link>
        <div className="flex gap-5 text-sm font-medium">
          <Link href="/ship" className="hover:text-brand">New search</Link>
          <Link href="/requests" className="hover:text-brand">Track request</Link>
        </div>
      </nav>
    </header>
    <main className="mx-auto w-full max-w-6xl flex-1 px-6 py-8">{children}</main>
    <footer className="border-t bg-white px-6 py-4 text-center text-xs text-slate-500">
      Academic prototype (B.Tech project). Rankings are computed by a deterministic engine; AI text only explains documented evidence. Not a booking service.
    </footer>
  </div>;
}
