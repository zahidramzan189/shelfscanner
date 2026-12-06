import { passwordChecks } from "@/lib/format";

export interface RegistrationForm {
  full_name: string;
  username: string;
  email: string;
  password: string;
  confirm_password: string;
  accept_terms: boolean;
}

export function validateRegistration(f: RegistrationForm) {
  const e: Record<string, string> = {};
  if (f.full_name.trim().length < 2) e.full_name = "Enter your name.";
  if (!/^[a-zA-Z0-9_]{3,32}$/.test(f.username)) e.username = "3–32 characters: letters, numbers and underscores.";
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(f.email)) e.email = "Enter a valid email address.";
  if (passwordChecks(f.password, f.username, f.email).some((c) => !c.ok)) e.password = "Choose a password that meets every requirement below.";
  if (f.password !== f.confirm_password) e.confirm_password = "Passwords don't match.";
  if (!f.accept_terms) e.accept_terms = "Accept the terms to continue.";
  return e;
}

