"use client";

import { useEffect, useState } from "react";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useApi } from "@/hooks/useApi";
import { Button } from "@/components/ui/Button";
import { ErrorState, PageHeader, Skeleton } from "@/components/ui/States";
import { useToast } from "@/components/ui/Toast";

type Settings = Record<string, { value: unknown; type: "bool" | "int" | "str" }>;

const META: Record<string, [string, string, unknown]> = {
  registration_open: ["Allow new sign-ups", "When off, the registration form is rejected by the API.", true],
  scan_image_retention_days: ["Scan photo retention (days)", "Scan photos older than this are deleted by the worker. Results are kept.", 90],
  assistant_daily_message_limit: ["Assistant messages per user per day", "Protects the AI provider budget.", 50],
  maintenance_banner: ["Maintenance banner", "Shown to everyone when set. Leave empty to hide.", ""],
};

export default function AdminSettings() {
  const { can } = useAuth();
  const toast = useToast();
  const { data, error, loading, reload } = useApi<Settings>("/admin/settings");
  const [values, setValues] = useState<Record<string, unknown>>({});
  useEffect(() => {
    if (data) setValues(Object.fromEntries(Object.entries(data).map(([k, v]) => [k, v.value ?? META[k]?.[2]])));
  }, [data]);
  const editable = can("settings:write");

  if (error) return <ErrorState error={error} onRetry={reload} />;
  if (loading || !data) return <Skeleton className="h-64 w-full" />;
  return (
    <>
      <PageHeader title="Platform settings" description={editable ? "Changes apply immediately and are recorded in the audit log." : "You can view these settings. Only administrators can change them."} />
      <ul className="max-w-2xl divide-y divide-paper-200 rounded-xl border border-paper-200 bg-white">
        {Object.entries(data).map(([key, s]) => {
          const [label, desc] = META[key] ?? [key, ""];
          const v = values[key];
          return (
            <li key={key} className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center">
              <div className="flex-1">
                <p className="font-medium text-ink">{label}</p>
                <p className="text-sm text-charcoal-400">{desc}</p>
              </div>
              {s.type === "bool" ? (
                <input type="checkbox" className="h-5 w-5 accent-cloth" checked={!!v} disabled={!editable} onChange={(e) => setValues({ ...values, [key]: e.target.checked })} aria-label={label} />
              ) : (
                <input className="field-input sm:w-56" type={s.type === "int" ? "number" : "text"} value={String(v ?? "")} disabled={!editable} onChange={(e) => setValues({ ...values, [key]: s.type === "int" ? Number(e.target.value) : e.target.value })} aria-label={label} />
              )}
              {editable && (
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={async () => {
                    try {
                      await api(`/admin/settings/${key}`, { method: "PUT", body: { value: values[key] } });
                      toast(`Saved: ${label}`);
                    } catch (e) {
                      toast(errorMessage(e), "error");
                    }
                  }}
                >
                  Save
                </Button>
              )}
            </li>
          );
        })}
      </ul>
    </>
  );
}
