import { forwardRef, useId } from "react";
import clsx from "clsx";

interface FieldProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label: string;
  error?: string;
  hint?: React.ReactNode;
}

export const Field = forwardRef<HTMLInputElement, FieldProps>(function Field({ label, error, hint, className, id, ...rest }, ref) {
  const auto = useId();
  const fid = id ?? auto;
  const describedBy = [error ? `${fid}-err` : null, hint ? `${fid}-hint` : null].filter(Boolean).join(" ") || undefined;
  return (
    <div className={clsx("space-y-1.5", className)}>
      <label htmlFor={fid} className="block text-sm font-medium text-ink">
        {label}
      </label>
      <input ref={ref} id={fid} className="field-input" aria-invalid={!!error || undefined} aria-describedby={describedBy} {...rest} />
      {hint && !error && (
        <div id={`${fid}-hint`} className="text-xs text-charcoal-400">
          {hint}
        </div>
      )}
      {error && (
        <p id={`${fid}-err`} role="alert" className="text-xs font-medium text-danger">
          {error}
        </p>
      )}
    </div>
  );
});

export function TextArea({ label, error, className, ...rest }: React.TextareaHTMLAttributes<HTMLTextAreaElement> & { label: string; error?: string }) {
  const id = useId();
  return (
    <div className={clsx("space-y-1.5", className)}>
      <label htmlFor={id} className="block text-sm font-medium text-ink">
        {label}
      </label>
      <textarea id={id} className="field-input min-h-[96px]" aria-invalid={!!error || undefined} {...rest} />
      {error && <p className="text-xs font-medium text-danger">{error}</p>}
    </div>
  );
}

export function Select({ label, className, children, ...rest }: React.SelectHTMLAttributes<HTMLSelectElement> & { label?: string }) {
  const id = useId();
  return (
    <div className={clsx("space-y-1.5", className)}>
      {label && (
        <label htmlFor={id} className="block text-sm font-medium text-ink">
          {label}
        </label>
      )}
      <select id={id} className="field-input pr-8" {...rest}>
        {children}
      </select>
    </div>
  );
}
