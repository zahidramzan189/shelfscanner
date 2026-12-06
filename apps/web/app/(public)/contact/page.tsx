import { Mail, Bug } from "lucide-react";

export const metadata = { title: "Contact" };

const EMAIL = process.env.NEXT_PUBLIC_CONTACT_EMAIL || "support@shelfscanner.local";
const REPO = process.env.NEXT_PUBLIC_REPO_URL;

export default function Contact() {
  return (
    <div className="mx-auto max-w-2xl px-5 py-16">
      <h1 className="text-4xl">Contact</h1>
      <p className="mt-4 text-lg text-charcoal-400">Questions about your account, a wrong match, or the project itself.</p>
      <div className="mt-10 space-y-4">
        <a href={`mailto:${EMAIL}`} className="panel flex items-start gap-4 p-5 hover:border-cloth">
          <Mail className="mt-0.5 h-5 w-5 text-cloth" aria-hidden />
          <div>
            <p className="font-medium text-ink">Email support</p>
            <p className="text-sm text-charcoal-400">{EMAIL}. Include your username, never your password.</p>
          </div>
        </a>
        {REPO && (
          <a href={REPO} className="panel flex items-start gap-4 p-5 hover:border-cloth" rel="noreferrer" target="_blank">
            <Bug className="mt-0.5 h-5 w-5 text-cloth" aria-hidden />
            <div>
              <p className="font-medium text-ink">Report a bug</p>
              <p className="text-sm text-charcoal-400">Open an issue on the project repository.</p>
            </div>
          </a>
        )}
      </div>
    </div>
  );
}
