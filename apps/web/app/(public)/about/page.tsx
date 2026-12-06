export const metadata = { title: "About" };

export default function About() {
  return (
    <article className="mx-auto max-w-2xl px-5 py-16 font-serif text-[18px] leading-[1.7] text-charcoal">
      <h1 className="text-4xl">About ShelfScanner</h1>
      <p className="mt-6">
        ShelfScanner started from a simple annoyance: standing in a used bookshop, holding something interesting, and having no quick way to
        find out what it is, whether it&apos;s worth reading, and what to pick up next.
      </p>
      <p className="mt-4">
        The project is built as an engineering showcase of a full product: a FastAPI backend on PostgreSQL, a Next.js frontend, and a
        computer-vision, OCR and recommendation stack that is evaluated rather than assumed. Where a model isn&apos;t sure, the interface
        says so. Where a feature depends on an outside service, such as an AI language model or a metadata provider, the app keeps working
        without it and tells you what&apos;s unavailable.
      </p>
      <h2 className="mt-10 text-2xl">Data and privacy</h2>
      <p className="mt-3">
        Your library, notes, scans and conversations are private to your account. Scan photos are stored without location metadata, are
        visible only to you, and are deleted automatically after the retention period set by the administrator. You can delete them sooner
        from your scan history.
      </p>
      <h2 className="mt-10 text-2xl">Book data</h2>
      <p className="mt-3">
        Catalog records note where their metadata came from. Records imported by ISBN credit Open Library or Google Books. The development
        catalog ships with original summaries and generated placeholder covers, and is labelled as sample data.
      </p>
    </article>
  );
}
