export const metadata = { title: "Terms and privacy" };

export default function Terms() {
  return (
    <article className="mx-auto max-w-2xl px-5 py-16 leading-relaxed">
      <h1 className="text-4xl">Terms and privacy</h1>
      <p className="mt-4 text-sm text-charcoal-400">Template terms for a self-hosted deployment. Operators must replace this page with terms reviewed for their jurisdiction.</p>
      <h2 className="mt-8 text-xl">Using the service</h2>
      <p className="mt-2">Use ShelfScanner to identify and organise books. Don&apos;t upload images you don&apos;t have the right to share, and don&apos;t attempt to access other users&apos; data.</p>
      <h2 className="mt-8 text-xl">What we store</h2>
      <ul className="mt-2 list-disc space-y-1 pl-5">
        <li>Account details: name, username, email and a salted password hash. Never your password itself.</li>
        <li>Your library, ratings, notes, collections, searches and assistant conversations.</li>
        <li>Scan photos, re-encoded without metadata, kept for a limited retention period.</li>
        <li>Security logs of sign-ins and administrative actions.</li>
      </ul>
      <h2 className="mt-8 text-xl">Your controls</h2>
      <p className="mt-2">You can delete scans, conversations, notes and library entries at any time, sign out other sessions, and change your password from Security settings.</p>
      <h2 className="mt-8 text-xl">AI features</h2>
      <p className="mt-2">Recognition results and assistant answers can be wrong. Confidence levels and sources are shown so you can judge them. If an AI language model provider is configured, your assistant messages and the matching catalog records are sent to that provider to produce an answer.</p>
    </article>
  );
}
