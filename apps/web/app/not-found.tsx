import Link from "next/link";

export default function NotFound() {
  return (
    <main id="main" className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-5">
      <p className="font-serif text-6xl text-ink">404</p>
      <h1 className="mt-4 text-2xl">This page isn&apos;t on the shelf</h1>
      <p className="mt-2 text-charcoal-400">The link may be old, or the page was moved.</p>
      <Link href="/" className="link mt-6">
        Go to the home page
      </Link>
    </main>
  );
}
