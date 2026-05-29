"use client";

import { FormEvent, useState } from "react";
import { toast } from "sonner";

import { supabase } from "@/lib/supabase";

export function AuthForm() {
  const [mode, setMode] = useState<"sign-in" | "sign-up">("sign-in");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setIsSubmitting(true);
    setFormError(null);
    try {
      const result =
        mode === "sign-in"
          ? await supabase.auth.signInWithPassword({ email, password })
          : await supabase.auth.signUp({ email, password });

      if (result.error) {
        setFormError(result.error.message);
        toast.error(result.error.message);
        return;
      }

      if (mode === "sign-up") {
        toast.success("Verification email sent. Please confirm your email, then sign in.");
        setMode("sign-in");
        setPassword("");
        return;
      }

      toast.success("Signed in.");
    } catch {
      const message = "Authentication service is unavailable. Please try again.";
      setFormError(message);
      toast.error(message);
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <section className="mx-auto max-w-xl rounded-[1.75rem] border border-line bg-card/90 p-6 shadow-xl shadow-stone-900/10">
      <p className="font-mono text-xs font-semibold uppercase tracking-[0.24em] text-accent-dark">
        Account required
      </p>
      <h2 className="mt-3 text-3xl font-semibold tracking-[-0.05em]">
        {mode === "sign-in" ? "Sign in to SignalDesk" : "Create your account"}
      </h2>
      <p className="mt-3 text-sm leading-6 text-muted">
        Portfolios are now tied to your account, so your holdings, reports, and
        copilot history stay separate from other users.
      </p>

      <form onSubmit={submit} className="mt-6 grid gap-4">
        {formError ? (
          <p className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm leading-6 text-red-900">
            {formError}
          </p>
        ) : null}
        <label className="grid gap-2 text-sm font-semibold">
          Email
          <input
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            required
            className="field-input"
            placeholder="you@example.com"
          />
        </label>
        <label className="grid gap-2 text-sm font-semibold">
          Password
          <input
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            required
            minLength={6}
            className="field-input"
            placeholder="At least 6 characters"
          />
        </label>
        <button
          type="submit"
          disabled={isSubmitting}
          className="rounded-full bg-accent px-5 py-3 font-semibold text-white hover:bg-accent-dark disabled:cursor-not-allowed disabled:opacity-60"
        >
          {isSubmitting
            ? "Please wait..."
            : mode === "sign-in"
              ? "Sign in"
              : "Create account"}
        </button>
      </form>

      <button
        type="button"
        onClick={() => {
          setFormError(null);
          setMode(mode === "sign-in" ? "sign-up" : "sign-in");
        }}
        className="mt-4 text-sm font-semibold text-accent-dark"
      >
        {mode === "sign-in"
          ? "Need an account? Sign up"
          : "Already have an account? Sign in"}
      </button>
    </section>
  );
}
