"use client";

import { useEffect, useRef, useState } from "react";
import { Camera } from "lucide-react";
import { api, ApiError, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useApi } from "@/hooks/useApi";
import { Button } from "@/components/ui/Button";
import { Field, TextArea } from "@/components/ui/Field";
import { PageHeader } from "@/components/ui/States";
import { useToast } from "@/components/ui/Toast";
import type { User, UserStats } from "@/types";

export default function ProfilePage() {
  const { user, setUser } = useAuth();
  const toast = useToast();
  const stats = useApi<UserStats>("/users/me/stats");
  const [name, setName] = useState("");
  const [bio, setBio] = useState("");
  const [saving, setSaving] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const file = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (user) {
      setName(user.full_name);
      setBio(user.bio ?? "");
    }
  }, [user]);
  if (!user) return null;

  return (
    <>
      <PageHeader title="Profile" description={`@${user.username}, member since ${new Date(user.created_at).toLocaleDateString(undefined, { month: "long", year: "numeric" })}`} />
      <div className="grid gap-12 lg:grid-cols-[1fr_300px]">
        <form
          className="max-w-xl space-y-5"
          onSubmit={async (e) => {
            e.preventDefault();
            if (name.trim().length < 2) return setErrors({ full_name: "Enter your name." });
            setSaving(true);
            setErrors({});
            try {
              setUser(await api<User>("/users/me", { method: "PATCH", body: { full_name: name.trim(), bio: bio.trim() || null } }));
              toast("Profile saved");
            } catch (err) {
              if (err instanceof ApiError) setErrors(err.fieldErrors());
              toast(errorMessage(err), "error");
            } finally {
              setSaving(false);
            }
          }}
        >
          <div className="flex items-center gap-4">
            <div className="flex h-20 w-20 items-center justify-center overflow-hidden rounded-full bg-cloth font-serif text-3xl text-white">
              {user.avatar_url ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={user.avatar_url} alt="Your avatar" className="h-full w-full object-cover" />
              ) : (
                user.full_name.slice(0, 1).toUpperCase()
              )}
            </div>
            <Button variant="secondary" size="sm" onClick={() => file.current?.click()}>
              <Camera className="h-4 w-4" aria-hidden /> Change photo
            </Button>
            <input
              ref={file}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              className="sr-only"
              aria-label="Upload avatar"
              onChange={async (e) => {
                const f = e.target.files?.[0];
                e.target.value = "";
                if (!f) return;
                if (f.size > 2 * 1024 * 1024) return toast("Choose an image under 2 MB", "error");
                const fd = new FormData();
                fd.append("file", f);
                try {
                  setUser(await api<User>("/users/me/avatar", { method: "POST", body: fd }));
                  toast("Photo updated");
                } catch (err) {
                  toast(errorMessage(err), "error");
                }
              }}
            />
          </div>
          <Field label="Full name" value={name} onChange={(e) => setName(e.target.value)} error={errors.full_name} maxLength={120} />
          <Field label="Email" value={user.email} disabled hint={user.email_verified ? "Verified" : "Not verified yet"} />
          <TextArea label="About you" value={bio} onChange={(e) => setBio(e.target.value)} maxLength={1000} placeholder="What do you like to read?" />
          <Button type="submit" loading={saving}>
            Save profile
          </Button>
        </form>
        <aside>
          <h2 className="text-lg">Reading at a glance</h2>
          <dl className="mt-4 space-y-3 text-sm">
            {stats.data &&
              [
                ["Books in library", stats.data.totals.library],
                ["Finished", stats.data.totals.completed],
                ["Books scanned", stats.data.totals.scanned],
                ["Top genre", stats.data.favorite_genres[0]?.genre ?? "—"],
              ].map(([k, v]) => (
                <div key={k} className="flex justify-between border-b border-paper-200 pb-2">
                  <dt className="text-charcoal-400">{k}</dt>
                  <dd className="font-medium text-ink">{v}</dd>
                </div>
              ))}
          </dl>
        </aside>
      </div>
    </>
  );
}
